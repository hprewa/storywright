"""Time an episode's keyframes into a slideshow with temporary sound, to see whether the story reads before it is filmed.

    python3 tools/animatic.py SHOW_DIR EPISODE_DIR LANG OUT.mp4 [--rough] [--scratch]

Each shot shows its start still for the first half of its length and its end still for the second, each with the shot's id in
a corner. A shot that the edit cuts ("cuts", tools/beats.py) shows them piece by piece, as close as each piece will be. Then the cut is made as the film will be (tools/assemble.py): the same lengths, transitions, effects, beds,
music and voices, as far as they are there yet. A line that has no recording is written in the picture instead, and an
effect whose file is missing is left out; both are listed, so nobody takes the silence for the plan. --rough uses the
layout's rough frame where a keyframe isn't picked yet.

Watch it at full speed, once, before anything else. If the story doesn't read as stills, video won't fix it: change the
keyframes or the plan. --scratch has a computer say, in English, every line that isn't recorded yet, as in the rough cut, so that the lengths
can be judged with it. Where the layout moves the camera closer, its move is seen: it glides over the start still until that shows what the end
still does, and then melts into it. An upright plan gives an upright film, 720x1280. OUT.mp4.json says which stills and lengths it was made
of, and the check of the animatic stage fails when they are no longer the plan's.
"""

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble  # noqa: E402
import beats  # noqa: E402
import episode  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import light  # noqa: E402
import moves  # noqa: E402
import stage  # noqa: E402
import view  # noqa: E402
from images import Refused  # noqa: E402

ALIKE, LOOKS = 0.3, 14  # how alike two pictures' edges must be to say how far a camera went, and how many ways of it are looked at
GLIDES, MELTS = 0.7, 6  # the share of a shot in which a camera makes its whole move, and for how many frames its two stills melt together


def slides(show, ep, plan, takes, rough=False):
    """({shot: [its start still, its end still]}, the pictures that are missing)."""
    out, missing, lay = {}, [], layout.load(ep) if beats.lit(plan) else None
    for seen, frame in zip(beats.frames(plan), beats.frames(plan, filmed=True)):  # the edit puts the look on them; the light is on them here
        file = images.keyframe(takes, frame)
        path = Path(show) / file if file else None
        if path and path.is_file():
            path = light.still(show, ep, lay, plan, {**frame, "lit": seen["lit"]}, file)
        else:
            path = layout.picture(ep, frame if seen["look"] else seen) if rough else None
            path = path if path and path.is_file() else None
        if not path:
            missing.append(f"{frame['shot']} {frame['which']}")
        out.setdefault(frame["shot"], []).append(path)
    return out, missing


def made_of(show, ep, plan, takes, rough=False):
    """What an animatic is made of: each shot's id, length, transition and look, and the sums of its stills."""
    found, _ = slides(show, ep, plan, takes, rough)
    return [[*stage.timing(show, s), [stage.sum_of(p) if p else None for p in found.get(s["id"], [])]] for s in plan["shots"]]


def label(shot, n=None):
    """What stands in a corner of a shot: its id and length, or those of one of its pieces, from 0."""
    if n is None or not shot.get("cuts"):
        return f"{shot['id']} · {shot['seconds']:g} s"
    piece = beats.pieces(shot)[n]
    return f"{shot['id']} · {n + 1} of {len(shot['cuts'])} · {round(piece['to'] - piece['from'], 2):g} s"


def reached(way):
    """The part of the start still that shows what the camera sees at the end of its way: (left, top, how much of its width and height).
    None if the camera stays, goes back or leaves that picture: then there is nothing to glide over. A camera that comes nearer by itself, not
    by its lens, sees what is near grow faster than what is far, and no still can: this goes by those the shot shows."""
    if not way.moving() or way.places[0] is not way.places[-1]:
        return None
    place, (first, last) = way.places[0], way.views
    spots = [view.spot(place, who["at"]) for who in way.beats[-1]["who"].values() if "at" in who]
    seen = [(view.seen_from(first, spot), view.seen_from(last, spot)) for spot in spots]
    seen = [view.in_picture(eye, at) for pair in seen if min(at[1] for at in pair) > 0.1 for eye, at in zip((first, last), pair)]
    seen = [pair for pair in zip(seen[::2], seen[1::2]) if all(0 <= x <= 1 for x, _, _ in pair)]
    if not seen:
        return None
    (x0, y0, per0), (x1, y1, per1) = ([sum(values) / len(seen) for values in zip(*end)] for end in zip(*seen))
    share = per0 / per1
    left, top = x0 - x1 * share, y0 - y1 * share
    if share > 0.98 or min(left, top) < -0.05 or max(left, top) + share > 1.05:
        return None
    return (*(max(0, min(1 - share, at)) for at in (left, top)), share)


def matched(start, end, part):
    """How far on its way to `part` of the start still a camera has to glide until that looks like the end still, as a part again. All of it, if
    the two are painted as the layout has them, or have too little in common to tell."""
    wide, high = view.small(256)

    def edges(still, part=None):
        look = f"{assemble.nearer(part)}scale={wide}:{high}:flags=area,format=gray,sobel,gblur=sigma=2"
        order = ["ffmpeg", "-v", "error", "-i", str(still), "-frames:v", "1", "-vf", look, "-f", "rawvideo", "-"]
        run = subprocess.run(order, capture_output=True, check=True)
        middle = sum(run.stdout) / len(run.stdout)
        return [value - middle for value in run.stdout]

    def alike(one):
        across = sum(a * b for a, b in zip(one, there))
        return across / ((sum(a * a for a in one) * sum(b * b for b in there)) ** 0.5 or 1)
    there, ways = edges(end), [1 - 0.7 * k / LOOKS for k in range(LOOKS + 1)]
    ways = [(left * far, top * far, 1 - (1 - share) * far) for far in ways for left, top, share in [part]]
    with ThreadPoolExecutor(4) as pool:
        found = [alike(one) for one in pool.map(lambda one: edges(start, one), ways)]
    best = max(range(len(ways)), key=found.__getitem__)
    return ways[best] if found[best] > ALIKE and 0 < best < len(ways) - 1 else part


def timed(shot, pictures, frames, way=None, show=None):
    """[(a still, for how many frames, the part of it that is seen, what stands in its corner)] for a shot: the nearer of its two at every
    moment. `frames` is all that is needed of it, a transition's share included. `way` (tools/moves.py) knows how close its pieces are.
    A still that the camera glides over has two parts, the first and the last, and lies MELTS frames under the next."""
    to = reached(way) if way and len(pictures) > 1 and not shot.get("cuts") else None
    if to and frames > 4 * MELTS:
        begins, to = round(frames * GLIDES), matched(*pictures, to)
        return [(pictures[0], begins, (moves.WHOLE, to), shot["id"]), (pictures[1], frames - begins + MELTS, moves.WHOLE, shot["id"])]
    if len(pictures) < 2 or not shot.get("cuts"):
        parts = [frames - frames // 2, frames // 2] if len(pictures) > 1 else [frames]
        return [(still, long, moves.WHOLE, shot["id"]) for still, long in zip(pictures, parts)]
    out, half = [], beats.action(shot) / 2
    for n, piece in enumerate(beats.pieces(shot)):
        begins, turns, ends = (round(at * assemble.FPS) for at in (
            piece["at"], min(piece["until"], max(piece["at"], piece["at"] + half - piece["from"])), piece["until"]))
        ends = frames if n + 1 == len(shot["cuts"]) else ends
        out += [(still, b - a, way.part(show, n) or moves.WHOLE, label(shot, n))
                for still, a, b in ((pictures[0], begins, turns), (pictures[1], turns, ends)) if b > a]
    return out


def glide(first, last, frames):
    """The filter for a camera that goes evenly from one part of a picture to another. Not a crop: that jumps from point to point."""
    at = f"min(1,in/{max(1, frames - 1)})"
    left, top, share = (f"({a:.5f}+{b - a:.5f}*{at})" for a, b in zip(first, last))
    x, y = (f"{side}*{start}" for side, start in (("W", left), ("H", top)))
    return f"perspective=x0='{x}':y0='{y}':x1='{x}+W*{share}':y1='{y}':x2='{x}':y2='{y}+H*{share}':x3='{x}+W*{share}':y3='{y}+H*{share}'" \
           ":interpolation=cubic:eval=frame,"


def clip(stills, words, out):
    """A silent clip of a shot's stills (`timed`), one after the other, with its id, and its line if nobody has said it yet."""
    glides = [isinstance(part[0], tuple) for _, _, part, _ in stills]
    frames = sum(long for _, long, *_ in stills) - MELTS * sum(glides[:-1])
    with tempfile.TemporaryDirectory() as tmp:
        def written(k, line, size, at):
            path = Path(tmp) / f"{k}.txt"
            path.write_text(line, encoding="utf-8")
            return f"drawtext=textfile={path}:fontsize={size}:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=7:{at}"
        graph = [f"[{k}:v]{'' if glides[k] else assemble.nearer(part)}{assemble.filled()}setsar=1,fps={assemble.FPS},trim=end_frame={long},"
                 f"setpts=PTS-STARTPTS,format=yuv420p,{glide(*part, long) if glides[k] else ''}"
                 f"{written(f'corner{k}', says, 22, 'x=16:y=h-th-14')}[p{k}]" for k, (_, long, part, says) in enumerate(stills)]
        draw = [written(k, line, 34, f"x=(w-tw)/2:y=h-{44 * (len(words) - k) + 20}") for k, line in enumerate(words)]
        joined = (f"xfade=transition=fade:duration={MELTS / assemble.FPS:.5f}:offset={(stills[0][1] - MELTS) / assemble.FPS:.5f}" if any(glides[:-1])
                  else f"concat=n={len(stills)}:v=1:a=0")
        graph.append("".join(f"[p{k}]" for k in range(len(stills))) + f"{','.join([joined, *draw])}[v]")
        assemble.ffmpeg(*[a for still, *_ in stills for a in ("-loop", "1", "-framerate", str(assemble.FPS), "-i", str(still))],
                        "-f", "lavfi", "-t", f"{frames / assemble.FPS:.5f}", "-i", f"anullsrc=r={assemble.RATE}:cl=stereo",
                        "-filter_complex", ";".join(graph), "-map", "[v]", "-map", f"{len(stills)}:a", "-c:v", "libx264", "-crf", "20",
                        "-preset", "veryfast", "-c:a", "aac", str(out))


def wrapped(words, wide=None):
    wide = wide or (58 if assemble.WIDTH > assemble.HEIGHT else 34)
    out = [""]
    for word in words.split():
        if len(out[-1]) + len(word) >= wide and out[-1]:
            out.append("")
        out[-1] = f"{out[-1]} {word}".strip()
    return out if words else []


def make(show, ep, lang, out, rough=False, scratch=False):
    """Make the animatic. Returns (what is wrong with the file, what isn't in it yet)."""
    show, ep, out = Path(show), Path(ep), Path(out)
    plan, takes, cast = assemble.opened(show, ep)
    if "beats" not in plan:
        raise Refused("only an episode made in stages has keyframes to time")
    import roughcut  # here, because it needs this file first
    assemble.shape(plan, small=True)
    found, missing = slides(show, ep, plan, takes, rough)
    if missing:
        raise Refused("no picked still yet for " + ", ".join(missing) + (": draw the layout first" if rough else ""))
    primary, picks, later = episode.languages(plan)[0], takes.get("picks", {}), []
    with tempfile.TemporaryDirectory() as tmp:
        jobs, chosen, spoken = [], {}, {}
        for shot in plan["shots"]:
            sid, words = shot["id"], episode.narration(shot, lang, primary).strip()
            voice = picks.get("voices", {}).get(lang, {}).get(sid) or (
                assemble.newest_that_fits(takes, sid, lang, shot["seconds"], show, words) if words else None)
            if words and not voice and scratch and lang == "en" and roughcut.speaks():
                voice = roughcut.said(words, shot.get("speaker", "narrator") == "narrator", shot["seconds"], Path(tmp) / f"{sid}.wav")
                later.append(f"{sid}: a computer says its line for now")
            if words and voice:
                spoken[sid] = voice
            elif words:
                later.append(f"{sid}: its line isn't recorded yet, so it is written in the picture")
            for key in ("narration", "wordless"):
                if not voice:
                    shot.pop(key, None)
            gone = [s["file"] for s in shot.get("sounds", []) if not (show / s["file"]).is_file()]
            later += [f"{sid}: no sound file yet: {f}" for f in gone]
            shot["sounds"] = [s for s in shot.get("sounds", []) if s["file"] not in gone]
            shot.pop("continues", None)
            if sid in found:
                chosen[sid] = str(Path(tmp) / f"{sid}.mp4")
                # a transition shows a little more of a shot than its own length
                over = sum(episode.transition(s)[1] / 2 for s in (shot, *plan["shots"][plan["shots"].index(shot) + 1:][:1]))
                way = moves.Way(layout.load(ep), plan, shot) if shot.get("cuts") or not beats.look(shot) else None
                jobs.append((timed(shot, found[sid], round((shot["seconds"] + over) * assemble.FPS), way, show),
                             wrapped(words) if not voice else [], chosen[sid]))
            shot.pop("cuts", None)  # they are in the clip
        gone = [b["file"] for b in plan.get("beds", []) if not (show / b["file"]).is_file()]
        later += [f"no sound file yet: {f}" for f in gone]
        plan["beds"] = [b for b in plan.get("beds", []) if b["file"] not in gone]
        music = picks.get("music")
        if not music or not (show / music).is_file():
            later.append("no music yet")
            music = None
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(clip, *zip(*jobs)))
        cuts = assemble.cutting_list(show, plan, {"calls": takes["calls"], "picks": {"shots": chosen, "voices": {lang: spoken}}}, cast, lang, True)
        wrong = [line for line in assemble.film(show, cuts, music, out) if "frozen" not in line]  # stills are still
        if not music and not any(c["sounds"] or c["voice"] or c["beds"] for c in cuts):
            wrong = [line for line in wrong if "loudness" not in line]  # there is nothing to hear yet
            later.append("nothing to hear yet: put temporary sounds in the plan before it is judged")
    plan = episode.load(ep / "episode.json")
    record(out).write_text(json.dumps({"made_of": made_of(show, ep, plan, takes, rough), "rough": rough}) + "\n", encoding="utf-8")
    return wrong, later


def record(out):
    return Path(f"{out}.json")


def problems(show, ep, out):
    """The checks of the animatic stage, as lines of text."""
    plan, takes, wrong = episode.load(Path(ep) / "episode.json"), images.load_takes(ep), []
    if not record(out).is_file():
        return [f"{Path(out).name} has no {record(out).name} beside it: make it with tools/animatic.py"]
    was = json.loads(record(out).read_text(encoding="utf-8"))
    if was["rough"]:
        wrong.append("it was made from rough frames: make it from the picked keyframes")
    then, now = ({s[0]: s for s in some} for some in (was["made_of"], made_of(show, ep, plan, takes)))
    old = [sid for sid in dict.fromkeys([*now, *then]) if now.get(sid) != then.get(sid)]
    if old or list(then) != list(now):
        wrong.append(f"it was made before {', '.join(old) or 'the order of the shots'} changed: make it again")
    plays, secs = assemble.seconds_of(out), sum(s["seconds"] for s in plan["shots"])
    if abs(plays - secs) > 0.05 * secs:
        wrong.append(f"it is {plays:.1f} s long; the plan says {secs:g} s")
    if assemble.loudness(out) < -60:
        wrong.append("there is nothing to hear in it: a story is judged with its sound, even a temporary one")
    return wrong


def main(argv):
    args = [a for a in argv[1:] if a not in ("--rough", "--scratch")]
    if len(args) != 4 or any(a.startswith("--") for a in args):
        print("usage: animatic.py SHOW_DIR EPISODE_DIR LANG OUT.mp4 [--rough] [--scratch]")
        return 2
    try:
        wrong, later = make(*args, rough="--rough" in argv, scratch="--scratch" in argv)
    except (Refused, OSError, ValueError) as e:
        print(f"refused: {e}")
        return 1
    print("\n".join([f"wrote {args[3]}", *(f"not there yet: {line}" for line in later), *(wrong or ["ok: it plays as the plan says"])]))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
