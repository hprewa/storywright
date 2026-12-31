"""Check the takes of a staged shot before one is picked, each check by a tool instead of by eye.

    python3 tools/takes.py check SHOW_DIR EPISODE_DIR SHOT_ID [FILE ...]    # its takes, or these; the best one first
    python3 tools/takes.py picked SHOW_DIR EPISODE_DIR                      # every picked take, as the motion gate does
    python3 tools/takes.py stills SHOW_DIR EPISODE_DIR                      # the colours of the picked keyframes

- settle: the part to be used still moves at its end, and stays clear of the take's last second, where a generated clip
  slows down. The part is the shot's trim in takes.json (picks, trims); without one, it starts a second in. At a
  "continuous" join it runs to the very end, on which the next clip starts. Of a shot that the edit cuts (its "cuts",
  tools/beats.py) every piece is checked by itself, and what lies between two of them, which nobody sees, isn't.
- scale: everyone is there, at the size of the start and end stills (tools/scale.py).
- colour: everyone keeps their colours. A take is held against its stills, a still against the sheets. Someone's
  "marks" in cast.json are the small things that make them who they are, and must not get lost on the way. In a still
  there must be about as much of them as the layout shows at that distance; two red specks aren't red eyes:

      {"id": "giant", "key": {...}, "marks": {"red eyes": {"hue": [350, 372], "saturation": [0.7, 1], "value": [0.7, 1]}}}

- smear: no part of anyone loses its detail for longer than a blink and gets it back, as when a claw melts in a step.
- aim: a piece that is closer "on" someone has their head in it. In a real take they are never quite where the plan has them; where they
  are, the piece gets its own "centre" (picks, cuts: tools/assemble.py).

The plan can say that something is meant: a shot's "holds" (it ends still), "soft" (someone is lost in dust or in a
blur), "lit" (a light changes their colours): each says why, and that check lets the shot be.

No check can see dust, damage or tiredness, and they are what a take and a still leave out most easily. So what the beats put on
somebody (their "state", tools/beats.py) is listed with every check, "by eye", for each picture and each shot that has to show it.
"""

import colorsys
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble  # noqa: E402
import beats  # noqa: E402
import cuts  # noqa: E402
import fingerprints  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import moves  # noqa: E402
import scale  # noqa: E402
import view  # noqa: E402
from images import Refused  # noqa: E402

LEAD = 1.0  # seconds filmed before the beat and after it; the last of them is never used
FPS, WIDE, HIGH, ACROSS, DOWN = 24, 640, 360, 32, 18  # how the smear check looks: 32 by 18 parts of the picture
THEIRS, FINE, LOST, PARTS, FRAMES = 0.3, 4, 0.5, 5, 3  # a part is theirs; has detail; has lost it; so many parts, so long
HUE, SATURATION, VALUE = 14, 0.16, 0.18  # how far someone's colours may drift in a take: degrees, and shares
GREYISH = 0.3  # below this saturation a colour is nearly grey: any light turns its hue, and hardly anyone sees it, so the hue counts for less
LIGHT = 1.8  # a scene's light changes a sheet's colours, so a still may be this many times further off
STEP, MARK = 4, 12  # looks at the colours each second; points of a mark's colour that are more than noise
EDGE = 0.02  # of the picture: so much of a head may lie above a closer piece


def used(shot, takes, file, length, spare=(1, 1)):
    """(from, to): the part of a take that goes into the film, in seconds. At a continuous join it runs to the very end of the take
    (`spare`: beats.spare)."""
    trim = takes.get("picks", {}).get("trims", {}).get(shot["id"])
    if trim and takes["picks"].get("shots", {}).get(shot["id"]) in (file, None):
        return trim["from"], trim["to"]
    before, after = (LEAD * one for one in spare)
    start = min(before, max(0, length - after - beats.action(shot)))
    return start, start + beats.action(shot) if after else length


def told(shot, takes, file):
    """What takes.json says of the pieces of a shot in a take, if it is the picked one (picks, cuts); or None."""
    said = takes.get("picks", {}).get("cuts", {}).get(shot["id"])
    if not said or not shot.get("cuts") or takes["picks"].get("shots", {}).get(shot["id"]) not in (file, None):
        return None
    if len(said) != len(shot["cuts"]):
        raise Refused(f"{shot['id']}: takes.json has {len(said)} pieces for it (picks, cuts), and the plan {len(shot['cuts'])}")
    return said


def pieces(shot, takes, file, length, spare=(1, 1)):
    """[(from, to)]: where the pieces of a shot lie in a take, in seconds; one, if the edit doesn't cut it. A blow never lands at the very
    moment that was planned, so takes.json may say where they lie. Else they lie where the plan has them."""
    said, (start, end) = told(shot, takes, file), used(shot, takes, file, length, spare)
    fast = (end - start) / beats.action(shot)
    return [(p["from"], p["to"]) for p in said] if said else [(start + p["from"] * fast, start + p["to"] * fast) for p in beats.pieces(shot)]


def cut_up(show, ep, sid, file):
    """[(from, to)]: where the pieces of a staged shot lie in one of its takes, in seconds."""
    shot, _, plan, _, _, _, made = of_shot(show, ep, sid)
    return pieces(shot, made, file, assemble.seconds_of(Path(show) / file), beats.spare(plan, sid))


def views(show, lay, plan, shot, takes, file):
    """The part of the filmed picture that each piece of a shot shows in a take (moves.Way.part): the plan's, with the "centre" that takes.json
    may have for a closer one."""
    said = told(shot, takes, file) or [{}] * len(beats.pieces(shot))
    cut = [{**p, **({"centre": real["centre"]} if "centre" in real and beats.close(p) else {})} for p, real in zip(shot.get("cuts") or [], said)]
    way = moves.Way(lay, plan, {**shot, "cuts": cut} if cut else shot)
    return [way.part(show, n) for n in range(len(way.pieces))]


def aim(show, lay, plan, shot, file, takes, people, names, parts):
    """Is whoever a piece is closer on really in it, their head and all?"""
    out, near = [], [(n, p["on"]) for n, p in enumerate(beats.pieces(shot)) if p.get("on") in people]
    masks = {}
    for frame in beats.frames(plan, filmed=True) if near else ():
        if frame["shot"] == shot["id"]:
            for who, mask in scale.left_out(show, lay, plan, frame, people).items():
                masks[who] = masks.get(who, 0) | mask
    seen, by_id = views(show, lay, plan, shot, takes, file) if near else [], {b["id"]: b for b in plan["beats"]}
    for n, who in near:
        (since, until), part = parts[n], seen[n]
        looks = [look[who] for look in scale.measured(Path(show) / file, {who: people[who]}, masks, step=STEP, start=since, to=until) if look[who]]
        poses = [lay["people"][who]["poses"].get(by_id[b]["who"].get(who, {}).get("pose"), {}) for b in shot["beats"]]
        hangs = [pose["points"]["face"][1] > 0.5 for pose in poses if "face" in pose.get("points", {})]
        over = -1 if hangs and all(hangs) else 1  # whoever hangs upside down has their head at their bottom
        tops = [(one["x"], min(1, max(0, one["y"] - over * one["tall"] / 2))) for one in looks]
        if not part or not tops:
            continue
        left, top, share = part
        low, high = (top - EDGE, top + 0.8 * share) if over > 0 else (top + 0.2 * share, top + share + EDGE)
        out_of_it = [not (left < x < left + share and low < y < high) for x, y in tops]
        if sum(out_of_it) * 2 > len(tops):
            x, y = sorted(tops)[len(tops) // 2]
            out.append(f"{shot['id']}: {Path(file).name}: its piece {n + 1} is on {names[who]}, and cuts off their head: in this take their "
                       f"{'top' if over > 0 else 'head'} is at {y:.2f} of the picture's height and their middle at {x:.2f} of its width, "
                       f"and the piece shows {top:.2f} to "
                       f"{top + share:.2f} and {left:.2f} to {left + share:.2f}. Give it a \"centre\" (takes.json: picks, cuts)")
    return out


def settle(shot, file, moves, part, length, spare=(1, 1), last=True):
    """Does the part to be used, or one piece of it, run on up to its end? What the shot "holds", it holds at the end of its last piece."""
    out, sid = [], shot["id"]
    if last and shot.get("holds"):
        return out
    if part[1] > length - LEAD * spare[1] + 0.05:
        out.append(f"{sid}: {Path(file).name}: the part used ends at {part[1]:.2f} s of {length:.2f}, in the last second, where a "
                   "take slows down: end it earlier, or film longer")
    inner = moves[round(part[0] * FPS) + 1:round(part[1] * FPS)]
    if len(inner) >= 2 * cuts.LAST:
        slow, final, own = cuts.settles(inner)
        if slow:
            out.append(f"{sid}: {Path(file).name}: it slows to a stop before the cut, at {part[1]:.2f} s (it moves {final:.0f} there, "
                       f"{own:.0f} in the shot): end it while it moves")
    return out


def detail(path, people):
    """For each frame, {who: how fine the detail of each part of them is, None where a part isn't theirs}."""
    if not people:
        return []
    # "format" before the split: without it ffmpeg makes both copies grey, since one of them wants grey
    chain = [f"[0:v]fps={FPS},scale={WIDE}:{HIGH}:flags=area,format=gbrp,split[a][b]",
             # only what is above zero comes out, so it is doubled: as much as both halves
             f"[b]format=gray,convolution=0m=0 -2 0 -2 8 -2 0 -2 0:0rdiv=1,split={len(people)}" + "".join(f"[d{k}]" for k in range(len(people)))]
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        cube = Path(tmp) / "keys.cube"
        cube.write_text(scale.table(json.dumps(people)))
        chain.append(f"[a]lut3d=file={cube}:interp=nearest,extractplanes=r,split={len(people)}" + "".join(
            f"[c{k}]" for k in range(len(people))))
        for k in range(len(people)):
            code = (k + 1) * scale.CODE
            chain += [f"[c{k}]lut=c0='if(lt(abs(val-{code}),3),255,0)',"
                      f"dilation,dilation,erosion,erosion,split[m{k}][n{k}]",
                      f"[d{k}][n{k}]blend=all_mode=darken,scale={ACROSS}:{DOWN}:flags=area[f{k}]",
                      f"[m{k}]scale={ACROSS}:{DOWN}:flags=area[g{k}]"]
            out += [f"[g{k}]", f"[f{k}]"]
        chain.append("".join(out) + f"vstack={len(out)}")
        run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-an", "-filter_complex", ";".join(chain),
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    if run.returncode:
        raise Refused(f"can't look at {path}: {run.stderr.decode()[-300:]}")
    size, looks = ACROSS * DOWN, []
    for at in range(0, len(run.stdout) - 2 * size * len(people) + 1, 2 * size * len(people)):
        look = {}
        for k, who in enumerate(people):
            cover, fine = (summed(run.stdout[at + (2 * k + n) * size:at + (2 * k + n + 1) * size]) for n in (0, 1))
            look[who] = [255 * f / c if c > THEIRS * 9 * 255 else None for c, f in zip(cover, fine)]
        looks.append(look)
    return looks


def summed(plane):
    """Each part of a small plane added to the eight round it."""
    wide = ACROSS + 2
    rows = [bytes(wide), *(b"\0" + plane[y * ACROSS:(y + 1) * ACROSS] + b"\0" for y in range(DOWN)), bytes(wide)]
    three = [[a + b + c for a, b, c in zip(*rows[y:y + 3])] for y in range(DOWN)]
    return [row[x] + row[x + 1] + row[x + 2] for row in three for x in range(ACROSS)]


def lost(looks, t):
    """The parts of someone that have lost half their detail on one frame, against the frames before it and after it.

    What moves into a part of the picture, or out of it, is only there on one side: then that side counts."""
    out = []
    for part, now in enumerate(looks[t] if 3 <= t < len(looks) - 3 else []):
        if now is None:
            continue
        sides = [sorted(v for v in (look[part] for look in some) if v is not None) for some in (looks[max(0, t - 8):t - 1], looks[t + 2:t + 9])]
        base = min((s[(len(s) - 1) * 3 // 4] for s in sides if s), default=0)
        if base > FINE and now < LOST * base:
            out.append(part)
    return out


def melted(looks):
    """[(first frame, last frame, part of the picture)] where someone loses their detail and gets it back."""
    out, run, where = [], 0, []
    for t in range(len(looks) + 1):
        soft = lost(looks, t) if t < len(looks) else []
        if len(soft) >= PARTS:
            run, where = run + 1, where + soft
            continue
        if run >= FRAMES:
            out.append((t - run, t - 1, words_for(where)))
        run, where = 0, []
    return out


def words_for(parts):
    """Where some parts of the picture are, in words."""
    x, y = sum(p % ACROSS for p in parts) / len(parts) / ACROSS, sum(p // ACROSS for p in parts) / len(parts) / DOWN
    return ("top " if y < 0.36 else "bottom " if y > 0.64 else "middle ") + ("left" if x < 0.36 else "right" if x > 0.64 else "centre")


def smear(shot, file, looks, names, *parts):
    if shot.get("soft"):
        return []
    return [f"{shot['id']}: {Path(file).name}: {names[who]} melts from {a / FPS:.2f} to {b / FPS:.2f} s ({where}): look at those frames enlarged"
            for who in names for a, b, where in melted([look[who] for look in looks])
            if any(b >= round(part[0] * FPS) and a < round(part[1] * FPS) for part in parts)]


def marks_of(cast, who):
    """{"giant/red eyes": [colour ranges]} for the marks of some people."""
    return {f"{w}/{name}": m if isinstance(m, list) else [m] for w in who for name, m in cast.get(w, {}).get("marks", {}).items()}


def colours(source, people, marks, step=None):
    """For each look at a picture or a take: {who: {"colour": (hue, saturation, value), "marks": {name: points}} or None}.

    Someone's colour is that of the first of their key ranges: a mean of a blue skin and a yellow skirt says nothing."""
    if not people:
        return []
    people = {who: ranges[:1] for who, ranges in people.items()}
    size = scale.WIDE * scale.HIGH
    with tempfile.TemporaryDirectory() as tmp:
        cube = Path(tmp) / "keys.cube"
        cube.write_text(scale.table(json.dumps(people), json.dumps(marks)))
        run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(source), "-an", "-filter_complex",
                              "[0:v]" + (f"fps={step}," if step else "") + f"scale={scale.WIDE}:{scale.HIGH}:flags=area,format=gbrp,split[a][b];"
                              f"[a]lut3d=file={cube}:interp=nearest,extractplanes=r+g[k][m];[b]extractplanes=r+g+b[x][y][z];"
                              "[k][m][x][y][z]vstack=5", *([] if step else ["-frames:v", "1"]),
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    if run.returncode:
        raise Refused(f"can't look at {source}: {run.stderr.decode()[-300:]}")
    out = []
    for at in range(0, len(run.stdout) - 5 * size + 1, 5 * size):
        keyed, marked, *light = (run.stdout[at + n * size:at + (n + 1) * size] for n in range(5))
        masks = {who: keyed.translate(scale.coded(k)) for k, who in enumerate(people, 1)}
        look = {}
        for who, mask in masks.items():
            found, points = scale.sized(mask), mask.count(255)
            if not found:
                look[who] = None
                continue
            only = int.from_bytes(mask, "big")
            red, green, blue = (sum((int.from_bytes(p, "big") & only).to_bytes(size, "big")) / points / 255 for p in light)
            hue, sat, val = colorsys.rgb_to_hsv(red, green, blue)
            others = {k: marked.translate(scale.coded(n)) for n, k in enumerate(marks, 1) if k.split("/", 1)[0] == who}
            look[who] = {"colour": (hue * 360, sat, val), "marks": {k.split("/", 1)[1]: inside(m, found) for k, m in others.items()}}
        out.append(look)
    return out


def inside(mask, box):
    """How many points of a mask lie in someone's box, or just round it."""
    x0, x1 = ((box["x"] + s * (box["wide"] / 2 + 0.02)) * scale.WIDE for s in (-1, 1))
    y0, y1 = ((box["y"] + s * (box["tall"] / 2 + 0.03)) * scale.HIGH for s in (-1, 1))
    left, right = max(0, round(x0)), min(scale.WIDE, round(x1))
    return sum(mask.count(255, y * scale.WIDE + left, y * scale.WIDE + right) for y in range(max(0, round(y0)), min(scale.HIGH, round(y1))))


def drift(now, then, times=1):
    """What has changed between two of someone's colours, in words, or None."""
    faint = min(now[1], then[1])
    turn = abs((now[0] - then[0] + 180) % 360 - 180) * faint / max(now[1], then[1], 0.01) * min(1, faint / GREYISH)
    if turn > HUE * times:
        return f"another colour ({now[0]:.0f} degrees, not {then[0]:.0f})"
    for k, name, most in ((1, ("paler", "stronger"), SATURATION), (2, ("darker", "lighter"), VALUE)):
        if abs(now[k] - then[k]) > most * times:
            return f"{name[now[k] > then[k]]} ({now[k]:.2f}, not {then[k]:.2f})"
    return None


def gone(now, meant):
    """Is a mark lost, where so many points of it are meant to be seen? A speck that is left of it doesn't count."""
    return meant >= MARK and now < max(MARK / 2, meant / 5)


def colour(shot, file, looks, stills, names, *parts):
    """Do they keep the colours and the marks of their stills all the way through?"""
    out = []
    if shot.get("lit"):
        return out
    shown = [(a, b) for a, b in ((round(a * STEP), round(b * STEP)) for a, b in parts)]
    first, last = shown[0][0], shown[-1][1]
    for who, name in names.items():
        known = [s[who] for s in stills if s.get(who)]
        off, lost_for = 0, {}
        for n, look in enumerate(looks[first:last + 1], first):
            if not any(a <= n <= b for a, b in shown):
                continue
            now = look.get(who)
            if not now or not known:
                continue
            said = [drift(now["colour"], k["colour"]) for k in known]
            off = off + 1 if all(said) else 0
            if off == 2:
                out.append(f"{shot['id']}: {Path(file).name}: {name} turns {said[0]} from {(n - 1) / STEP:.1f} s")
            for mark in now["marks"]:
                least = min(k["marks"].get(mark, 0) for k in known) if len(known) == len(stills) else 0
                lost_for[mark] = lost_for.get(mark, 0) + 1 if gone(now["marks"][mark], least) else 0
                if lost_for[mark] == 2:
                    out.append(f"{shot['id']}: {Path(file).name}: {name} loses the {mark} from {(n - 1) / STEP:.1f} s")
    return out


def of_shot(show, ep, sid):
    """(shot, its first and last beat, layout, cast, the people that can be measured, takes) for a staged shot."""
    lay, plan, cast = layout.opened(show, ep)
    shot = next((s for s in plan["shots"] if s["id"] == sid and s.get("beats")), None)
    if not shot:
        raise Refused(f"there is no staged shot '{sid}'")
    ends = [next(b for b in plan["beats"] if b["id"] == e) for e in beats.ends(shot)]
    return shot, ends, plan, lay, cast, scale.keys(cast, {who for b in ends for who in b["who"]}), images.load_takes(ep)


def there(show, lay, plan, frame):
    """Who is in one of the plan's pictures. Of anyone else a picture can hold no more than their colours, in the place itself."""
    return {f["who"] for f in view.figures(show, lay, plan, frame) if view.seen(show, f) > 0}


def should_show(show, lay, plan, sid, which=None):
    """{who: what has to be seen on them} in a shot, from its start to its end, or in one of its pictures: the dust, damage and tiredness that the
    beats have put on them by then. Whoever is only a dark shape there shows none."""
    frames = [f for f in beats.stills(plan, middle=True) if f["shot"] == sid and which in (None, f["which"])]
    bright = {f["who"] for frame in frames for f in view.figures(show, lay, plan, frame) if view.seen(show, f) > 0 and not f["dark"]}
    if not which:
        return beats.through(plan, beats.shot_of(plan, sid), bright)
    return {who: how for who, how in beats.on_them(plan)[frames[0]["beat"]].items() if who in bright}


def to_show(show, lay, plan, sid, which=None):
    """The same, as lines of text."""
    return [f"{sid}{f' {which}' if which else ''}: should show on {lay['people'][who]['name']}: {how}"
            for who, how in should_show(show, lay, plan, sid, which).items()]


def eyes(show, ep):
    """What the checks of the picked takes can't measure, as lines of text."""
    lay, plan, cast = layout.opened(show, ep)
    return [line for shot in plan["shots"] if shot.get("beats") for line in (
        *scale.nobody(plan, cast, shot["id"]), *scale.untold(lay, plan, cast, shot["id"]), *unmeasured(lay, plan, cast, shot))]


def checked(show, ep, sid, file):
    """{check: [what is wrong]} for one take of a staged shot."""
    show = Path(show)
    shot, _, plan, lay, cast, people, takes = of_shot(show, ep, sid)
    path = show / file
    if not path.is_file():
        raise Refused(f"{sid}: there is no take {file}")
    length = assemble.seconds_of(path)
    spare = beats.spare(plan, sid)
    parts = pieces(shot, takes, file, length, spare)
    names = {who: lay["people"][who]["name"] for who in people}
    frames = [f for f in beats.frames(plan, filmed=True) if f["shot"] == sid]
    known = {who: name for who, name in names.items() if not any(who in scale.doubtful(show, lay, plan, f) for f in frames)}
    marks, stills = marks_of(cast, people), []
    for frame in frames:
        still = images.keyframe(takes, frame)
        still = show / still if still and (show / still).is_file() else layout.picture(ep, frame)
        here, looks = there(show, lay, plan, frame), colours(still, people, marks) if still.is_file() else []
        stills += [{who: now if who in here else None for who, now in look.items()} for look in looks]
    moves = cuts.movement(path)
    return {"settle": [line for n, part in enumerate(parts, 1) for line in settle(shot, file, moves, part, length, spare, n == len(parts))],
            "scale": [f"{sid}: {Path(file).name}:{line.partition(':')[2]}" for line in scale.take(show, ep, sid, file, parts)],
            "colour": colour(shot, file, colours(path, people, marks, STEP), stills, known, *parts),
            "smear": smear(shot, file, detail(path, people), names, *parts),
            **({"aim": aim(show, lay, plan, shot, file, takes, people, names, parts)} if shot.get("cuts") else {})}


def side_by_side(show, ep, jobs):
    """checked() for several takes, [(shot, file)], a few at a time."""
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        return list(pool.map(checked, *zip(*((show, ep, sid, file) for sid, file in jobs)))) if jobs else []


def picked(show, ep):
    """What is wrong with the picked takes, and which shots have none: the checks of the motion stage."""
    _, plan, _ = layout.opened(show, ep)
    chosen, jobs = images.load_takes(ep).get("picks", {}).get("shots", {}), []
    out = {"picked": [], "settle": [], "scale": [], "colour": [], "smear": []}
    for shot in plan["shots"]:
        if not shot.get("beats"):
            continue
        if not chosen.get(shot["id"]) or not (Path(show) / chosen[shot["id"]]).is_file():
            out["picked"].append(f"{shot['id']}: no picked take yet")
        else:
            jobs.append((shot["id"], chosen[shot["id"]]))
    for found in side_by_side(show, ep, jobs):
        for name, lines in found.items():
            out.setdefault(name, []).extend(lines)
    return out


def in_still(show, ep, frame, file):
    """What is wrong with the colours in one keyframe: they are held against the sheets, the marks against the layout, since
    only the layout knows how much of an eye can be seen from that far away."""
    out, (lay, plan, cast) = [], layout.opened(show, ep)
    who_is = next(b for b in plan["beats"] if b["id"] == frame["beat"])["who"]
    people = scale.keys(cast, set(who_is))
    marks, doubt = marks_of(cast, people), scale.doubtful(show, lay, plan, frame)
    place = lay["places"][next(b for b in plan["beats"] if b["id"] == frame["beat"])["place"]]
    if view.camera(place, frame["camera"]).get("against"):
        now, meant = view.inky(show / file), view.inky(layout.picture(ep, frame))
        if now < view.ENOUGH * meant:
            out.append(f"{frame['shot']} {frame['which']}: the place and everyone in it should be dark shapes against the sun, but {now:.0%} of it "
                       f"is dark, and {meant:.0%} of the layout")
    here, looks = there(show, lay, plan, frame), colours(show / file, people, marks)
    for who, now in (looks[0] if looks else {}).items():
        if not now or who not in here or who in doubt:
            continue
        called = f"{frame['shot']} {frame['which']}: {lay['people'][who]['name']}"
        sheet = colours(show / cast[who]["sheet"], {who: people[who]}, {})[0][who]
        said = drift(now["colour"], sheet["colour"], LIGHT) if sheet else None
        out += [f"{called} is {said} on the sheet"] if said else []
        if now["marks"]:
            with tempfile.TemporaryDirectory() as tmp:
                view.alone(show, lay, plan, frame, who, Path(tmp) / "alone.jpg")
                meant = colours(Path(tmp) / "alone.jpg", {who: people[who]}, marks_of(cast, [who]))[0][who]
            out += [f"{called} has lost the {mark} that the layout shows there" for mark, points in (meant or {"marks": {}})["marks"].items()
                    if gone(now["marks"].get(mark, 0), points)]
    return out


def colours_of_stills(show, ep):
    """What is wrong with the colours in the picked keyframes, as lines of text."""
    show, ep = Path(show), Path(ep)
    _, plan, _ = layout.opened(show, ep)
    takes, lit = images.load_takes(ep), {s["id"] for s in plan["shots"] if s.get("lit")}
    files = [(f, images.keyframe(takes, f)) for f in beats.stills(plan, filmed=True) if not f["same"] and f["shot"] not in lit]
    jobs = [(show, ep, frame, file) for frame, file in files if file and (show / file).is_file()]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        return [line for lines in pool.map(in_still, *zip(*jobs)) for line in lines] if jobs else []


def unmeasured(lay, plan, cast, shot):
    """The closer pieces that `aim` can't look at, as lines of text."""
    known = scale.keys(cast, set(shot.get("cast", [])))
    return [f"{shot['id']}: its piece {n} is on {lay['people'][p['on']]['name']}, who has no colour of their own to be measured by: is their head in it?"
            for n, p in enumerate(beats.pieces(shot), 1) if "on" in p and p["on"] not in known]


def compared(show, ep, sid, files=None):
    """[(file, lines)] for the takes of a shot, the one with the fewest faults first. The faults go into the log."""
    made = [c["file"] for c in images.load_takes(ep)["calls"] if c["step"] == "shots" and c["id"] == sid and c.get("file")]
    files = list(files or [f for f in made if (Path(show) / f).is_file()])
    if not files:
        raise Refused(f"there is no take of {sid} yet")
    found = [[f"{name}: {line}" for name, lines in fingerprints.logged(ep, "motion", one).items() for line in lines]
             for one in side_by_side(show, ep, [(sid, f) for f in files])]
    return sorted(zip(files, found), key=lambda one: len(one[1]))


def main(argv):
    try:
        if len(argv) >= 5 and argv[1] == "check":
            found = compared(argv[2], argv[3], argv[4], argv[5:])
            for file, lines in found:
                print(f"{file}: " + ("ok" if not lines else f"{len(lines)} to look at"))
                print("".join(f"  {line}\n" for line in lines), end="")
            lay, plan, cast = layout.opened(argv[2], argv[3])
            unsure = scale.by_eye(argv[2], argv[3], argv[4]) + unmeasured(lay, plan, cast, beats.shot_of(plan, argv[4]))
            unsure += to_show(argv[2], lay, plan, argv[4])
            print("".join(f"by eye: {line}\n" for line in unsure), end="")
            return 1 if found[0][1] else 0
        if len(argv) == 4 and argv[1] == "picked":
            found = fingerprints.logged(argv[3], "motion", picked(argv[2], argv[3]))
            lines = [f"{name}: {line}" for name, some in found.items() for line in some]
            lay, plan, _ = layout.opened(argv[2], argv[3])
            unsure = eyes(argv[2], argv[3]) + [line for s in plan["shots"] if s.get("beats") for line in to_show(argv[2], lay, plan, s["id"])]
            print("".join(f"by eye: {line}\n" for line in unsure), end="")
        elif len(argv) == 4 and argv[1] == "stills":
            lines = fingerprints.logged(argv[3], "keyframes", {"colour": colours_of_stills(argv[2], argv[3])})["colour"]
            lay, plan, _ = layout.opened(argv[2], argv[3])
            print("".join(f"by eye: {line}\n" for f in beats.stills(plan) if not f["same"] for line in
                          to_show(argv[2], lay, plan, f["shot"], f["which"])), end="")
        else:
            print("usage: takes.py check SHOW_DIR EPISODE_DIR SHOT_ID [FILE ...]\n       takes.py picked|stills SHOW_DIR EPISODE_DIR")
            return 2
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    print("\n".join(lines) or "ok")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
