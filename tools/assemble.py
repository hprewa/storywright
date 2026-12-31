"""Cut an episode together from its picked takes and one language's narration, then check the result.

    python3 tools/assemble.py SHOW_DIR EPISODE_DIR LANG OUT.mp4 [--review [--scratch]]

It reads episode.json for the order and lengths, and takes.json for what was picked:
  picks.shots    {"s01": "path"}            the take for each shot made by a video model
  picks.voices   {"en": {"s01": "path"}}    the recording of each line
  picks.trims    {"s01": {"from": 0, "to": 4.7}}   the good part of a take, retimed to the shot
  picks.cuts     {"s08": [{"from": 1.1, "to": 2.2}, {"from": 2.6, "to": 3.3, "centre": [0.6, 0.4]}]}   see below
  picks.instead  [{"shots": ["s08", "s09"], "show": [{"id": "x1", "take": "path", "from": 0.5, "to": 4}], "why": "..."}]   see below
  picks.music    "path"                     optional: looped under everything, as "music_mix" in episode.json says
Paths are relative to SHOW_DIR. --review fills a voice nobody has picked yet with the newest
recording that fits, so a cut can be watched before its voices are approved.

A shot comes in as its plan says ("transition" in tools/episode.py): a straight cut, a dissolve, a page
turn, a dip through black, or a flash of white. Each is centred on the cut, so every shot and line keeps its time. A
dissolve or a page turn shows both shots at once, and a take is seldom longer than its shot, so a take is
slowed a little to cover it, never below 80% of its speed. The scenes' own sounds overlap by a second at
every cut, whatever the picture does; where a take has no more sound, its last moment plays back.
A shot's "grade" turns its light with a look, from one moment of it to another (tools/grade.py). A take with light drawn over it comes from
EPISODE_DIR/light (tools/light.py); if the plan has light that isn't drawn yet, no film is made, except with --review.

A shot with "cuts" (tools/beats.py) is one take that is cut into short pieces: an exchange of a fight, from blow to blow. Each piece is
shown as close as the plan says. In a real take a blow never lands at the very moment that was planned, so picks.cuts says where each of its
pieces lies in the picked take, in seconds; without it they lie where the plan has them. Look at the take frame by frame, and let a piece
end on the frame after the blow. A closer piece may have its "centre" there too, where the take has the face somewhere else.

The edit may show earlier takes in the place of shots, if the person likes those better: picks.instead. Shots that follow each other give way to
stretches of other takes, at the speed they have, and exactly as long together, so nothing after them moves; and their sounds stay at their
moments of the film. The plan stays as it was approved, and so does every stage before the edit: this is a decision of the edit, and "why" says
whose it is. Such a take was never held against the layout, and has its light in it: look for yourself at sizes and sides on both sides of its
cuts. A stretch may say what a shot says to the edit ("transition", "holds"). A shot with a line or a look can't give way like that.

A shot may set "ambience" (the volume of the take's own sound: 1 is as filmed, 0 mutes it),
"voice_volume" and "music_volume" (1 is the usual level for each), "voice_at" (when its line starts, in
seconds, if not just after the cut), and "continues": true when it goes straight on from the shot before in
the same take, so the two play as one, with no join in picture or sound. A shot made in the edit can have a
"card" (the words on a black title card), "card_at" (when they appear, in seconds; they then stay to the last
frame) and "sound_from" (a shot whose sound rises under it, full as the words appear, and runs to its end). Its "card_picture" is
a picture that is shown in place of words, whole, on black.
It can show a finished film too: "film": {"file": "path", "from": 0, "to": 1.5, "rings": 0.5}, a stretch of it, or all, exactly as long as
the shot, with the sound it has. That goes on for "rings" more seconds and dies away. The film has the shape of this one: a wide film in an
upright one is framed shot by shot first, never with one crop from its middle. "cuts" says at which of its seconds it has cuts of its own.
The film is 1280x720, or 1080x1920 if the plan's settings ask for "aspect" 9:16.
The plan's "music_mix" sets how the music sits: "volume" (0.35 of its own, to stay under a narrator), "fade_in"
(1.5 s) and "fade_out" (2 s).
A shot's "sounds" are its effects: [{"file": "path", "at": 0.5, "volume": 1}], each heard from that many
seconds after the cut until it ends, on into the next shots if it is long.
The plan's "beds" are sounds that go on under the whole film, over every cut: [{"file": "path", "volume": 0.3}], looped,
or from "from" to "to" in seconds. An episode made in stages (it has "beats") is built on them: the takes' own sound,
which is another one in every take, isn't used at all.
A cast member's "effect": "sky" keeps their words dry and clear, with a quiet lower copy under them and
a short, quiet echo behind; while they speak the scene drops 9 dB and its hum (350 to 900 Hz) is
thinned. Sound under any voice is lowered while it speaks. With --scratch a computer says the English
lines that have no recording at all, as in the animatic. --review also shows a shot whose take is
still to come as its newest still, or as a card with its name. A recording whose words are no longer
the plan's words is never used.

Checks (exit 1 if any fails): length within 5% of the plan; loudness -14 LUFS, give or take 1.5,
with no peak above -1 dB, and sound to the end; a file that phones play, its colours marked as the takes' are;
no black or frozen picture for more than half a second, title cards and dips aside; no gap in the scene's
sound at a cut; every line inside its shot.
"""

import functools
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
import episode  # noqa: E402
import grade  # noqa: E402
import images  # noqa: E402
import pageturn  # noqa: E402
import view  # noqa: E402
import voices  # noqa: E402
from images import Refused  # noqa: E402

FPS, WIDTH, HEIGHT, LOUDNESS, PEAK, LEAD = 24, 1280, 720, -14, -1, 0.35
FILMS = {"16:9": (1280, 720), "9:16": (1080, 1920)}  # how large a finished film is, in points
RATE = 48000  # sound samples a second
OVERLAP = 1.0  # seconds that two scenes' sounds share at a cut
SLOWEST = 0.8  # how far a take may be slowed to cover its transitions
PLAYS = ["h264", "yuv420p", "aac"]  # what every phone and browser opens
COLOURS = ("color_range", "color_space", "color_transfer", "color_primaries")  # how a file marks its colours
MUSIC = {"volume": 0.35, "fade_in": 1.5, "fade_out": 2}  # how it sits, unless the plan's "music_mix" says otherwise
EDGES = (0.1, 0.03)  # left out at the start of a take's sound (a model's starts a blink late), and at its end
KEEPS = {"narration": "a line", "wordless": "a voice", "grade": "a look", "made_in": "no take"}  # a shot with any of these can't give way
LEVELS, COMES = ("ambience", "music_volume"), ("transition", "transition_seconds")  # what an earlier take has from the shot it stands in for


def shape(plan, small=False):
    """From here on every film has the shape that this plan's settings ask for. `small` is as large as a rough film is."""
    global WIDTH, HEIGHT
    view.shape(plan)
    size = view.SIZE if small else FILMS[view.aspect_of(plan)]
    if size[0] < size[1] or WIDTH < HEIGHT:  # a wide film has one size only
        WIDTH, HEIGHT = size


def unfit(show, shot):
    """What is wrong with the finished film that a shot shows ("film"), or with its picture on a card, as lines of text."""
    sid, film, card = shot["id"], shot.get("film"), shot.get("card_picture")
    out = [f"{sid}: there is no file '{file}'" for file in (film and film["file"], card) if file and not (show / file).is_file()]
    if out or not film:
        return out
    wide, high = view.picture_size(show / film["file"])
    if abs(wide / high - WIDTH / HEIGHT) > 0.02:
        out.append(f"{sid}: '{film['file']}' is {wide}x{high}, another shape than this film: frame it shot by shot first")
    long = film.get("to", seconds_of(show / film["file"])) - film.get("from", 0)
    if abs(long - shot["seconds"]) > 0.5 / FPS:
        out.append(f"{sid}: it shows {long:g} s of '{film['file']}', but lasts {shot['seconds']:g} s")
    return out


def seconds_of(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return float(out.stdout.strip().rstrip(","))


def words_of(takes, path):
    """What a recording says, from the cost log (a hand-trimmed copy, take1_cut.wav, says what take1 does)."""
    name = path.replace("_cut.", ".")
    return next((c.get("words") for c in takes["calls"] if c.get("file") == name), None)


def newest_that_fits(takes, sid, lang, secs, show, words):
    for c in reversed(takes["calls"]):
        if c["step"] == "narration" and c["id"] == f"{sid}_{lang}" and c["status"] == "ok":
            if c.get("words", words) != words:
                continue
            if voices.length((show / c["file"]).read_bytes()) <= secs:
                return c["file"]
    return None


def scratch(show, plan, takes, lang, folder):
    """takes.json as a review reads it, with a computer's voice for each English line that isn't recorded yet, saved in `folder`."""
    import roughcut  # here, because it needs this file first
    primary, picks = episode.languages(plan)[0], takes.get("picks", {})
    if lang != "en" or not roughcut.speaks():
        return takes
    theirs = dict(picks.get("voices", {}).get(lang, {}))
    for shot in plan["shots"]:
        sid, words = shot["id"], episode.narration(shot, lang, primary).strip()
        if words and not theirs.get(sid) and not newest_that_fits(takes, sid, lang, shot["seconds"], show, words):
            theirs[sid] = roughcut.said(words, shot.get("speaker", "narrator") == "narrator", shot["seconds"], Path(folder) / f"{sid}.wav")
    return {**takes, "picks": {**picks, "voices": {**picks.get("voices", {}), lang: theirs}}}


def misfits(plan, takes):
    """What is wrong with the earlier takes that the edit shows in the place of shots (picks.instead), as lines of text."""
    out, shots, runs = [], plan["shots"], takes.get("picks", {}).get("instead", [])
    order, gone = [s["id"] for s in shots], {sid for run in runs for sid in run.get("shots", [])}
    names = [sid for sid in order if sid not in gone] + [one.get("id") for run in runs for one in run.get("show", [])]
    for run in runs:
        ids, show = run.get("shots", []), run.get("show", [])
        called, at = f"in the place of {', '.join(ids) or 'nothing'}", order.index(ids[0]) if ids and ids[0] in order else 0
        if not ids or order[at:at + len(ids)] != ids:
            out.append(f"{called}: 'shots' must name shots that follow each other, in their order")
            continue
        if not show or not all(one.get("id") and one.get("take") and all(isinstance(one.get(k), (int, float)) for k in ("from", "to"))
                               and 0 <= one["from"] < one["to"] for one in show):
            out.append(f"{called}: every stretch in 'show' needs an 'id' and a 'take', and its 'from' and 'to' in seconds")
            continue
        if not str(run.get("why", "")).strip():
            out.append(f"{called}: 'why' must say who likes the earlier take better, and what is better in it")
        old, after = shots[at:at + len(ids)], shots[at + len(ids):][:1]
        now, long = sum(one["to"] - one["from"] for one in show), sum(s["seconds"] for s in old)
        if abs(now - long) > 0.5 / FPS:
            out.append(f"{called}: what is shown lasts {now:g} s, and what it replaces {long:g} s: make the two the same, or all that follows moves")
        out += [f"{s['id']}: it has {what}, so it can't give way to an earlier take" for s in old for key, what in KEEPS.items()
                if s.get(key) and s[key] != "video"]
        out += [f"{s['id']}: it goes straight on from {ids[-1]}, so that can't give way to an earlier take without it" for s in after
                if s.get("continues") or s.get("continuous")]
    out += [f"{s['id']}: it takes its sound from {s['sound_from']}, which gives way to an earlier take" for s in shots if s.get("sound_from") in gone]
    return out + [f"two shots of the film are called {sid}" for sid in dict.fromkeys(names) if sid and names.count(sid) > 1]


def as_cut(plan, takes):
    """(the plan, the picks) of the film as the edit shows it, with the earlier takes that stand in for shots (picks.instead) as shots of their own.
    It is for whatever looks at the film: the plan itself, and what was approved before the edit, stay as they are."""
    picks = takes.get("picks", {})
    if not picks.get("instead"):
        return plan, takes
    if wrong := misfits(plan, takes):
        raise Refused("; ".join(wrong))
    runs, gone = {run["shots"][0]: run for run in picks["instead"]}, {sid for run in picks["instead"] for sid in run["shots"]}
    shots, chosen, trims = [], *({sid: v for sid, v in picks.get(kind, {}).items() if sid not in gone} for kind in ("shots", "trims"))
    for shot in plan["shots"]:
        if shot["id"] not in gone:
            shots.append(shot)
        if shot["id"] not in runs:
            continue
        show, old, at = runs[shot["id"]]["show"], [], 0.0
        for s in (s for s in plan["shots"] if s["id"] in runs[shot["id"]]["shots"]):
            old.append((at, s))
            at += s["seconds"]
        heard, at = [(begins + x["at"], x) for begins, s in old for x in s.get("sounds", [])], 0.0
        for n, one in enumerate(show):
            until = at + one["to"] - one["from"] if n + 1 < len(show) else math.inf
            under = next(s for begins, s in reversed(old) if begins <= at + 1e-6)
            mine = [{**x, "at": round(when - at, 4)} for when, x in heard if (at if n else -math.inf) - 1e-6 <= when < until - 1e-6]
            shots.append({**{k: under[k] for k in LEVELS if k in under}, **{k: shot[k] for k in COMES if k in shot and n == 0},
                          **{k: v for k, v in one.items() if k not in ("take", "from", "to")}, "seconds": one["to"] - one["from"],
                          **({"sounds": mine} if mine else {})})
            chosen[one["id"]], trims[one["id"]], at = one["take"], {"from": one["from"], "to": one["to"]}, until
    return {**plan, "shots": shots}, {**takes, "picks": {**{k: v for k, v in picks.items() if k != "instead"}, "shots": chosen, "trims": trims}}


def in_pieces(show, ep, plan, takes, shot, item):
    """An entry of the cutting list as one for each piece of its shot: stretches of the same take, and the first has all that is heard."""
    import layout  # here, because these need this file first
    import takes as filmed
    sid, out = shot["id"], []
    lie = filmed.pieces(shot, takes, item["take"], seconds_of(show / item["take"]), beats.spare(plan, sid))
    seen = filmed.views(show, layout.load(ep), plan, shot, takes, item["take"])
    for n, (piece, (a, b), part) in enumerate(zip(beats.pieces(shot), lie, seen)):
        if not part:
            raise Refused(f"{sid}: its piece {n + 1} is closer on '{piece['on']}', who isn't in the picture then")
        out.append({**item, "start": item["start"] + piece["at"], "seconds": piece["until"] - piece["at"], "part": part,
                    "trim": {"from": a, "to": b}, **({"id": f"{sid}_{n + 1}", "transition": ("", 0), "voice": None, "sounds": [], "beds": [],
                                                      "music_volume": 1} if n else {})})
    return out


def cutting_list(show, plan, takes, cast, lang, review=False, ep=None):
    """One entry per shot, or per piece of a shot that is cut: what to show, what is heard, and when. Refused if anything is missing. The
    episode's folder, `ep`, has the layout, which knows how close a piece is, and the light that is drawn over the takes (tools/light.py)."""
    plan, takes = as_cut(plan, takes)
    picks, primary = takes.get("picks", {}), episode.languages(plan)[0]
    out, missing, t = [], [], 0.0
    for shot in plan["shots"]:
        sid, secs = shot["id"], shot["seconds"]
        item = {"id": sid, "start": t, "seconds": secs, "lasts": secs, "part": None,
                "ambience": shot.get("ambience", 0 if "beats" in plan else 1),
                "voice_volume": shot.get("voice_volume", 1), "music_volume": shot.get("music_volume", 1),
                "card": shot.get("card", "") if shot.get("made_in") == "edit" else None,
                "card_at": shot.get("card_at", 0), "sound": None, "still": None, "pending": False,
                "continues": bool(shot.get("continues")), "transition": episode.transition(shot),
                "head": 0, "tail": 0, "rise": 0, "sink": 0, "early": 0, "late": 0,
                "sounds": shot.get("sounds", []), "mix": {**MUSIC, **plan.get("music_mix", {})},
                "beds": plan.get("beds", []) if not out else [], "sinks_to": "black", "rises_from": "black",
                "take": None, "voice": None, "effect": None, "grade": shot.get("grade"), "film": None,
                "trim": picks.get("trims", {}).get(sid)}
        t += secs
        if shot.get("made_in", "video") == "video":
            item["take"] = picks.get("shots", {}).get(sid)
            if not item["take"] and review:
                item.update(pending=True, card=f"{sid} to come", still=images.newest_still(takes, sid, show))
            elif not item["take"] or not (show / item["take"]).is_file():
                missing.append(f"{sid}: no picked take")
        elif shot.get("film") or shot.get("card_picture"):
            missing += unfit(show, shot)
            if shot.get("film"):
                a = shot["film"].get("from", 0)
                item.update(take=shot["film"]["file"], trim={"from": a, "to": a + secs}, film=shot["film"].get("rings", 0),
                            ambience=shot.get("ambience", 1), card=None)
            else:
                item.update(still=shot["card_picture"], card="")
        elif shot.get("sound_from"):
            other = shot["sound_from"]
            item["sound"] = picks.get("shots", {}).get(other)
            item["trim"] = picks.get("trims", {}).get(other)
            if not item["sound"] or not (show / item["sound"]).is_file():
                missing.append(f"{sid}: no picked take for the sound of '{other}'")
        missing += [f"{sid}: no sound file '{s['file']}'" for s in item["sounds"] + item["beds"] if not (show / s["file"]).is_file()]
        if item["grade"] and not (show / item["grade"]["look"]).is_file():
            missing.append(f"{sid}: there is no look '{item['grade']['look']}'")
        words = episode.narration(shot, lang, primary).strip() or shot.get("wordless")
        if words:
            item["voice"] = picks.get("voices", {}).get(lang, {}).get(sid)
            if not item["voice"] and review:
                item["voice"] = newest_that_fits(takes, sid, lang, secs, show, words)
            if not item["voice"] or not (show / item["voice"]).is_file():
                missing.append(f"{sid}: no picked voice in '{lang}'")
            elif (words_of(takes, item["voice"]) or words) != words:
                missing.append(f"{sid}: its picked voice says other words than the plan")
            else:
                long = voices.length((show / item["voice"]).read_bytes())
                if long > secs + 0.01:
                    missing.append(f"{sid}: its line runs {long - secs:.1f} s past the shot")
                item["voice_seconds"] = long
                lead = min(shot.get("voice_at", LEAD), max(0, secs - long) / (1 if "voice_at" in shot else 2))
                item["voice_at"] = round(item["start"] + lead, 3)
            who = shot.get("speaker", "narrator")
            item["effect"] = cast.get(who, {}).get("effect")
        there = item["take"] and (show / item["take"]).is_file()
        mine = in_pieces(show, ep, plan, takes, shot, item) if shot.get("cuts") and there else [item]
        if ep and there and item["film"] is None:
            import light  # here, because it needs this file first
            for one in mine:
                one["take"] = light.lit(show, ep, plan, shot, item["take"], review)
        out += mine
    if missing:
        raise Refused("; ".join(missing))
    for a, b in zip(out, out[1:]):  # what each pair shares: picture (tail, head), dark (sink, rise), sound
        kind, over = b["transition"]
        half = round(over / 2 * FPS) / FPS
        if kind in ("dip", "flash"):
            a["sink"] = b["rise"] = half
            a["sinks_to"] = b["rises_from"] = "white" if kind == "flash" else "black"
        elif kind:
            a["tail"] = b["head"] = half
        if not b["continues"]:
            a["late"] = b["early"] = max(b["head"], min(OVERLAP / 2, a["seconds"] / 2, b["seconds"] / 2))
    return out


def stretches(cuts):
    """The cut as stretches of film: a shot that continues the last one is more of the same stretch."""
    out = []
    for c in cuts:
        if out and c["continues"] and c["take"] and c["take"] == out[-1][-1]["take"]:
            out[-1].append(c)
        else:
            out.append([c])
    return out


def own_sound(source, sid, a, b, speed, at, seconds):
    """Filters for a take's own sound from `at` (seconds into the slowed take; below 0 is before it starts).

    Where the take has no more sound it turns round and plays back, so a cut can overlap it. Gives the
    finished filters, and the start of one more for the caller to end."""
    long = (b - a) / speed
    skip, leave = (round(min(e, long / 4) * RATE) for e in EDGES)
    good = round(long * RATE) - skip - leave
    first = max(0, good - skip + round(at * RATE))
    tempo = f"atempo={speed:.5f}," if abs(speed - 1) > 1e-6 else ""
    return [f"{source}atrim={a}:{b},asetpts=PTS-STARTPTS,{tempo}aresample={RATE},"
            f"aformat=channel_layouts=stereo,apad,atrim=start_sample={skip}:end_sample={skip + good},"
            f"asetpts=PTS-STARTPTS,asplit=2[on{sid}][to{sid}]",
            f"[to{sid}]areverse[ro{sid}]"], (
        f"[ro{sid}][on{sid}]concat=n=2:v=0:a=1,aloop=loop=-1:size={2 * good},"
        f"atrim=start_sample={first}:end_sample={first + round(seconds * RATE)},asetpts=PTS-STARTPTS,")


def nearer(part):
    """The filter that shows only a part of a picture: (left, top, how much of its width and height)."""
    left, top, share = part or (0, 0, 1)
    return "" if share == 1 else f"crop=iw*{share:.5f}:ih*{share:.5f}:iw*{left:.5f}:ih*{top:.5f},"


def filled():
    """The filter that fills the picture with a still, its light in a film's range: a still has another one, and newer ffmpegs
    leave it at that unless they are asked."""
    return f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:out_range=tv,crop={WIDTH}:{HEIGHT},"


def faded(way, start, frames, colour):
    """A fade in from black or white, or out to it. ffmpeg only fades to white in RGB, and on the way there and back the
    takes' colours lose their marks, so a flash is made as a dip of the picture with its light and dark changed over."""
    fade, over = f"fade=t={way}:s={start}:n={frames},", "lutyuv=y=251-val:u=256-val:v=256-val,"
    return over + fade + over if colour == "white" else fade


def whole(source, sid, c):
    """Filters for the sound of a finished film: as it is, from its first moment to its last, and then on for as long as it "rings"."""
    a, long, rings = c["trim"]["from"], c["seconds"], c["film"]
    fade = f"afade=t=out:st={long:.3f}:d={rings:g}," if rings else ""
    return (f"{source}atrim={a}:{a + long + rings},asetpts=PTS-STARTPTS,aresample={RATE},aformat=channel_layouts=stereo,"
            f"volume={c['ambience']},afade=t=in:d=0.005,{fade}adelay={round(c['start'] * RATE)}S:all=1[a{sid}]")


def scenes(cuts, show, music=None, length_of=seconds_of, marks=""):
    """(ffmpeg inputs, filters for the picture, [v], filters for all that is heard but the lines, [bed]).

    `marks` is the filter that marks a card's colours as the takes' are: one unmarked piece, and newer
    ffmpegs leave the whole film unmarked."""
    inputs, f, sounds, pictures = [], [], [], []
    total, film = sum(c["seconds"] for c in cuts), stretches(cuts)
    sounds.append(f"anullsrc=r={RATE}:cl=stereo,atrim=0:{total}[hush]")
    heard = ["[hush]"]
    for n, run in enumerate(film):
        i, c, last, sid = len(inputs), run[0], run[-1], run[0]["id"]
        end = last["start"] + last["seconds"]
        secs, head, tail = end - c["start"], c["head"], last["tail"]
        long = head + secs + tail  # what the picture has to cover
        frames = round(end * FPS) - round(c["start"] * FPS) + round((head + tail) * FPS)
        dips = "".join((faded("in", 0, round(c["rise"] * FPS), c["rises_from"]) if c["rise"] else "",
                        faded("out", frames - round(last["sink"] * FPS), round(last["sink"] * FPS), last["sinks_to"])
                        if last["sink"] else ""))
        turned, g = "", c["grade"]
        if g:
            start, stop = (round((head + g[at]) * FPS) for at in ("from", "to"))
            turned = grade.turned(show / g["look"], start, stop - start, marks_of(show / c["take"]) if c["take"] else marks, sid)
        finish = f"trim=end_frame={frames},{turned}{dips}setpts=PTS-STARTPTS,settb=1/{FPS}[v{sid}]"
        early, late = 0 if c["sound"] else c["early"], last["late"]
        rise = (f"afade=t=in:d={c['card_at'] + 0.4:.2f}," if c["sound"]  # up slowly, full as the words appear
                else f"afade=t=in:d={2 * early:.3f}:curve=qsin," if early
                else "" if c["continues"] else "afade=t=in:d=0.08,")
        fall = (f"afade=t=out:st={early + secs - late:.3f}:d={2 * late:.3f}:curve=qsin," if late
                else "" if n + 1 < len(film) and film[n + 1][0]["continues"]
                else f"afade=t=out:st={early + secs - 0.12:.3f}:d=0.12,")
        if c["take"]:
            inputs.append(["-i", str(show / c["take"])])
            a, b = (c["trim"] or {}).get("from", 0), (last["trim"] or {}).get("to") or length_of(show / c["take"])
            trimmed, speed = c["trim"] or last["trim"], (b - a) / long
            least = SLOWEST * (min(1, (b - a) / secs) if trimmed else 1)  # a trim may be slowed on purpose as well
            if head + tail and speed < least:
                raise Refused(f"{sid}: {b - a:g} s of film can't cover {long:g} s, transitions included: it would "
                              f"play at {speed:.0%} of its speed (at least {least:.0%}); shorten them or film more")
            if not trimmed:  # a whole take is only ever slowed for its transitions
                speed = min(1, speed) if head + tail else 1
            speed = max(0.5, speed)
            f.append(f"[{i}:v:0]trim={a}:{b},setpts=(PTS-STARTPTS)/{speed:.5f},fps={FPS},{nearer(c['part'])}scale={WIDTH}:{HEIGHT},"
                     f"setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=2,{finish}")
            if c["film"] is None:
                done, sound = own_sound(f"[{i}:a:0]", sid, a, b, speed, head - early, early + secs + late)
            else:
                done, sound = [whole(f"[{i}:a:0]", sid, c)], None
                heard.append(f"[a{sid}]")
                sounds += done
            steps = "+".join(f"{x['ambience'] - (run[k - 1]['ambience'] if k else 0):g}"
                             f"*gte(t,{early + x['start'] - c['start'] if k else 0:g})" for k, x in enumerate(run))
            level = (f"volume='{steps}':eval=frame" if len({x["ambience"] for x in run}) > 1
                     else f"volume={c['ambience']}")
        else:
            text, sound = re.sub(r"[^\w .!?-]", "", c["card"] or ""), None
            if c["still"]:
                inputs.append(["-loop", "1", "-framerate", str(FPS), "-t", str(long), "-i", str(show / c["still"])])
            else:
                inputs.append(["-f", "lavfi", "-t", str(long), "-i", f"color=black:s={WIDTH}x{HEIGHT}:r={FPS}"])
            size = 150 if WIDTH > HEIGHT else min(150, round(1.5 * WIDTH / max(1, len(text))))
            words = (f"drawtext=text='{text}':fontsize={size}:fontcolor=0xF8C43D:x=(w-tw)/2:y=(h-th)/2,"
                     + (f"fade=t=in:st={c['card_at'] + head}:d=0.3," if c["card_at"]
                        else f"fade=t=in:d=0.4,fade=t=out:st={head + secs - 0.7:.2f}:d=0.6,") if text else "")
            if c["still"] and not c["pending"]:
                words = (f"format=rgba,premultiply=inplace=1,format=rgb24,scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease:out_range=tv,"
                         f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:black,") + (f"fade=t=in:st={c['card_at'] + head}:d=0.3," if c["card_at"] else "")
            if c["pending"]:  # a label for the draft, not a title
                words = (f"{filled()}drawtext=text='{text}':fontsize=34:fontcolor=white:box=1:boxcolor=black@0.6:"
                         "boxborderw=12:x=30:y=h-th-30,")
            f.append(f"[{i}:v:0]{words}setsar=1,format=yuv420p,{marks}{finish}")
            if c["sound"]:
                trim, k = c["trim"] or {}, len(inputs)
                inputs.append(["-i", str(show / c["sound"])])
                a, b = trim.get("from", 0), trim.get("to") or length_of(show / c["sound"])
                done, sound = own_sound(f"[{k}:a:0]", sid, a, b, 1, 0, secs + late)
                level = f"volume={c['ambience']}"
        if sound:
            sounds += done + [f"{sound}{level},{rise}{fall}adelay={round((c['start'] - early) * RATE)}S:all=1[a{sid}]"]
            heard.append(f"[a{sid}]")
        # only the frames that two shots share go through a transition; all the others stay as they were filmed
        shared, leaving = round(2 * head * FPS), frames - round(2 * tail * FPS)
        parts = [("in", 0, shared), ("on", shared, leaving), ("out", leaving, frames)]
        parts = [(name, a, b) for name, a, b in parts if b > a]
        f.append(f"[v{sid}]split={len(parts)}" + "".join(f"[{name}{sid}]" for name, _, _ in parts))
        f += [f"[{name}{sid}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[{name}_{sid}]"
              for name, a, b in parts]
        if head:
            pair, over = (f"[out_{film[n - 1][0]['id']}]", f"[in_{sid}]"), 2 * head
            if c["transition"][0] == "page":
                f += pageturn.filters(*pair, f"[x{sid}]", over, WIDTH, HEIGHT)
            else:
                f.append(f"{''.join(pair)}xfade=transition=fade:duration={over:.5f}:offset=0,format=yuv420p[x{sid}]")
            pictures.append(f"[x{sid}]")
        pictures.append(f"[on_{sid}]")
    f.append(f"{''.join(pictures)}concat=n={len(pictures)}:v=1:a=0,format=yuv420p[v]")
    for c in cuts:
        for s in c["sounds"]:
            i = len(inputs)
            inputs.append(["-i", str(show / s["file"])])
            sounds.append(f"[{i}:a:0]aresample={RATE},aformat=channel_layouts=stereo,volume={s.get('volume', 1)},"
                          f"adelay={round((c['start'] + s['at']) * RATE)}S:all=1[fx{i}]")
            heard.append(f"[fx{i}]")
        for b in c["beds"]:
            i, start, end = len(inputs), b.get("from", 0), min(b.get("to", total), total)
            inputs.append(["-stream_loop", "-1", "-i", str(show / b["file"])])
            sounds.append(f"[{i}:a:0]aresample={RATE},aformat=channel_layouts=stereo,atrim=0:{end - start:.3f},volume={b.get('volume', 1)},"
                          f"afade=t=in:d=0.3,afade=t=out:st={end - start - 0.5:.3f}:d=0.5,adelay={round(start * RATE)}S:all=1[bed{i}]")
            heard.append(f"[bed{i}]")
    bed = "[scene]" if music else "[bed]"
    sounds.append(f"{''.join(heard)}amix=inputs={len(heard)}:duration=first:normalize=0{bed}")
    if music:
        i, mix = len(inputs), cuts[0]["mix"]
        level = f"{mix['volume']:g}" + "".join(  # each change eases in and out over half a second
            f"*(1+({c['music_volume']}-1)*clip((t-{c['start']})*2,0,1)*clip(({c['start'] + c['lasts']}-t)*2,0,1))"
            for c in cuts if c["music_volume"] != 1)
        inputs.append(["-stream_loop", "-1", "-i", str(show / music)])
        fades = (f",afade=t=in:d={mix['fade_in']:g}" if mix["fade_in"] else "") + (
            f",afade=t=out:st={total - mix['fade_out']:g}:d={mix['fade_out']:g}" if mix["fade_out"] else "")
        sounds.append(f"[{i}:a:0]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total},"
                      f"volume='{level}':eval=frame{fades}[music]")
        sounds.append("[scene][music]amix=inputs=2:duration=first:normalize=0[bed]")
    return inputs, f, sounds


def lines(cuts, show, inputs, name="voice"):
    """(filters for one language's lines, each in its place, as [name]; when a voice from the sky speaks)."""
    # laid over silence as long as the film: ffmpeg's adelay may give a line's wait no time, and a cut by time drops it
    f = [f"anullsrc=r={RATE}:cl=stereo,atrim=0:{sum(c['seconds'] for c in cuts)}[hush{name}]"]
    spoken, gates = [f"[hush{name}]"], []
    for c in cuts:
        if c["voice"]:
            i = len(inputs)
            inputs.append(["-i", str(show / c["voice"])])
            at, sid, source = int(c["voice_at"] * 1000), f"{c['id']}{name}", f"[{i}:a:0]"
            if c["effect"] == "sky":
                f.append(f"{source}aresample=48000,asplit=3[dry{sid}][deep{sid}][far{sid}]")
                f.append(f"[deep{sid}]asetrate=36000,aresample=48000,atempo=1.33333,lowpass=f=500,"
                         f"volume=0.3[low{sid}]")
                f.append(f"[far{sid}]adelay=140,highpass=f=300,lowpass=f=2500,volume=0.1[back{sid}]")
                f.append(f"[dry{sid}][low{sid}][back{sid}]amix=inputs=3:duration=longest:normalize=0[sky{sid}]")
                source = f"[sky{sid}]"
                a, b = c["voice_at"] - 0.3, c["voice_at"] + c["voice_seconds"] + 0.4
                gates.append(f"clip((t-{a:.3f})/0.3,0,1)*clip(({b:.3f}-t)/0.4,0,1)")
            f.append(f"{source}aresample=48000,aformat=channel_layouts=stereo,volume={c['voice_volume']},"
                     f"adelay={at}|{at}[n{sid}]")
            spoken.append(f"[n{sid}]")
    f.append(f"{''.join(spoken)}amix=inputs={len(spoken)}:duration=first:normalize=0[{name}]")
    return f, gates


def lowered(gates):
    """Filters that turn [bed] down while [key] speaks, as [low]."""
    f, bed = [], "[bed]"
    if gates:  # 1 while a voice from the sky speaks, 0 the rest of the time, eased between
        now = functools.reduce("max({},{})".format, gates)
        f.append("[bed]asplit=2[open][shut]")
        f.append(f"[open]volume='1-({now})':eval=frame[full]")
        f.append(f"[shut]equalizer=f=620:t=h:w=560:g=-12,volume='0.355*({now})':eval=frame[low9]")
        f.append("[full][low9]amix=inputs=2:duration=first:normalize=0[thin]")
        bed = "[thin]"
    return f + [f"{bed}[key]sidechaincompress=threshold=0.02:ratio=6:attack=40:release=500[low]"]


def graph(cuts, show, music=None, length_of=seconds_of, marks=""):
    """(ffmpeg inputs, filter graph) for the whole cut: its picture, [v], and its sound, [out]."""
    inputs, f, sounds = scenes(cuts, show, music, length_of, marks)
    bed = "[bed]"
    if any(c["voice"] for c in cuts):
        said, gates = lines(cuts, show, inputs)
        sounds += said + ["[voice]asplit=2[say][key]"] + lowered(gates)
        sounds.append("[low][say]amix=inputs=2:duration=first:normalize=0[mix]")
        bed = "[mix]"
    return inputs, ";".join(f + sounds + [f"{bed}alimiter=limit=0.9[out]"])


def ffmpeg(*args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *args], capture_output=True, text=True)
    if r.returncode:
        raise Refused("ffmpeg failed: " + r.stderr[-900:])
    return r.stderr


def measured(log):
    """(loudness in LUFS, highest true peak in dB) from what ffmpeg's ebur128 filter printed."""
    return (float(re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", log)[-1]),
            float(re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", log)[-1]))


def levels(path):
    """(loudness in LUFS, highest true peak in dB) of the whole file."""
    return measured(ffmpeg("-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"))


def loudness(path):
    return levels(path)[0]


def about(path, stream, *keys):
    """What the file says of itself: the values of `keys` for its first "v" or "a" stream."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", f"{stream}:0", "-show_entries",
                          "stream=" + ",".join(keys), "-of", "json", str(path)], capture_output=True, text=True)
    found = (json.loads(out.stdout or "{}").get("streams") or [{}])[0]
    return [found.get(k, "unknown") for k in keys]


def faults(path, cuts, like=None):
    """What is wrong with the finished file, as lines of text. `like` is a take whose colours it should have."""
    out, plan = [], sum(c["seconds"] for c in cuts)
    kind = about(path, "v", "codec_name", "pix_fmt") + about(path, "a", "codec_name")
    if kind != PLAYS:  # the tools here open far more than a phone does, so nothing else would notice
        out.append(f"phones may not play it: it is {', '.join(kind)}, not {', '.join(PLAYS)}")
    if like and about(path, "v", *COLOURS) != about(like, "v", *COLOURS):
        out.append("its colours are not marked as the takes' are, so they may look different")
    got = seconds_of(path)
    if abs(got - plan) > 0.05 * plan:
        out.append(f"it is {got:.1f} s long; the plan says {plan:g} s")
    heard = float(about(path, "a", "duration")[0])
    if heard < got - 0.1:
        out.append(f"its sound ends at {heard:.1f} s, before the picture")
    level, peak = levels(path)
    if abs(level - LOUDNESS) > 1.5:
        out.append(f"its loudness is {level:g} LUFS; it should be near {LOUDNESS}")
    if peak > PEAK:
        out.append(f"it peaks at {peak:g} dB; at most {PEAK}")
    cards = [(c["start"], c["start"] + c["seconds"]) for c in cuts if not c["take"]]
    dark = [(c["start"] - c["rise"], c["start"] + c["rise"]) for c in cuts if c["rise"] and c["rises_from"] == "black"]
    log = ffmpeg("-i", str(path), "-vf", "blackdetect=d=0.5:pix_th=0.05,freezedetect=n=-60dB:d=0.5",
                 "-af", "silencedetect=n=-60dB:d=0.02", "-f", "null", "-")
    for what, word in (("black", "black"), ("freeze", "frozen")):
        starts, ends = ([float(x) for x in re.findall(rf"{what}_{edge}:\s*([\d.]+)", log)] for edge in ("start", "end"))
        for at, to in zip(starts, ends + [got]):
            dip = next((b for a, b in dark if a - 0.1 <= at < b), None)
            if dip and to <= dip + 0.1:
                continue
            at = dip or at  # still dark after the dip
            if not any(a - 0.1 <= at < b for a, b in cards):
                out.append(f"the picture is {word} at {at:.1f} s")
    quiet = [(float(a), float(b)) for a, b in re.findall(
        r"silence_start: (-?[\d.]+).*?silence_end: ([\d.]+)", log, re.S)]
    for a, b in zip(cuts, cuts[1:]):
        heard = all((c["take"] or c["sound"]) and c["ambience"] for c in (a, b))
        if heard and any(start < b["start"] + b["early"] and end > b["start"] - b["early"] for start, end in quiet):
            out.append(f"the sound drops out at the cut at {b['start']:.1f} s")
    return out


def opened(show, ep):
    """(plan, takes, cast by id) of an episode. Refused if its plan has a fault."""
    plan = episode.load(ep / "episode.json")
    found = episode.problems(plan)
    if found:
        raise Refused("; ".join(found))
    return plan, images.load_takes(ep), images.cast_of(show, ep)


def marks_of(take):
    """The filter that marks a picture's colours as a take's are, ready to go before another filter."""
    return "setparams=range={}:colorspace={}:color_trc={}:color_primaries={},".format(
        *about(take, "v", *COLOURS)) if take else ""


def make(show, ep, lang, out, review=False, spoken=False):
    show, ep, out = Path(show), Path(ep), Path(out)
    plan, takes, cast = opened(show, ep)
    shape(plan)
    with tempfile.TemporaryDirectory() as tmp:
        if review and spoken:
            takes = scratch(show, plan, takes, lang, Path(tmp).resolve())
        cuts = cutting_list(show, plan, takes, cast, lang, review, ep)
        return cuts, film(show, cuts, takes.get("picks", {}).get("music"), out)


def film(show, cuts, music, out):
    """Make the film of a cutting list, and return what is wrong with it."""
    first = next((show / c["take"] for c in cuts if c["take"]), None)
    inputs, filters = graph(cuts, show, music, marks=marks_of(first))
    raw = out.with_name(out.stem + ".raw.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        ffmpeg(*[a for i in inputs for a in i], "-filter_complex", filters, "-map", "[v]", "-map", "[out]",
               "-c:v", "libx264", "-crf", "20", "-preset", "fast", "-c:a", "aac", "-b:a", "256k", str(raw))
        gain = LOUDNESS - loudness(raw)
        ffmpeg("-i", str(raw), "-c:v", "copy", "-af",
               f"volume={gain:.2f}dB,alimiter=limit=0.79:level=false", "-ar", "48000",
               "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out))
    finally:
        raw.unlink(missing_ok=True)
    return faults(out, cuts, first)


def main(argv):
    args = [a for a in argv[1:] if a not in ("--review", "--scratch")]
    if len(args) != 4 or any(a.startswith("--") for a in args) or "--scratch" in argv and "--review" not in argv:
        print("usage: assemble.py SHOW_DIR EPISODE_DIR LANG OUT.mp4 [--review [--scratch]]")
        return 2
    try:
        cuts, wrong = make(*args, review="--review" in argv, spoken="--scratch" in argv)
    except (Refused, OSError, ValueError) as e:
        print(f"refused: {e}")
        return 1
    print(f"wrote {args[3]}: {len(cuts)} {'pieces' if any(c['lasts'] != c['seconds'] for c in cuts) else 'shots'}, "
          f"{sum(c['seconds'] for c in cuts):g} s, {loudness(args[3]):g} LUFS")
    print("\n".join(wrong) if wrong else "ok: length, loudness, picture and lines all pass")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
