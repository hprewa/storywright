"""Draw beams, glows, flashes and impact frames over a take, in code and for free, instead of asking the video model for them.

    python3 tools/effects.py TAKE.mp4 EFFECTS.json OUT.mp4

A light that a video model draws comes when and where it likes, and is another one in every take. So the take is filmed without any, and
EFFECTS.json says what is drawn over it. An episode that is made in stages needs no such file written by hand: tools/light.py drafts one for
each take from the plan, keeps it, and has it drawn here.

    {"dim": 0.3,
     "points": {"mouth": [[0.5, 0.60, 0.20], [1.1, 0.65, 0.31]], "where they meet": [[1, 0.5, 0.5], [3, 0.47, 0.6]]},
     "effects": [
      {"kind": "glow", "what": "the light in its mouth", "from": 0.5, "to": 3, "at": "mouth", "size": 0.05, "colour": "#2bff4e"},
      {"kind": "beam", "from": 1, "to": 3, "start": "mouth", "end": "where they meet", "colour": "#2bff4e", "wide": 0.05},
      {"kind": "glow", "from": 1.1, "to": 3, "at": "where they meet", "size": 0.04, "colour": "#d9fff0", "rays": 12, "sparks": 40},
      {"kind": "impact", "at": 1.1, "centre": "where they meet"},
      {"kind": "flash", "at": 1.2, "centre": [0.5, 0.5]}]}

Times are seconds of the take. Places are shares of its picture: [0.5, 0.2] is in the middle, a fifth of the way down. Whatever moves has a way:
a list of [seconds, across, down]. A place or a way that several lights share has a name, and stands under "points". Read them off the take, every
quarter of a second, with a grid laid over it (tools/light.py --look makes such a sheet):

    ffmpeg -ss 1 -i TAKE.mp4 -vf "drawgrid=w=iw/10:h=ih/10:c=white@0.4" -frames:v 1 OUT.png

- "beam": goes from its "start" to its "end" in "grow" seconds (0.12), as "wide" as this share of the picture's height (0.04), and at its end as
  "end_wide", if that is nearer to the camera or further off. "twist" (0 to 1) winds two threads of light round it, for something that coils;
  without it the beam is straight. It goes out in its last "fade" seconds (0.15);
- "glow": a ball of light of this "size", a share of the picture's height, that swells up in "grow" seconds (0.3). "rays" is how many spikes
  stand out from it, and "sparks" how many fly off it in a second. What grows, or comes nearer, has a list of [seconds, size] here, and so may a
  beam in "wide" and "end_wide";
- "flash": light fills the picture from its "centre" and is gone after "seconds" (0.4). "sparks" is how many it throws out at once;
- "impact": the blow itself. For two frames ("frames") the picture is only ink and paper, with lines that rush at the "centre", and then the
  camera jolts by this share of the picture ("jolt": 0.02). "colours" are the ink, and a paper for each frame;
- each of them shines on whatever is near it, and "cast" says how strongly (1). "dim" is how much darker the rest of the picture gets while
  a beam burns: a camera would close its lens a little, and against a bright sky no light looks bright without it.

The same file makes the same film every time, as large as the finished one or as the take, if that is larger, with the sound of the take. The light
lies on top of everything in the picture, so nobody can walk in front of it. More than three flashes in a second are refused: they can bring on a
fit in people who are sensitive to them, and children watch this.
"""

import array
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade  # noqa: E402
import view  # noqa: E402
from assemble import FPS, about, marks_of, seconds_of  # noqa: E402
from images import Refused  # noqa: E402

WIDE, HIGH = view.SHAPES["16:9"]
CELLS = 80, 45  # the light that falls on the picture is worked out for so many parts of it, across and down
ONE = 16384  # what stands for "as bright as it was" in the map of that light: it can make a place up to four times as bright
WHITE = (255, 255, 255)
ROUND = (0, 1), (0.12, 0.88), (0.25, 0.76), (0.4, 0.62), (0.6, 0.46), (0.8, 0.31), (1, 0.17)  # a light from its edge in: how bright, how wide
NEEDS = {"beam": ("from", "to", "start", "end", "colour"), "glow": ("from", "to", "at", "size", "colour"), "flash": ("at", "centre"),
         "impact": ("at", "centre")}
TAKES = {"beam": ("wide", "end_wide", "twist", "grow", "fade", "cast"), "glow": ("rays", "sparks", "grow", "fade", "cast"),
         "flash": ("seconds", "colour", "sparks"), "impact": ("frames", "colours", "jolt")}
INKS = "#141a3c", "#f4fff6", "#8fe6ff"  # an impact's ink, and the paper of its first frame and its second
FLASHES, LONGEST = 3, 3  # in any one second; and frames that an impact lasts at the most
MOST = {"size": 1, "wide": 0.5, "end_wide": 0.5, "twist": 1, "grow": 5, "fade": 5, "cast": 3, "seconds": 2, "jolt": 0.1, "rays": 60,
        "sparks": 400}  # and 0 at least
WHOLE = "rays", "sparks", "frames"  # these are counted, not measured
GROWS = "size", "wide", "end_wide"  # these may change while a light burns
FAR = 3  # how far outside the picture a light may begin or end, in pictures: any further, and somebody wrote points instead of shares


def way(points, t):
    """Where something is at a moment: [across, down]. Its points are a place, or a list of [seconds, across, down] that it goes through."""
    if isinstance(points[0], (int, float)):
        return list(points)
    if t <= points[0][0] or len(points) == 1:
        return points[0][1:]
    if t >= points[-1][0]:
        return points[-1][1:]
    n = next(n for n in range(len(points) - 1) if t <= points[n + 1][0])
    before, a, b, after = points[max(0, n - 1)], points[n], points[n + 1], points[min(len(points) - 1, n + 2)]
    k, long = (t - a[0]) / (b[0] - a[0]), b[0] - a[0]

    def through(i):  # a curve through all of the points, so that it never turns a corner at one of them
        out, into = ((q[i] - p[i]) / (q[0] - p[0]) * long if q[0] > p[0] else 0 for p, q in ((before, b), (a, after)))
        return (2 * k ** 3 - 3 * k * k + 1) * a[i] + (k ** 3 - 2 * k * k + k) * out + (3 * k * k - 2 * k ** 3) * b[i] + (k ** 3 - k * k) * into
    return [through(1), through(2)]


def much(size, t):
    """How large something is at a moment: a number, or a list of [seconds, number] that it goes through."""
    if isinstance(size, (int, float)):
        return size
    a, b = next(((a, b) for a, b in zip(size, size[1:]) if t <= b[0]), (size[-1], size[-1]))
    return a[1] + (b[1] - a[1]) * min(1, max(0, (t - a[0]) / (b[0] - a[0]))) if b[0] > a[0] else b[1]


def named(plan):
    """The same list of effects with every point that goes by a name where it is. A blow has only one place: where the point is at that moment."""
    points, out = plan.get("points", {}), []
    for one in plan["effects"]:
        for key in ("start", "end", "at", "centre"):
            if isinstance(one.get(key), str) and one[key] in points:
                there = points[one[key]]
                one = {**one, key: way(there, one["at"]) if key == "centre" and isinstance(one.get("at"), (int, float)) else there}
        out.append(one)
    return {**{k: v for k, v in plan.items() if k != "points"}, "effects": out}


def ease(k):
    k = min(1, max(0, k))
    return k * k * (3 - 2 * k)


def tremble(seed, x):
    """A number from -1 to 1 that wanders about, always the same way for the same seed."""
    dice = random.Random(seed)
    return sum(math.sin(x * f + dice.uniform(0, 6.3)) for f in (1, 2.3, 4.1)) / 3


def mixed(a, b, k):
    return tuple(round(p + (q - p) * k) for p, q in zip(a, b))


class Frame:
    """What is drawn over one frame: flat shapes of light, the lamps that shine on what is near them, and how dark the rest gets. Lengths
    are shares of the picture's height here, across as well. How bright a shape is goes from 0, the thin edge of a light, to 1, its white
    middle (a little below 0 there is nothing left of it), and the brighter one always lies on top."""

    def __init__(self):
        self.shapes, self.lamps, self.dark, self.flood = [], [], 0, []

    def ribbon(self, points, widths, colour, bright):
        """A band of light along a line."""
        sides = []
        for n, ((x, y), wide) in enumerate(zip(points, widths)):
            (ax, ay), (bx, by) = points[max(0, n - 1)], points[min(len(points) - 1, n + 1)]
            long = math.hypot(bx - ax, by - ay) or 1
            dx, dy = -(by - ay) / long * wide / 2, (bx - ax) / long * wide / 2
            sides.append(((x + dx, y + dy), (x - dx, y - dy)))
        for (a, b), (c, d) in zip(sides, sides[1:]):
            self.shapes.append((bright, [a, b, d, c], colour))

    def ball(self, at, size, colour, bright):
        self.shapes.append((bright, [(at[0] + size / 2 * math.cos(k * math.pi / 14), at[1] + size / 2 * math.sin(k * math.pi / 14))
                                     for k in range(28)], colour))

    def drawn(self):
        """The shapes as they are, and below them, half as large, the same without any white: what they glow with. In raw points."""
        layer, glow = view.Layer((WIDE, HIGH)), view.Layer((WIDE, HIGH // 2))
        for bright, points, colour in sorted(self.shapes, key=lambda one: one[0]):
            there = min(1, max(0, 0.25 + bright * 1.9))  # the edge of a light is thin: the place behind it shows through
            tint = mixed(colour, WHITE, max(0, bright - 0.4) / 0.6)
            layer.shape([(x / view.ASPECT, y) for x, y in points], mixed((0, 0, 0), tint, there), round(255 * there))
            glow.shape([(x / view.ASPECT / 2, y) for x, y in points], mixed((0, 0, 0), colour, there), round(255 * there))
        return bytes(layer.data) + bytes(glow.data)

    def shone(self):
        """(the light that falls on every part of the picture, the glow that hangs in the air there), both in raw points."""
        across, down = CELLS
        light, air = array.array("H"), array.array("H")
        lamps = [(at, reach, [c / max(1, *colour) for c in colour], power, haze) for at, reach, colour, power, haze in self.lamps]
        for row in range(down):
            y = (row + 0.5) / down
            for column in range(across):
                x, lit, hangs = (column + 0.5) / across * view.ASPECT, [1 - self.dark] * 3, [0, 0, 0]
                for (u, v), reach, colour, power, haze in lamps:
                    near = power / (1 + ((x - u) ** 2 + (y - v) ** 2) / reach ** 2) ** 1.5
                    for i in range(3):
                        lit[i] += near * colour[i]
                        hangs[i] += haze * near * near * colour[i]
                for (u, v), colour, power in self.flood:  # the place is lit up everywhere, and the air only shines near by
                    near = 1 / (1 + ((x - u) ** 2 + (y - v) ** 2) / 0.1)
                    lit = [one + power * (0.6 + 1.6 * near) * c / 255 for one, c in zip(lit, colour)]
                    hangs = [one + power * (0.12 + 0.88 * near * near) * c / 255 for one, c in zip(hangs, colour)]
                light.extend(min(65535, round(one * ONE)) for one in lit)
                air.extend(min(65535, round(one * 65535)) for one in (*hangs, max(hangs)))
        return light.tobytes(), air.tobytes()


def tall(point):
    """A place in shares of the picture, as shares of its height."""
    return point[0] * view.ASPECT, point[1]


def come_and_gone(one, t, grow):
    """(how far a beam or a glow has come up, how much of it is still there at its end), both from 0 to 1."""
    return ease((t - one["from"]) / max(0.01, one.get("grow", grow))), ease((one["to"] - t) / max(0.01, one.get("fade", 0.15)))


def draw_beam(frame, one, t, seed):
    """A beam: a bright body that trembles, a white core, and, if it is twisted, two threads that wind round it and run along it."""
    colour, twist, cast = view.rgb(one["colour"]), one.get("twist", 0), one.get("cast", 1)
    first = much(one.get("wide", 0.04), t)
    last = much(one.get("end_wide", first), t)
    wide = (first + last) / 2
    out, there = come_and_gone(one, t, 0.12)
    if not out or not there:
        return 0
    (ax, ay), (bx, by) = tall(way(one["start"], t)), tall(way(one["end"], t))
    long = math.hypot(bx - ax, by - ay) or 0.001
    nx, ny, steps = -(by - ay) / long, (bx - ax) / long, max(16, round(long * 110))

    def broad(along):
        return first + (last - first) * along

    def line(sway, turn, waves=19):
        """The points of a thread that swings `sway` to both sides, the wave running from its start to its end."""
        spots = []
        for n in range(steps + 1):
            along = out * n / steps
            still = ease(along / 0.35) * ease((1 - along) / 0.2)  # it holds on to both ends
            swing = sway * (1 + 0.5 * tremble(seed + turn, along * long * 6 - t * 9))
            side = still * (swing * math.sin(along * long * waves - t * 26 + turn) + wide * 0.1 * tremble(seed, along * long * 14 - t * 40))
            spots.append((ax + (bx - ax) * along + nx * side, ay + (by - ay) * along + ny * side))
        return spots

    def widths(share):
        beat = [1 + 0.14 * math.sin(out * n / steps * long * 30 - t * 60) + 0.12 * tremble(seed + 1, out * n / steps * long * 40 - t * 70)
                for n in range(steps + 1)]
        return [there * broad(out * n / steps) * share * b * min(1, 0.4 + 4 * n / steps) for n, b in enumerate(beat)]

    body = line(twist * wide * 0.35, 0)
    for bright, share in ROUND:
        frame.ribbon(body, widths(share), colour, bright)
        frame.ball(body[0], widths(share)[0], colour, bright)  # its round end, where it comes from
    for turn, waves in ((1.6, 17), (4.4, 23)) if twist else ():
        spots = line(twist * wide * 0.7, turn, waves)
        for bright, share in ((0.2, 0.3), (0.5, 0.2), (0.75, 0.1)):
            frame.ribbon(spots, widths(share), colour, bright)
    for n in range(round(long * 14)):  # streaks that race along it say which way it goes
        along = (n / round(long * 14) + t * 3.1 + 0.05 * tremble(seed, n * 9)) % 1 * steps
        part = body[int(along):int(along) + max(3, steps // 9)]
        thin = broad(out * along / steps) * 0.12 * there
        frame.ribbon(part, [thin * math.sin(math.pi * k / max(1, len(part) - 1)) for k in range(len(part))], colour, 1)
    if out < 1:
        for bright, share in ROUND:
            frame.ball(body[-1], broad(out) * 1.3 * share, colour, bright)
    flicker = 1 + 0.12 * tremble(seed + 2, t * 45)
    for n in range(6):
        along = out * (n + 0.5) / 6
        frame.lamps.append(((ax + (bx - ax) * along, ay + (by - ay) * along), broad(along) * 3 + 0.04, colour, 0.15 * cast * there * flicker, 0.3))
    return there * out


def draw_glow(frame, one, t, seed):
    """A ball of light, with spikes that flare up and die down."""
    there = min(come_and_gone(one, t, 0.3))
    if not there:
        return
    colour, at = view.rgb(one["colour"]), tall(way(one["at"], t))
    size = much(one["size"], t) * there * (1 + 0.14 * tremble(seed, t * 40))
    for bright, share in ROUND:
        frame.ball(at, size * share, colour, bright)
    dice = random.Random(f"{seed} {round(t * FPS) // 2}")  # the spikes jump on every second frame, as if they were drawn by hand
    for n in range(one.get("rays", 0)):
        turn, reach = (n + dice.uniform(-0.35, 0.35)) / one["rays"] * 2 * math.pi, size * dice.uniform(0.7, 2.6)
        tip = at[0] + math.cos(turn) * reach, at[1] + math.sin(turn) * reach
        for bright, share, far in ((0.15, 0.26, 1), (0.5, 0.16, 0.75), (0.9, 0.08, 0.5)):
            frame.ribbon([at, (at[0] + (tip[0] - at[0]) * far, at[1] + (tip[1] - at[1]) * far)], [size * share, 0], colour, bright)
    frame.lamps.append((at, size * 2 + 0.05, colour, 0.5 * one.get("cast", 1) * there * (1 + 0.15 * tremble(seed + 2, t * 45)), 1.2))


def draw_spark(frame, at, age, dice, colour, fast):
    """One spark, so many seconds after it flew off: a short streak that slows down, falls and burns out."""
    turn, speed, life = dice.uniform(0, 2 * math.pi), fast * dice.uniform(0.3, 1) ** 1.5, dice.uniform(0.25, 0.7)
    thick = dice.uniform(0.003, 0.007)  # never thinner than two points of the picture, or it is a row of dots
    if not 0 <= age < life:
        return

    def spot(age):
        far = speed * (1 - math.exp(-4 * age)) / 4
        return at[0] + math.cos(turn) * far, at[1] + math.sin(turn) * far + 0.5 * age * age
    left, line = 1 - age / life, [spot(max(0, age - 0.05)), spot(age)]
    frame.ribbon(line, [0.003, thick], colour, 0.5 * left - 0.12)
    frame.ribbon(line, [0.002, thick * 0.6], colour, 0.9 * left - 0.12)


def drawn(plan, n):
    """Everything that is drawn over the n-th frame of the take."""
    frame, t, burns = Frame(), n / FPS, 0
    for number, one in enumerate(plan["effects"]):
        seed = number * 10 + 7
        if one["kind"] == "beam":
            burns = max(burns, draw_beam(frame, one, t, seed))
        elif one["kind"] == "glow":
            draw_glow(frame, one, t, seed)
            for k in range(math.ceil((one["to"] - one["from"]) * one.get("sparks", 0))):
                born, dice = one["from"] + k / one["sparks"], random.Random(f"{seed} spark {k}")
                if 0 <= t - born < 0.7:
                    draw_spark(frame, tall(way(one["at"], born)), t - born, dice, view.rgb(one["colour"]), 1.1)
        elif one["kind"] == "flash":
            age, colour, at = (n - round(one["at"] * FPS)) / FPS, view.rgb(one.get("colour", "#ffffff")), tall(one["centre"])
            if age >= 0:
                left = max(0, 1 - age / max(0.01, one.get("seconds", 0.4)))
                if left:
                    frame.flood.append((at, colour, left ** 2.2))
                for k in range(one.get("sparks", 0)):
                    draw_spark(frame, at, age, random.Random(f"{seed} spark {k}"), colour, 2.6)
    frame.dark = plan.get("dim", 0.25) * burns
    return frame


def rushing(one, k, size=(WIDE, HIGH)):
    """The lines that rush at the centre of an impact in its k-th frame, as a picture: wedges from beyond the edge, no two alike."""
    layer, dice, (x, y) = view.Layer(size), random.Random(f"lines {k}"), tall(one["centre"])
    colour, turn = view.rgb(one.get("colours", INKS)[0]), 0.0
    while turn < 2 * math.pi:
        half, near = dice.uniform(0.004, 0.022), dice.uniform(0.22, 0.5)
        points = [(x + math.cos(turn + side) * far, y + math.sin(turn + side) * far) for side, far in ((0, near), (half, 2.2), (-half, 2.2))]
        layer.shape([(u / view.ASPECT, v) for u, v in points], colour)
        turn += half * 2 + dice.uniform(0.02, 0.11)
    return layer


def hits(plan):
    """[(the effect, its first frame, how many)] for every impact."""
    return [(one, round(one["at"] * FPS), one.get("frames", 2)) for one in plan["effects"] if one["kind"] == "impact"]


def printed(take, n, frame):
    """How the n-th frame becomes ink and paper: (how bright the middle between them is, from 0 to 255, how steep the step from the one to the
    other). Half of the picture is paper then, by day and by night."""
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(take), "-vf", f"fps={FPS},select='eq(n,{n})',scale={CELLS[0]}:{CELLS[1]}:flags=area",
                          "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    light, air = (array.array("H", data) for data in frame.shone())
    cells = [sum(share * min(255, c * light[k * 3 + i] / ONE * (1 - air[k * 4 + 3] / 65535) + air[k * 4 + i] / 257)
                 for i, (share, c) in enumerate(zip((0.3, 0.59, 0.11), run.stdout[k * 3:k * 3 + 3]))) for k in range(CELLS[0] * CELLS[1])]
    low, middle, high = (sorted(cells)[len(cells) * k // 10] for k in (2, 5, 8))
    return round(middle), round(min(25, max(5, 630 / max(1, high - low))), 1)


def jolts(plan):
    """The filter that shakes the picture after every blow, or none: hard at first, and still again after ten frames."""
    out = []
    for one, first, _ in hits(plan):
        hard, dice = one.get("jolt", 0.02), random.Random("jolt")
        steps = [(hard * 0.7 ** n, dice.uniform(0, 6.3)) for n in range(10)] if hard else []
        if steps:
            def listed(way_of):
                return "+".join(f"eq(n-{first},{n})*{way_of(much, turn):.5f}" for n, (much, turn) in enumerate(steps)).replace("+-", "-")
            across, down, margin = (listed(f) for f in (lambda m, a: m * math.cos(a), lambda m, a: m * math.sin(a), lambda m, a: m))
            corners = [f"x{k}='W*({u}+({across})+({margin})*{1 - 2 * u})':y{k}='H*({v}+({down})+({margin})*{1 - 2 * v})'".replace("n-", "on-")
                       for k, (u, v) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1)))]
            out.append(f"perspective={':'.join(corners)}:interpolation=cubic:sense=source:eval=frame:enable='between(n,{first},{first + 9})',")
    return "".join(out)


def misplaced(where, key):
    """What is wrong with a place or a way, as one line of text; or None."""
    moves = isinstance(where, list) and where and all(isinstance(p, list) for p in where)
    spots = where if moves else [where]
    if not all(isinstance(p, list) and len(p) == (3 if moves else 2) and all(isinstance(c, (int, float)) for c in p) for p in spots):
        return f"'{key}' must be a place, [across, down], or a way, [[seconds, across, down], ...]"
    if any(not -FAR <= c <= 1 + FAR for p in spots for c in p[-2:]):
        return f"'{key}' is far outside the picture: a place is in shares of it, such as [0.5, 0.2]"
    if moves and [p[0] for p in spots] != sorted({p[0] for p in spots}):
        return f"the times of '{key}' must go up"
    return None


def grows(size):
    """Is this a size that changes: [[seconds, number], ...], with times that go up?"""
    return isinstance(size, list) and size and all(isinstance(p, list) and len(p) == 2 and all(isinstance(c, (int, float)) for c in p) for p in size) and (
        [p[0] for p in size] == sorted({p[0] for p in size}))


def problems(plan, seconds):
    """What is wrong with a list of effects, for a take of so many seconds, as lines of text."""
    out, number = [], (int, float)
    if not isinstance(plan, dict) or not isinstance(plan.get("effects"), list) or not plan["effects"]:
        return ['it must say {"effects": [...]}, with one effect or more']
    if not isinstance(plan.get("dim", 0), number) or not 0 <= plan.get("dim", 0) <= 0.8:
        out.append("'dim' must be from 0 to 0.8")
    if not isinstance(plan.get("points", {}), dict):
        return out + ["'points' must be {name: a place or a way}"]
    out += [f"the points: {wrong}" for name, where in plan.get("points", {}).items() for wrong in [misplaced(where, name)] if wrong]
    if out:
        return out
    for n, one in enumerate(plan["effects"], 1):
        if not isinstance(one, dict):
            out.append(f"effect {n}: must be {{...}}, not {json.dumps(one)}")
            continue
        kind = one.get("kind")
        if kind not in NEEDS:
            out.append(f"effect {n}: its 'kind' must be one of {', '.join(NEEDS)}, not {json.dumps(kind)}")
            continue
        name = f"effect {n}, the {kind}"
        lacks = [key for key in NEEDS[kind] if key not in one]
        out += [f"{name}: lacks '{key}'" for key in lacks]
        out += [f"{name}: has '{key}', which means nothing here" for key in one if key not in ("kind", "what", *NEEDS[kind], *TAKES[kind])]
        if lacks:
            continue
        for key in ("start", "end", "at", "centre"):
            where = one.get(key)
            if where is None or key == "at" and kind in ("flash", "impact"):
                continue
            if isinstance(where, str):
                if where not in plan.get("points", {}):
                    out.append(f"{name}: '{key}' is '{where}', and there is no such name under \"points\"")
            elif misplaced(where, key):
                out.append(f"{name}: {misplaced(where, key)}")
            elif key == "centre" and isinstance(where[0], list):
                out.append(f"{name}: 'centre' must be a place, [across, down]")
        times = [one["at"]] if kind in ("flash", "impact") else [one["from"], one["to"]]
        if not all(isinstance(t, number) and 0 <= t <= seconds + 0.05 for t in times) or times != sorted(set(times)):
            out.append(f"{name}: comes at {' to '.join(map(str, times))} s, and the take lasts {seconds:.2f}")
        for colour in ([one["colour"]] if "colour" in one else []) + (one["colours"] if isinstance(one.get("colours"), list) else []):
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(colour)):
                out.append(f"{name}: '{colour}' is no colour such as #2bff4e")
        for key in one:
            low, most = (1, LONGEST) if key == "frames" else (0, MOST.get(key))
            some = [p[1] for p in one[key]] if key in GROWS and grows(one[key]) else [one[key]]
            if most and any(type(size) not in ((int,) if key in WHOLE else number) or not low <= size <= most for size in some):
                out.append(f"{name}: '{key}' must be a {'whole ' if key in WHOLE else ''}number from {low} to {most}"
                           f"{', or a list of [seconds, number]' if key in GROWS else ''}, not {json.dumps(one[key])}")
        if not isinstance(one.get("colours", []), list) or len(one.get("colours", INKS)) < 2:
            out.append(f"{name}: 'colours' must be a list of its ink, and a paper or more")
    if not out:
        bright = sorted(one["at"] for one in plan["effects"] if one["kind"] in ("flash", "impact"))
        out += [f"{FLASHES + 1} flashes in one second, from {a:g} to {b:g} s: that can bring on a fit in somebody. {FLASHES} at the most"
                for a, b in zip(bright, bright[FLASHES:]) if b - a < 1]
    return out


def back(take):
    """The filters that write the colours down again as the take has them, and mark them so, or every one of them would come out a little off."""
    wide, space = about(take, "v", "color_range", "color_space")
    named = [f"out_color_matrix={grade.MATRICES[space]}"] if space in grade.MATRICES else []
    return f"scale={':'.join([*named, f'out_range={wide}' if wide in ('tv', 'pc') else 'out_range=tv'])},format=yuv420p,{marks_of(take)}null"


def graph(plan, prints=(), finish="format=yuv420p", size=(WIDE, HIGH)):
    """The filters that lay the shapes, the light and the impacts over the take. Inputs: the take, the shapes, the light, the air, the lines.
    `prints` says for every impact how it becomes ink and paper, `finish` is what comes last, and `size` is how large it all gets."""
    glow, whole = ((4, 2, 0.5), (6, 4, 0.5), (8, 8, 0.5)), "scale={}:{}".format(*size)  # how far it is blurred, how small it is meanwhile, how strong
    larger = "" if tuple(size) == (WIDE, HIGH) else f",{whole}:flags=bicubic"
    out = [f"[0:v]fps={FPS},{whole}:flags=lanczos,format=gbrp16le[take]", f"[2:v]{whole}:flags=bicubic,format=gbrp16le[light]",
           "[take][light]blend=all_mode=multiply,lutrgb=" + ":".join(f"{c}='min(val*4,65535)'" for c in "rgb") + "[lit]",
           f"[3:v]format=gbrap16le,{whole}:flags=bicubic[air]", "[1:v]format=gbrap16le,split[both][low]",
           f"[both]crop={WIDE}:{HIGH}:0:0,gblur=sigma=0.8{larger}[sharp]", "[air][sharp]blend=all_mode=addition[sum0]",
           f"[low]crop={WIDE // 2}:{HIGH // 2}:0:{HIGH},split={len(glow)}" + "".join(f"[s{n}]" for n in range(len(glow)))]
    for n, (soft, small, strong) in enumerate(glow):
        out += [f"[s{n}]scale={WIDE // small}:{HIGH // small}:flags=area,gblur=sigma={soft},{whole}:flags=bicubic[g{n}]",
                f"[sum{n}][g{n}]blend=all_mode=addition:all_opacity={strong}[sum{n + 1}]"]
    # whatever shines covers what is behind it, or a green light in front of an orange sky would be yellow
    out += [f"[sum{len(glow)}]split[over][as]", "[as]shuffleplanes=3:3:3:3,format=gbrp16le,negate[keep]", "[over]format=gbrp16le[shine]",
            "[lit][keep]blend=all_mode=multiply[behind]", "[behind][shine]blend=all_mode=addition,format=gbrp[v0]"]
    n = 0
    for (one, first, frames), (middle, steep) in zip(hits(plan), prints):
        ink, *papers = (view.rgb(c) for c in one.get("colours", INKS))
        for k in range(frames):
            flat = ":".join(f"{c}='{a}+({b}-{a})*clip((val-{middle})*{steep}+128,0,255)/255'"
                            for c, a, b in zip("rgb", ink, papers[k % len(papers)]))
            out += [f"[v{n}]split[a{n}][b{n}]", f"[b{n}]format=gray,format=gbrp,gblur=sigma=1.5,lutrgb={flat}[flat{n}]",
                    f"[l{n}]trim=start_frame={n}:end_frame={n + 1},setpts=0,format=rgba{larger}[lines{n}]",
                    f"[flat{n}][lines{n}]overlay=format=gbrp[hit{n}]",
                    f"[a{n}][hit{n}]overlay=format=gbrp:enable='eq(n,{first + k})'[v{n + 1}]"]
            n += 1
    if n:
        out.append(f"[4:v]split={n}" + "".join(f"[l{k}]" for k in range(n)))
    return ";".join(out + [f"[v{n}]{jolts(plan)}{finish}[v]"])


def large(picture):
    """How large a picture or a take is with its light on: as it is, but never smaller than the finished film."""
    wide, high = view.picture_size(picture)
    return (wide // 2 * 2, high // 2 * 2) if high > HIGH else (WIDE, HIGH)


def over(source, plan, frames, finish, out, *more):
    """Lay these frames of light over a take, or over a picture, and save it. `finish` are its last filters, and `more` is how it is saved."""
    count, out = len(frames), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:  # two who make it at once don't meet in one half-written file
        light, air, lines = (Path(tmp) / name for name in ("light", "air", "lines"))
        with open(light, "wb") as a, open(air, "wb") as b:
            for frame in frames:
                for file, data in zip((a, b), frame.shone()):
                    file.write(data)
        lines.write_bytes(b"".join(bytes(rushing(one, k).data) for one, _, many in hits(plan) for k in range(many)))
        prints = [printed(source, min(count - 1, first), frames[min(count - 1, first)]) for _, first, _ in hits(plan)]
        raw, small, made = ("-f", "rawvideo", "-framerate", str(FPS), "-s"), "{}x{}".format(*CELLS), Path(tmp) / f"lit{out.suffix}"
        command = ["ffmpeg", "-v", "error", "-y", "-i", str(source), *raw, f"{WIDE}x{HIGH * 3 // 2}", "-pix_fmt", "rgba", "-i", "-",
                   *raw, small, "-pix_fmt", "rgb48le", "-i", str(light), *raw, small, "-pix_fmt", "rgba64le", "-i", str(air),
                   *([*raw, f"{WIDE}x{HIGH}", "-pix_fmt", "rgba", "-i", str(lines)] if hits(plan) else []),
                   "-filter_complex", graph(plan, prints, finish, large(source)), "-map", "[v]", "-frames:v", str(count), *more, str(made)]
        run = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for frame in frames:
                run.stdin.write(frame.drawn())
        except BrokenPipeError:
            pass  # ffmpeg says below why it stopped
        said = run.communicate()[1].decode()
        if run.returncode or not made.is_file():
            raise Refused(f"the effects can't be drawn over {Path(source).name}: {said[-600:].strip()}")
        os.replace(made, out)
    return out


def laid(take, plan, out):
    """Draw the effects over a take. Returns the path of the new film."""
    long = seconds_of(take)
    wrong = problems(plan, long)
    if wrong:
        raise Refused("; ".join(wrong))
    plan = named(plan)
    return over(take, plan, [drawn(plan, n) for n in range(round(long * FPS))], back(take), out, "-map", "0:a?", "-c:a", "copy",
                "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-movflags", "+faststart")


def still(picture, plan, out, t=1):
    """Draw the light of a moment over a picture, whatever it is then. Returns the path of the new one."""
    wrong = problems(plan, t + 1)
    if wrong:
        raise Refused("; ".join(wrong))
    plan = named(plan)
    return over(picture, plan, [drawn(plan, round(t * FPS))], "format=yuvj444p", out, "-update", "1", "-q:v", "2")


def main(argv):
    if len(argv) != 4:
        print("usage: effects.py TAKE.mp4 EFFECTS.json OUT.mp4")
        return 2
    try:
        print(f"wrote {laid(argv[1], json.loads(Path(argv[2]).read_text(encoding='utf-8')), argv[3])}")
    except (Refused, OSError, ValueError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
