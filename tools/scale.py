"""Measure how big everyone is in a picture or a take, by their key colour, and compare it with the layout.

    python3 tools/scale.py stills SHOW_DIR EPISODE_DIR                 # the picked keyframes
    python3 tools/scale.py take SHOW_DIR EPISODE_DIR SHOT_ID [FILE]    # a take, piece by piece: the picked one, or FILE
    python3 tools/scale.py takes SHOW_DIR EPISODE_DIR                  # every picked take, small or sharp
    python3 tools/scale.py measure SHOW_DIR PICTURE [EPISODE_DIR]      # what it finds, to set a colour by

A cast member's key colour, in cast.json, is one nobody and nothing else around them has: a skin, a coat, a hat.

    {"id": "hero", "sheet": "...", "key": {"hue": [208, 226], "saturation": [0.35, 1], "value": [0.3, 1]}}

It may be a list of such ranges. Hue is in degrees (above 360 to pass through red), the others from 0 to 1.
Someone without a key can't be measured, and the check says so, unless "unkeyed" says why: they are checked by eye.
Whoever shares their colour with something around them, like a dark coat among dark trunks, may have both: the key is good
enough beside someone they touch, where two measures have to agree, and "unkeyed" says why nothing else goes by it.
A shot where nobody has one isn't measured at all: the checks of its takes say so, and pass it on to the eye.

A still is measured against the layout (tools/layout.py): everyone's pose, at the size the lineup gives them for that
camera, with whoever stands in front of them left out. A take is measured against its own start and end stills, in every piece
that the edit makes of it (tools/takes.py): what lies between two pieces nobody sees. Both are measured the same way, and whatever
has the colour in the empty place is left out of both, so a blue door doesn't count as a blue boy. A camera without a picture of
the empty place can't tell a green skirt from a green tree, so there only those who should be in the picture are looked for. Flagged:

- someone more than 15% bigger or smaller than they should be, or than a moment before;
- someone gone who should be there, or there while the beats say they are hidden. A colour that somebody else in the picture has on
  their own sheet proves nothing there: their other colours still do, and without those it is listed, to be judged by eye;
- someone in another part of the picture than the layout puts them;
- whoever a picture is about, outside the upright cut from its middle, or on the way out of it for more than a blink of a take, if the
  layout says that such a cut will be made ("upright");
- two who touch in a take, and whose sizes beside each other are more than 20% away from those of the stills.

The last is the one to trust in a moving picture. A model evens sizes out as it goes, until a small child's head is as big as that of
the ox it rides, and a camera that moves in makes everybody bigger. But two who touch are as far away as each other, so whatever the
camera does, one of them stays so many times as big as the other. They are looked at every half second of a piece, and at the cuts into
it and out of it, and held against the start still. Someone may lie down in that and stand up later, so the end still counts too:
whoever fits neither is flagged. The layout takes out how far away each of them stood there. Two touch where the beats say so (a
contact, "held", "with"), and wherever two whom the map puts side by side meet in the picture. If one of the two has no colour of
their own, that pair is listed, to be judged by eye.

In a still, whoever's outline runs exactly where the layout has it is as big as they should be and stands where they should, whatever
light or magic does to their colours: only the others are measured by colour. A painter who was asked to finish the rough frame
keeps nearly every outline to the point, and in a picture framed another way none of them fits.

A size is a height, and the square root of an area: a crouch changes the one and a turn the other, so only
someone who is wrong in both is flagged. A beat's effects are left out too: a blue beam isn't a part of the blue boy, nor
are the feathers the giant left behind the giant. Whoever stands in a dome or a shadow takes on its colour, whoever is only a
dark shape against the light ("dark" in the shot) has none, and what is left of someone who burst (an effect "of" them,
layout.json) still has theirs: they are listed, to be judged by eye. In a take, someone who runs past in front of them may make
them look smaller for a moment, and so may the door they go behind, if the beats say that they go: that isn't flagged either.
Where a size is meant to change, the shot's "size" in the plan says why ("the light makes him grow"), and it isn't checked.
Whoever shows too little of their colour is listed, to be judged by eye.
"""

import colorsys
import functools
import itertools
import json
import math
import operator
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
import fingerprints  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import view  # noqa: E402
from images import Refused  # noqa: E402

WIDE, HIGH, CELL = 1280, 720, 8
MOST = 0.15  # how far a size may be from what it should be
ASIDE = 0.12  # how far the middle of someone may be from where they belong, in widths of the picture
LEAST = 90  # points of the colour that make a person rather than a speck
GONE = 3  # looks in a row without someone: more than a blink
STAYS = 0.7  # of the width of whoever a picture is about: as much has to stay in an upright cut from its middle
GROWN = 2  # how many times as big as a thing in their colour somebody has to be, to be there after all, where no beat shows them
SPECK = 0.4  # of someone's size: once they are out of sight, as little of their colour is something else, or the last of them behind a door
COVER = 0.1  # of someone's own colour: as much of someone else's right beside it may hide a part of them
SOLID = 0.25  # of someone's colour, in patches that it fills: what has less is a tree's leaves, or a pattern
PART = 0.02  # of the biggest patch of someone's colour: a smaller patch over it or under it is no part of them
VEIL = 0.15  # of someone, under a dome or a shadow: from there on their colour proves nothing
SIZES, SHIFTS = [math.exp(k / 20) for k in range(-10, 11)], range(-24, 25, 4)  # where else an outline is tried: how big, how many points aside
FITS, CLEARLY = 0.35, 1.1  # how much of an outline has to run along an edge of the still, and how much better there than at another size
FAINT = 40  # how strong a line has to be, of 255, to count in full: a flat drawing has few lines, and the bands in its sky are none
STEP, CODE = 12, 20  # looks at a take each second; how far apart the people's codes are
DRIFT, EVERY = 0.2, 0.5  # how far two who touch may drift from the sizes they have beside each other; seconds between two looks at them
CLOSE, LEVEL = 0.5, 0.15  # of the smaller one's height: a wider gap, and two don't touch; how much further away than another is still beside them


def keys(cast, only=None, shared=False):
    """{who: [colour ranges]} for the cast that has a key colour; whoever is "unkeyed" as well only counts if a `shared` colour will do."""
    out = {}
    for who, c in cast.items():
        if c.get("key") and (only is None or who in only) and (shared or not c.get("unkeyed")):
            out[who] = c["key"] if isinstance(c["key"], list) else [c["key"]]
    return out


def of(hsv, ranges):
    """Is a colour, as (hue in degrees, saturation, value), in one of some ranges?"""
    hue, sat, val = hsv
    for r in ranges:
        (h0, h1), (s0, s1), (v0, v1) = r.get("hue", (0, 360)), r.get("saturation", (0, 1)), r.get("value", (0, 1))
        if s0 <= sat <= s1 and v0 <= val <= v1 and (h0 <= hue <= h1 or h0 <= hue + 360 <= h1):
            return True
    return False


def within(rgb, ranges):
    hue, sat, val = colorsys.rgb_to_hsv(*rgb)
    return of((hue * 360, sat, val), ranges)


@functools.lru_cache(maxsize=None)
def wheel(size):
    """Every colour of a table, red changing fastest, as (hue in degrees, saturation, value)."""
    steps = [k / (size - 1) for k in range(size)]
    return [(hue * 360, sat, val) for blue in steps for green in steps for red in steps
            for hue, sat, val in [colorsys.rgb_to_hsv(red, green, blue)]]


@functools.lru_cache(maxsize=None)
def table(people, marks="{}", size=33):
    """A colour table for ffmpeg that turns every colour into the code of whoever has it as their key, or 0, in red;
    and into the code of the mark that has it (tools/takes.py) in green.

    Both are written as JSON, so that a table is only worked out once."""
    sets, lines = [json.loads(people), json.loads(marks)], [f"LUT_3D_SIZE {size}"]
    for hsv in wheel(size):
        codes = [next((k for k, ranges in enumerate(one.values(), 1) if of(hsv, ranges)), 0) for one in sets]
        lines.append("{:.6f} {:.6f} 0.000000".format(*(code * CODE / 255 for code in codes)))
    return "\n".join(lines) + "\n"


def coded(k):
    """What turns a plane of codes into a mask of one of them. ffmpeg may round a code by one."""
    return bytes(255 if abs(n - k * CODE) < 3 else 0 for n in range(256))


def planes(source, people, part=None, start=None, to=None, step=None, small=None):
    """For each look at a picture or a video: {who: bytes}, 255 where their colour is and 0 elsewhere.

    `part` (left, top, share) looks at a crop of it; `step` is how many looks a second. `small` (wide, high) first makes a
    still as small as a take, with a take's colours, so that both lose as much of a thin arm."""
    if not people:
        return
    with tempfile.TemporaryDirectory() as tmp:
        cube = Path(tmp) / "keys.cube"
        cube.write_text(table(json.dumps(people)))
        crop = "crop=iw*{2:.5f}:ih*{2:.5f}:iw*{0:.5f}:ih*{1:.5f},".format(*part) if part and part != (0, 0, 1) else ""
        cut = [*(["-ss", f"{start:.3f}"] if start else []), *(["-to", f"{to:.3f}"] if to else [])]
        run = subprocess.run(["ffmpeg", "-v", "error", *cut, "-i", str(source), "-an", "-vf",
                              (f"fps={step}," if step else "") + crop
                              + ("scale={}:{}:flags=area,format=yuv420p,".format(*small) if small else "")
                              + f"scale={WIDE}:{HIGH}:flags=area,format=gbrp,"
                              f"lut3d=file={cube}:interp=nearest,extractplanes=r", *([] if step else ["-frames:v", "1"]),
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    if run.returncode:
        raise Refused(f"can't measure {source}: {run.stderr.decode()[-300:]}")
    tables = {who: coded(k) for k, who in enumerate(people, 1)}
    for at in range(0, len(run.stdout) - WIDE * HIGH + 1, WIDE * HIGH):
        look = run.stdout[at:at + WIDE * HIGH]
        yield {who: look.translate(t) for who, t in tables.items()}


def grown(plane, by=3):
    """A plane with everything on it made a little fatter, as a number to mask others with."""
    n = int.from_bytes(plane, "big")
    for _ in range(by):
        n |= n << 8 | n >> 8 | n << 8 * WIDE | n >> 8 * WIDE
    return n & (1 << 8 * WIDE * HIGH) - 1


def thick(plane):
    """A plane without what is only a point or two across: the light on a tree trunk has streaks of many a coat's colour."""
    n = int.from_bytes(plane, "big")
    n &= n << 8 & n >> 8 & n << 8 * WIDE & n >> 8 * WIDE
    return grown((n & (1 << 8 * WIDE * HIGH) - 1).to_bytes(WIDE * HIGH, "big"), 1).to_bytes(WIDE * HIGH, "big")


def biggest(plane):
    """The biggest thing on a plane: ([its first column and row of cells, its last ones, its points], {cell: points}), or None.

    Pieces that stand over one another count as one, since a belt or a skirt may cut someone in two. A few points are no part of anyone: the light on
    the trunk behind them has some of many a coat's colour, and would make them as tall as the tree."""
    if plane.count(255) < LEAST:
        return None
    full = {}
    for row in range(HIGH):
        first = plane.find(255, row * WIDE, (row + 1) * WIDE)
        if first < 0:
            continue
        last = plane.rfind(255, row * WIDE, (row + 1) * WIDE)
        for k in range((first - row * WIDE) // CELL, (last - row * WIDE) // CELL + 1):
            n = plane.count(255, row * WIDE + k * CELL, row * WIDE + (k + 1) * CELL)
            if n:
                full[k, row // CELL] = full.get((k, row // CELL), 0) + n
    left, pieces = {c for c, n in full.items() if n >= 6}, []
    while left:
        todo, piece = [left.pop()], []
        while todo:
            x, y = todo.pop()
            piece.append((x, y))
            near = {(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)} & left
            left -= near
            todo += near
        pieces.append([min(x for x, _ in piece), min(y for _, y in piece), max(x for x, _ in piece), max(y for _, y in piece),
                       sum(full[c] for c in piece)])
    pieces.sort(key=lambda p: -p[4])
    if not pieces:
        return None
    main, rest, joined = pieces[0], [p for p in pieces[1:] if p[4] >= PART * pieces[0][4]], True
    while joined:
        joined = False
        for p in rest[:]:
            gap = max(p[1] - main[3], main[1] - p[3]) - 1
            if min(p[2], main[2]) >= max(p[0], main[0]) and gap <= 0.7 * (main[3] - main[1] + 1):
                main = [*map(min, main[:2], p[:2]), *map(max, main[2:4], p[2:4]), main[4] + p[4]]
                rest.remove(p)
                joined = True
    return None if main[4] < LEAST else (main, full)


def rows_of(plane, main):
    """(the first row, the last row) of the biggest thing on a plane, or None."""
    left, right = main[0] * CELL, (main[2] + 1) * CELL
    rows = [r for r in range(main[1] * CELL, min(HIGH, (main[3] + 1) * CELL)) if plane.count(255, r * WIDE + left, r * WIDE + right) > 1]
    return (rows[0], rows[-1]) if rows else None


def sized(plane, without=0):
    """The biggest thing on a plane: {"tall", "wide", "x", "y", "root"} in shares of the picture, and how "solid" it is, or None.

    Its height leaves out what is only a point or two across, like the streaks of their colour on the trunk behind someone, unless that is all
    there is of them. Something solid fills most of the cells it is in; the leaves of a tree are as many points, but specks."""
    if without:
        n = int.from_bytes(plane, "big")
        plane = (n & ~without).to_bytes(len(plane), "big") if n & without else plane
    found = biggest(plane)
    rows = found and rows_of(plane, found[0])
    if not rows:
        return None
    main, full = found
    body = thick(plane)
    inner = biggest(body)
    top, bottom = inner and rows_of(body, inner[0]) or rows
    x0, x1 = main[0] * CELL, (main[2] + 1) * CELL
    its = [n for (x, y), n in full.items() if main[0] <= x <= main[2] and main[1] <= y <= main[3]]
    return {"tall": (bottom - top + 1) / HIGH, "wide": (x1 - x0) / WIDE, "x": (x0 + x1) / 2 / WIDE, "y": (top + bottom) / 2 / HIGH,
            "root": math.sqrt(main[4] / WIDE / HIGH), "solid": sum(n for n in its if 2 * n >= CELL * CELL) / sum(its)}


def times(now, then):
    """How many times bigger someone is than they should be: whichever of the two measures is nearer to 1."""
    return min((now[k] / then[k] for k in ("tall", "root")), key=lambda r: abs(math.log(r)))


def off(ratio, most=MOST):
    return not 1 / (1 + most) <= ratio <= 1 + most


def says(ratio):
    return f"{ratio:.1f} times" if ratio >= 1.5 else f"{ratio - 1:+.0%}".replace("+", "") + " bigger than" if ratio > 1 \
        else f"{1 - ratio:.0%} smaller than"


def empty(show, place, camera, people):
    """{who: mask} of whatever has their colour in the place with nobody in it."""
    eye = view.camera(place, camera)
    if not eye["picture"]:
        return {}
    look = next(planes(Path(show) / eye["picture"], people, eye["part"]), {})  # nobody with a colour of their own
    return {who: grown(plane) for who, plane in look.items() if 255 in plane}


def magic(show, lay, plan, frame):
    """A mask of where the effects of one of the plan's pictures are: beams, glows, smoke and feathers, whatever their colour.
    A dome and a shadow don't count: whoever stands in them is still in sight (and `doubtful`). Nor does light that isn't in it yet."""
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    effects = [{**e, "colour": "#ffffff"} for e in view.effects(show, lay, beat, frame["bare"]) if e["shape"] not in ("dome", "shade")]
    if not effects:
        return 0
    place = lay["places"][beat["place"]]
    eye, figures = view.camera(place, frame["camera"]), view.figures(show, lay, plan, frame)
    with tempfile.TemporaryDirectory() as tmp:
        dark = view.Layer()
        dark.shape([(0, 0), (1, 0), (1, 1), (0, 1)], "#000000")
        view.compose(show, dark, [], [view.drawn_effect(e, place, eye, figures) for e in effects], Path(tmp) / "magic.jpg")
        return grown(next(planes(Path(tmp) / "magic.jpg", {"magic": [{"value": [0.2, 1]}]}))["magic"], 8)


def doubtful(show, lay, plan, frame, wide=320, high=180):
    """{who: why their colour proves nothing in one of the plan's pictures}. In a dome or a shadow everyone's colours change, a dark
    shape against the light has none, and what is left of someone who is gone, an effect "of" them, still has theirs."""
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    place, figures = lay["places"][beat["place"]], view.figures(show, lay, plan, frame)
    out = {f["who"]: "a dark shape has no colours" for f in figures if f["dark"]}
    for e in view.effects(show, lay, beat, frame["bare"]):
        if "hidden" in beat["who"].get(e.get("of"), {}):
            out[e["of"]] = f"{e['what']} may have their colours"
        if e["shape"] not in ("dome", "shade"):
            continue
        alpha = view.drawn_effect(e, place, view.camera(place, frame["camera"]), figures, (wide, high))[0].data[3::4]
        for f in figures:
            left, top, across, down = f["box"]
            x0, x1 = max(0, round(left * wide)), min(wide, round((left + across) * wide))
            rows = range(max(0, round(top * high)), min(high, round((top + down) * high)))
            whole = len(rows) * max(0, x1 - x0)
            if whole and sum(alpha.count(0, y * wide + x0, y * wide + x1) for y in rows) < (1 - VEIL) * whole:
                out.setdefault(f["who"], f"in {e['what']} colours change")
    return out


def left_out(show, lay, plan, frame, people):
    """{who: mask} of all that has, or may have, their colour in one of the plan's pictures and isn't them."""
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    place, lit = empty(show, lay["places"][beat["place"]], frame["camera"], people), magic(show, lay, plan, frame)
    return {who: place.get(who, 0) | lit for who in people}


def met(look, who, box, near=12):
    """Is someone else right at the edge of a person, or over them, and big enough to cover a real part of them?"""
    x0, x1 = ((box["x"] + s * box["wide"] / 2) * WIDE + s * near for s in (-1, 1))
    y0, y1 = ((box["y"] + s * box["tall"] / 2) * HIGH + s * near for s in (-1, 1))
    left, right, rows = max(0, round(x0)), min(WIDE, round(x1)), range(max(0, round(y0)), min(HIGH, round(y1)))
    enough = max(LEAST / 2, COVER * box["root"] ** 2 * WIDE * HIGH)
    return any(sum(plane.count(255, y * WIDE + left, y * WIDE + right) for y in rows) >= enough
               for other, plane in look.items() if other != who)


def measured(source, people, masks, **cut):
    out = []
    for look in planes(source, people, **cut):
        found = {who: sized(plane, masks.get(who, 0)) for who, plane in look.items()}
        out.append({who: now and {**now, "met": met(look, who, now)} for who, now in found.items()})
    return out


def expected(show, lay, plan, frame, people, masks, **cut):
    """{who: their size and place} as the layout has them in one of the plan's pictures, measured like a real picture."""
    beat, out = next(b for b in plan["beats"] if b["id"] == frame["beat"]), dict.fromkeys(people)
    shown = {f["who"] for f in view.figures(show, lay, plan, frame) if view.seen(show, f) > 0}
    with tempfile.TemporaryDirectory() as tmp:
        for lead in dict.fromkeys(beat["who"][who].get("with", who) for who in people if who in shown):
            drawn = Path(tmp) / f"{lead}.jpg"
            view.alone(show, lay, plan, frame, lead, drawn)
            both = [who for who in people if who in shown and beat["who"][who].get("with", who) == lead]
            out.update({who: found for who, found in measured(drawn, people, masks, **cut)[0].items() if who in both})
    return out


def drawn_lines(picture):
    """How strong a line runs through each point of a picture: bytes, 0 for none and 255 for one as strong as the strongest there."""
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(picture), "-frames:v", "1", "-filter_complex",
                          f"scale={WIDE}:{HIGH}:flags=area,format=gbrp,gblur=sigma=1,sobel=scale=0.25,extractplanes=r+g+b[r][g][b];"
                          "[r][g]blend=all_mode=lighten[rg];[rg][b]blend=all_mode=lighten", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True)
    if run.returncode or len(run.stdout) != WIDE * HIGH:
        raise Refused(f"can't look for the lines in {picture}: {run.stderr.decode()[-300:]}")
    left, strong = 0.03 * WIDE * HIGH, 255
    while strong > FAINT and left > 0:
        left -= run.stdout.count(strong)
        strong -= 1
    return run.stdout.translate(bytes(min(255, v * 255 // strong) for v in range(256)))


def outline(picture):
    """The points along the edge of someone who was drawn alone on grey (`view.alone`), but for those on the edge of the picture."""
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(picture), "-frames:v", "1", "-vf", f"scale={WIDE}:{HIGH}:flags=area,format=gbrp,"
                          "lutrgb=r='abs(val-128)':g='abs(val-128)':b='abs(val-128)',format=gray,lut='if(gt(val,9),255,0)'",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    if run.returncode or len(run.stdout) != WIDE * HIGH:
        raise Refused(f"can't find the outline in {picture}: {run.stderr.decode()[-300:]}")
    n = int.from_bytes(run.stdout, "big")
    edge = ((n ^ n >> 8) | (n ^ n >> 8 * WIDE)).to_bytes(WIDE * HIGH + 1, "big")[-WIDE * HIGH:]
    points = [(i % WIDE, i // WIDE) for found in re.finditer(rb"\xff+", edge) for i in range(*found.span())]
    points = [(x, y) for x, y in points if 3 < x < WIDE - 4 and 3 < y < HIGH - 4]
    return points[::max(1, len(points) // 900)]


def fits(lines, points):
    """Does an outline run along the lines of a picture just where it is, and nowhere else as well, at whatever size?"""
    if len(points) < LEAST:
        return False
    (left, right), (top, bottom) = ((min(v), max(v)) for v in zip(*points))
    x0, y0, room, at = (left + right) / 2, (top + bottom) / 2, WIDE * (max(SHIFTS) + 1), {}
    field = memoryview(bytes(room) + lines + bytes(room))
    for size in SIZES:
        there = [(round(x0 + (x - x0) * size), round(y0 + (y - y0) * size)) for x, y in points]
        there = [y * WIDE + x for x, y in there if 0 <= x < WIDE and 0 <= y < HIGH]
        if len(there) < 0.6 * len(points):
            continue  # most of it would be out of the picture
        pick = operator.itemgetter(*there)
        for dy in SHIFTS:
            for dx in SHIFTS:
                at[size, dx, dy] = sum(pick(field[room + dy * WIDE + dx:])) / 255 / len(there)
    size, dx, dy = best = max(at, key=at.get)
    other = max(v for (s, _, _), v in at.items() if abs(math.log(s / size)) > 0.12)
    return abs(math.log(size)) < 0.06 and max(abs(dx), abs(dy)) <= 8 and at[best] >= max(FITS, CLEARLY * other)


def in_place(show, lay, plan, frame, file):
    """Who stands in a still exactly as the layout has them, by their outlines: the same size, at the same spot, in the same pose."""
    beat, lines, out = next(b for b in plan["beats"] if b["id"] == frame["beat"]), drawn_lines(Path(show) / file), set()
    here = [f["who"] for f in view.figures(show, lay, plan, frame) if view.seen(show, f) > 0]
    with tempfile.TemporaryDirectory() as tmp:
        for lead in dict.fromkeys(beat["who"][who].get("with", who) for who in here):
            drawn = Path(tmp) / f"{lead}.png"
            view.alone(show, lay, plan, frame, lead, drawn)
            if fits(lines, outline(drawn)):
                out |= {who for who in here if beat["who"][who].get("with", who) == lead}
    return out


def stays(box):
    """How much of someone who was measured is in an upright cut from the middle of the picture. Of someone broader than it, all or nothing."""
    (first, last), left = view.MIDDLE, box["x"] - box["wide"] / 2
    if box["wide"] > view.UPRIGHT:
        return float(first < box["x"] < last)
    return max(0, min(last, left + box["wide"]) - max(first, left)) / box["wide"]


def leaves(looks, called, sid):
    """Does whoever a take is about go out of the upright cut, for longer than a blink? `looks` are [(second, look)]. One line of text, or none."""
    away = 0
    for n, (_, now) in enumerate(looks):
        away = away + 1 if now and stays(now) < STAYS else 0
        if away == GONE:
            return [f"{sid}: {called} leaves the upright cut at {looks[n - GONE + 1][0]:.1f} s"]
    return []


def is_someone(now):
    """Is as much of their colour as was found a person, or just the leaves of a tree? A person in front of the tree counts by themselves."""
    return now["root"] > 0.03 and (now["solid"] >= SOLID or now["root"] * math.sqrt(now["solid"]) > 0.03)


def theirs_too(show, cast, who, others):
    """(the ids of `others` who have one of somebody's colours on their own sheet or faces, the ranges nobody of them has).
    Yellow eyes as big as a boy are not the boy's yellow skirt: in a picture of those eyes only the blue of his skin shows that he is there."""
    ranges, by = keys(cast, {who})[who], {}
    for other in others:
        c = cast.get(other, {})
        files = [f for f in (c.get("sheet"), *c.get("expressions", {}).values()) if isinstance(f, str) and (Path(show) / f).is_file()]
        for file in dict.fromkeys(files):
            look = next(planes(Path(show) / file, {str(n): [r] for n, r in enumerate(ranges)}))
            for n, plane in look.items():
                found = sized(plane)
                if found and found["solid"] >= SOLID:  # where red eyes meet a purple face there is a thin line of pink, and that is nobody's colour
                    by.setdefault(int(n), set()).add(other)
    return sorted(set().union(*by.values())), [r for n, r in enumerate(ranges) if n not in by]


def in_one(show, lay, plan, cast, frame, file, outlines=False):
    """(what is wrong with one still against the layout it was made from, who can't be measured in it), as lines of text.
    With `outlines`, whoever's colour is wrong or proves nothing gets a second look, at where their outline runs (`in_place`)."""
    out, unsure, name, doubt = [], [], f"{frame['shot']} {frame['which']}", doubtful(show, lay, plan, frame)  # both: [(who, a line of text)]
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    people, plate = keys(cast, set(beat["who"])), bool(view.camera(lay["places"][beat["place"]], frame["camera"])["picture"])
    if not people:
        return out, unsure  # nobody with a colour of their own, and `unkeyed` says so
    masks = left_out(show, lay, plan, frame, people)
    meant, found = expected(show, lay, plan, frame, people, masks), measured(Path(show) / file, people, masks)[0]
    shown, lead = view.present(show, view.figures(show, lay, plan, frame)), beats.about(beats.shot_of(plan, frame["shot"]), frame["which"])
    for who in people:
        called, now, then = lay["people"][who]["name"], found[who], meant[who]
        if who in doubt:
            continue
        if who in shown and not then:
            unsure.append((who, f"{name}: too little of {called}'s colour shows there to measure them"))
        if then and not now:
            out.append((who, f"{name}: {called} is not in the picture, and nothing says they are hidden"))
        elif now and "hidden" in beat["who"][who] and is_someone(now) and plate:
            others, own = theirs_too(show, cast, who, [p for p in shown if p != who])
            if others:
                left = own and measured(Path(show) / file, {who: own}, masks)[0][who]
                if not left or not is_someone(left):
                    names = ", ".join(lay["people"][p]["name"] for p in others)
                    unsure.append((who, f"{name}: a colour of {called} shows, but {names} has it too, so judge by eye that they are hidden"))
                    continue
            out.append((who, f"{name}: {called} shows, but {beat['id']} says they are hidden: {beat['who'][who]['hidden']}"))
        elif now and then:
            if off(times(now, then)):
                out.append((who, f"{name}: {called} is {says(times(now, then))} the size the lineup gives them there"))
            if abs(now["x"] - then["x"]) > ASIDE + then["wide"] / 4:
                out.append((who, f"{name}: {called} stands {'right' if now['x'] > then['x'] else 'left'} of where the layout puts them"))
            if who == lead and lay.get("upright") and stays(now) < STAYS:
                out.append((who, f"{name}: {layout.cut_off(stays(now), called)}: they belong nearer the middle of the picture"))
    judge = [who for who in people if who in doubt]
    fine = in_place(show, lay, plan, frame, file) if outlines and (out or unsure or judge) else set()
    eyes = {}
    for who in judge:
        if who not in fine:
            eyes.setdefault(doubt[who], []).append(lay["people"][who]["name"])
    out, unsure = ([line for who, line in lines if who not in fine] for lines in (out, unsure))
    return out, unsure + [f"{name}: {', '.join(them)}: {why}, so judge them by eye" for why, them in eyes.items()]


def blind(lay, cast, here):
    """Who of the people `here` has no colour of their own, and why, as lines of text."""
    return [f"{lay['people'][who]['name']} " + ("is only measured beside whoever they touch" if cast[who].get("key") else "can't be measured")
            + f": {cast[who]['unkeyed']}" for who in lay["people"] if who in here and cast.get(who, {}).get("unkeyed")]


def unkeyed(lay, plan, cast):
    """Who can't be measured, as lines of text."""
    here = {who for b in plan["beats"] for who in b["who"]}
    return [f"{lay['people'][who]['name']} has no key colour in cast.json, so their size can't be checked"
            for who in lay["people"] if who in here and not cast.get(who, {}).get("key") and not cast.get(who, {}).get("unkeyed")]


def nobody(plan, cast, sid):
    """That nobody in a shot has a colour of their own to be measured by, as one line of text; or none."""
    shot, by_id = next(s for s in plan["shots"] if s["id"] == sid), {b["id"]: b for b in plan["beats"]}
    if keys(cast, {who for b in beats.ends(shot) for who in by_id[b]["who"]}):
        return []
    return [f"{sid}: nobody in it can be measured, so judge everyone's size and colours by eye"]


def by_eye(show, ep, sid):
    """Who can't be measured in a shot, and why, as lines of text: what a check of its takes says nothing about."""
    lay, plan, cast = layout.opened(show, ep)
    takes, frames, out = images.load_takes(ep), [f for f in beats.frames(plan, filmed=True) if f["shot"] == sid], []
    for frame in frames:
        still = images.keyframe(takes, frame) or layout.picture(ep, frame).resolve().relative_to(Path(show).resolve())
        out += in_one(show, lay, plan, cast, frame, still)[1]
    here = {f["who"] for frame in frames for f in view.figures(show, lay, plan, frame) if view.seen(show, f) > 0}
    return nobody(plan, cast, sid) + untold(lay, plan, cast, sid) + blind(lay, cast, here) + out


def seen(show, ep):
    """(what is wrong with the sizes in the picked keyframes, what must be judged by eye), as lines of text."""
    lay, plan, cast = layout.opened(show, ep)
    takes, out, unsure, jobs = images.load_takes(ep), unkeyed(lay, plan, cast), [], []
    unsure += blind(lay, cast, lay["people"])
    meant = {s["id"]: s["size"] for s in plan["shots"] if s.get("size")}
    unsure += [f"{sid}: the sizes aren't checked: {why}" for sid, why in meant.items()]
    for frame in beats.stills(plan, filmed=True):
        file = images.keyframe(takes, frame)
        if frame["same"]:
            continue
        if not file or not (Path(show) / file).is_file():
            out.append(f"{frame['shot']} {frame['which']}: no picked still yet")
        elif frame["shot"] not in meant:
            jobs.append((show, lay, plan, cast, frame, file))
            table(json.dumps(keys(cast, set(next(b for b in plan["beats"] if b["id"] == frame["beat"])["who"]))))  # once, for all below
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        for wrong, eye in pool.map(in_one, *zip(*jobs), [True] * len(jobs)) if jobs else []:
            out += wrong
            unsure += eye
    return out, unsure


def stills(show, ep):
    """What is wrong with the sizes in the picked keyframes, as lines of text."""
    return seen(show, ep)[0]


def whole(looks, size):
    """The looks at someone who comes into sight, from the one at which they are all there: half behind a door they look small."""
    first = next((n for n, look in enumerate(looks) if look and times(look, size) > SPECK), len(looks))
    while first + 1 < len(looks) and looks[first + 1] and times(looks[first + 1], looks[first]) > 1:
        first += 1
    return [None] * first + looks[first:]


def along(looks, start, end, hidden, called, sid, since=0, step=STEP):
    """What is wrong with one person in the looks at a piece of a take, which begins `since` so many seconds, given how they are at the start
    and the end of the shot."""
    if hidden and bool(start) != bool(end):  # on the way out of sight it is the same, the other way round
        looks = whole(looks, end) if end else whole(looks[::-1], start)[::-1]
    out, missing, wrong, last = [], 0, 0, None
    known = [m for m in (start, end) if m]
    for n, now in enumerate(looks):
        at = since + n / step
        if not now:
            missing += 1
            if missing == GONE and not hidden and known:
                out.append(f"{sid}: {called} disappears at {at - (GONE - 1) / step:.1f} s, and no keyframe says they are hidden")
            continue
        missing = 0
        if known:
            ratios = [times(now, m) for m in known]
            nearest = min(ratios, key=lambda r: abs(math.log(r)))
            # someone who passes in front of them can only make them look smaller
            bad = off(nearest) and not min(ratios) < 1 < max(ratios) and not (now["met"] and nearest < 1)
            wrong = wrong + 1 if bad else 0
            if wrong == GONE:
                out.append(f"{sid}: {called} is {says(nearest)}{' the size' if nearest >= 1.5 else ''} they should be from {at - (GONE - 1) / step:.1f} s")
        if last and last[0] == n - 1 and off(times(now, last[1])) and not (now["met"] or last[1]["met"]):
            out.append(f"{sid}: {called} jumps in size at {at:.1f} s")
        last = (n, now)
    return out


def turned_up(looks, stills, called, sid, since=0, step=STEP):
    """Is someone in a piece of a take who is out of sight in both of its stills? What the stills have in their colour, such as a door, is not
    them: only what is GROWN times as big, or is there at all where the stills have nothing. One line of text, or none."""
    here = 0
    for n, now in enumerate(looks):
        here = here + 1 if now and is_someone(now) and all(times(now, still) > GROWN for still in stills if still) else 0
        if here == GONE:
            return [f"{sid}: {called} turns up at {since + (n - GONE + 1) / step:.1f} s, and no beat shows them there"]
    return []


def around(shot, moment):
    """The beats on both sides of a moment of what happens in a shot, by their places in it; the same one twice in a shot of a single beat."""
    when = beats.times(shot)
    after = next((n for n, t in enumerate(when) if t >= moment), len(when) - 1)
    return max(0, after - 1), after


def meet(now, own, pair, tall):
    """Are two people near enough in a look to touch? No more than half the smaller one's height may lie between them, by the lineup: the colour
    that they are measured by may be only that of their skirt."""
    a, b = (now[who] for who in pair)
    across = (abs(a["x"] - b["x"]) - (a["wide"] + b["wide"]) / 2) * view.ASPECT
    down = abs(a["y"] - b["y"]) - (a["tall"] + b["tall"]) / 2
    return max(across, down) * next(iter(own[pair[0]].values()))["tall"] / a["tall"] < CLOSE * tall


def in_sight(now, who, own, far):
    """Is there more of someone in a look than the last of them behind a door? `far` is how big a metre of everybody is at each beat of the shot."""
    return bool(now) and any(times(now, {k: v * far[-n][who] for k, v in size.items()}) > SPECK for n, size in own[who].items())


def beside(now, own, pair, far):
    """How many times bigger one person is beside another in a look than in either still, where both are as far from the camera as each other or,
    if the map says otherwise at the beats around it (`far`), somewhere between those. `own` is {who: {0 or 1, the still: their size in metres}}.
    If their heights say that he is too big and their areas that he is too small, one of them has moved, and neither has grown."""
    low, high, (small, big) = min(far), max(far), pair
    stills = [(own[small][n], own[big][n]) for n in own[small] if n in own[big]] or [tuple(next(iter(own[who].values())) for who in pair)]
    ratios = [now[small][k] / now[big][k] * b[k] / a[k] for a, b in stills for k in ("tall", "root")]
    by = [r / high if r > high else r / low if r < low else 1 for r in ratios]
    return 1 if min(by) <= 1 <= max(by) else min(by, key=lambda r: abs(math.log(r)))


def pairs(shot, by_id, far, looks, own, lay, moments):
    """{n: {(the smaller, the bigger): how many times too big the smaller one is beside the other}} for those who touch at the nth look at a
    piece of a take. `moments` are when that is in what happens in the shot, `far` how big a metre of everybody is at each of its beats.
    Half a second apart, and at the cuts; what is only wrong for a blink is a blur, so the best of three looks in a row counts."""
    out, seen_at = {}, sorted({*range(0, len(looks), round(EVERY * STEP)), len(looks) - 1}) if looks else []
    order = sorted(own, key=lambda who: lay["people"][who]["tall"])
    for n in seen_at:
        both = around(shot, moments[n])
        said = [[set(pair) for pair in beats.touching(by_id[shot["beats"][k]])] for k in both]
        for pair in itertools.combinations(order, 2):
            known = [far[k][pair[0]] / far[k][pair[1]] for k in both if all(who in far[k] for who in pair)]
            told = [set(pair) in one for one in said]
            if not known or not any(told) and max(abs(math.log(r)) for r in known) > LEVEL:
                continue
            found = {k: looks[k] for k in (n - 1, n, n + 1) if 0 <= k < len(looks) and all(in_sight(looks[k][who], who, own, far) for who in pair)}
            if n in found and (all(told) or meet(looks[n], own, pair, lay["people"][pair[0]]["tall"])):
                out.setdefault(n, {})[pair] = min((beside(now, own, pair, known) for now in found.values()), key=lambda r: abs(math.log(r)))
    return out


def apart(touch, clock, names, sid):
    """Whose sizes drift apart in a piece of a take while they touch, as lines of text. `touch` is what `pairs` finds, and `clock` the second of
    the take at each look."""
    out = []
    for pair in dict.fromkeys(pair for now in touch.values() for pair in now):
        wrong = {n: now[pair] for n, now in touch.items() if off(now.get(pair, 1), DRIFT)}
        if wrong:
            out.append(f"{sid}: {names[pair[0]]} is {says(max(wrong.values(), key=lambda r: abs(math.log(r))))} the size they should be beside "
                       f"{names[pair[1]]}, and the two touch, at " + ", ".join(f"{clock[n]:.1f}" for n in wrong) + " s")
    return out


def followed(show, ep, sid, file=None, parts=None):
    """Everyone's size in a take, in each of the pieces that the film uses, [(from, to)] in seconds: (what is wrong, as lines of text; the looks
    at those who touch, as [{"piece", "at": seconds, "sizes": {who: (height, size) against the still}, "pairs": as above}])."""
    lay, plan, cast = layout.opened(show, ep)
    takes, show = images.load_takes(ep), Path(show)
    file = file or takes.get("picks", {}).get("shots", {}).get(sid)
    frames = [f for f in beats.frames(plan, middle=True, filmed=True) if f["shot"] == sid]
    if not frames or not file or not (show / file).is_file():
        raise Refused(f"{sid}: no such staged shot, or no take to measure")
    shot, by_id, ends = beats.shot_of(plan, sid), {b["id"]: b for b in plan["beats"]}, (frames[0], frames[-1])
    if shot.get("size"):
        return [], []
    first, last = (by_id[b] for b in beats.ends(shot))
    here = set(first["who"]) | set(last["who"])
    people, theirs, masks, at = keys(cast, here, shared=True), keys(cast, here), {}, []
    if not people:
        return [], []  # nothing to measure, and `nobody` says so
    for frame in ends:
        for who, mask in left_out(show, lay, plan, frame, people).items():
            masks[who] = masks.get(who, 0) | mask
    small = view.picture_size(show / file)
    for frame in ends:
        still = images.keyframe(takes, frame)
        at.append(measured(show / still, people, masks, small=small)[0] if still and (show / still).is_file()
                  else expected(show, lay, plan, frame, people, masks, small=small))
    doubt = {**doubtful(show, lay, plan, ends[0]), **doubtful(show, lay, plan, ends[-1])}
    far = [{f["who"]: f["per"] for f in view.figures(show, lay, plan, frame)} for frame in frames]
    own = {who: {n: {k: still[who][k] / per[who] for k in ("tall", "root")} for n, (still, per) in enumerate(zip(at, (far[0], far[-1])))
                 if still[who] and who in per and still[who]["solid"] >= SOLID} for who in people if who not in doubt}
    own = {who: sizes for who, sizes in own.items() if sizes}  # in metres, but for whatever part of them has no colour of its own
    names, out, rows, every = {who: lay["people"][who]["name"] for who in people}, [], [], []
    shown = {f["who"] for frame in ends for f in view.figures(show, lay, plan, frame) if view.seen(show, f) > 0}
    planned = beats.pieces(shot) if parts and len(parts) == len(beats.pieces(shot)) else [{"from": 0, "to": beats.action(shot)}] * len(parts or [0])
    for number, ((since, until), piece) in enumerate(zip(parts or [(0, None)], planned), 1):
        looks = measured(show / file, people, masks, step=STEP, start=since, to=until)
        clock = [since + n / STEP for n in range(len(looks))]
        every += zip(clock, looks)
        for who in [w for w in theirs if w not in doubt]:
            if who not in shown:
                out += turned_up([look[who] for look in looks], [still[who] for still in at], names[who], sid, since)
                continue
            away = ["hidden" in b["who"].get(who, {}) for b in (first, last)]
            sizes = [None if out_of_sight else still[who] for out_of_sight, still in zip(away, at)]
            out += along([look[who] for look in looks], *sizes, any(away), names[who], sid, since)
        fast = (piece["to"] - piece["from"]) / ((until or since + max(1, len(looks)) / STEP) - since)
        touch = pairs(shot, by_id, far, looks, own, lay, [piece["from"] + n / STEP * fast for n in range(len(looks))])
        rows += [{"piece": number, "at": clock[n], "pairs": now, "sizes": {
            who: in_sight(looks[n][who], who, own, far) and tuple(looks[n][who][k] / at[min(own[who])][who][k] for k in ("tall", "root")) for who in own}}
            for n, now in touch.items()]
        out += apart(touch, clock, names, sid)
    lead, final = (beats.about(shot, which) for which in ("start", "end"))
    for who, begins, stops in ((lead, 0, len(every)),) if lead == final else ((lead, 0, GONE), (final, len(every) - GONE, len(every))):
        if lay.get("upright") and who in theirs and who in shown and who not in doubt:
            out += leaves([(t, look[who] if begins <= n < stops else None) for n, (t, look) in enumerate(every)], names[who], sid)
    return out, rows


def take(show, ep, sid, file=None, parts=None):
    """What is wrong with the sizes in a take, in each of its pieces, between its start and end stills. `parts` is [(from, to)] in seconds."""
    return followed(show, ep, sid, file, parts)[0]


def rowed(rows, names):
    """The looks at those who touch, as lines of a table: everyone's height and size against the still, and one beside the other."""
    out = []
    for row in rows:
        sizes = "  ".join(f"{names[who]} " + (f"{one[0]:.0%} {one[1]:.0%}" if one else "out of sight") for who, one in row["sizes"].items())
        both = "  ".join(f"{names[a]} beside {names[b]} {r:.0%}" + (" <-" if off(r, DRIFT) else "") for (a, b), r in row["pairs"].items())
        out.append(f"  piece {row['piece']} {row['at']:5.1f} s  {sizes}  |  {both}")
    return out


def untold(lay, plan, cast, sid):
    """The pairs that touch in a shot, by its beats, and can't both be measured, as lines of text."""
    shot, by_id, out = beats.shot_of(plan, sid), {b["id"]: b for b in plan["beats"]}, {}
    for pair in (pair for b in dict.fromkeys(shot.get("beats", [])) for pair in beats.touching(by_id[b], drawn_as_one=False)):
        names = [lay["people"][who]["name"] for who in sorted(pair, key=lambda who: lay["people"][who]["tall"])]
        if not shot.get("size") and not all(cast.get(who, {}).get("key") for who in pair):
            out[f"{sid}: {names[0]} and {names[1]} touch, and can't both be measured, so hold them against the start still in every piece: "
                f"is {names[0]} still as big beside {names[1]}?"] = True
    return list(out)


def run_through(show, ep, sid=None, file=None):
    """Measure one take, or every picked one, and print what was measured. Returns (what is wrong, as lines of text; was there anybody to measure?)."""
    import takes as pieces_of  # which reads this file, so not at the top
    lay, plan, cast = layout.opened(show, ep)
    chosen, names = images.load_takes(ep).get("picks", {}).get("shots", {}), {who: one["name"] for who, one in lay["people"].items()}
    jobs = [(show, ep, one, file or chosen.get(one)) for one in ([sid] if sid else [s["id"] for s in plan["shots"] if chosen.get(s["id"])])]
    staged = {s["id"] for s in plan["shots"] if s.get("beats")}
    for _, _, one, made in jobs:
        if one not in staged or not made or not (Path(show) / made).is_file():
            raise Refused(f"{one}: no such staged shot, or no take to measure")
    if not jobs:
        raise Refused("no take is picked yet")
    wrong = []
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        every = pool.map(followed, *zip(*jobs), pool.map(pieces_of.cut_up, *zip(*jobs)))
        for (_, _, one, made), (found, rows) in zip(jobs, every):
            print("\n".join([f"{one}: {Path(made).name}", *rowed(rows, names),
                             *(f"  by eye: {line}" for line in nobody(plan, cast, one) + untold(lay, plan, cast, one))]))
            wrong += found
    return wrong, any(not nobody(plan, cast, one) for _, _, one, _ in jobs)


def main(argv):
    try:
        if len(argv) in (4, 5) and argv[1] == "measure":
            people = keys(images.cast_of(argv[2], *argv[4:]), shared=True)
            for who, found in measured(argv[3], people, {})[0].items():
                print(f"{who}: " + (", ".join(f"{k} {v:.3f}" for k, v in found.items()) if found else "not found"))
            return 0
        if len(argv) == 4 and argv[1] == "stills":
            found, unsure = seen(argv[2], argv[3])
            fingerprints.logged(argv[3], "keyframes", {"scale": found})
            print("".join(f"by eye: {line}\n" for line in unsure), end="")
        elif len(argv) in (5, 6) and argv[1] == "take" or len(argv) == 4 and argv[1] == "takes":
            print("height and size against the still, at each look where two touch, and the smaller one beside the bigger one")
            found, some = run_through(*argv[2:])
            if not some:
                return 0
        else:
            print("usage: scale.py stills SHOW_DIR EPISODE_DIR\n       scale.py take SHOW_DIR EPISODE_DIR SHOT_ID [FILE]\n"
                  "       scale.py takes SHOW_DIR EPISODE_DIR\n       scale.py measure SHOW_DIR PICTURE [EPISODE_DIR]")
            return 2
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    print("\n".join(found) or "ok: everyone is there, at the right size")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
