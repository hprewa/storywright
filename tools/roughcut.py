"""Play a layout as a film before anything is paid for: its cut-outs go through every shot's moves, and the camera through its own.

    python3 tools/roughcut.py SHOW_DIR EPISODE_DIR LANG OUT.mp4

Every shot has its true length and is joined to the others as the plan says (tools/assemble.py). In it everyone goes over the set from
beat to beat, at their true size, and the camera makes its move (tools/moves.py). A place that has a picture is shown in it, and moves as
the camera does; where the camera goes from one picture of it to another, the two melt into each other half-way. A place without one is
drawn in plain shapes. Effects are drawn in code, and so is the light that the film will have drawn over its takes (tools/light.py): beams,
glows, flashes, and the frames of ink and paper of an impact. Whoever has no sheet yet is there as a stand-in (tools/standins.py). Where the edit cuts
inside a take ("cuts", tools/beats.py), so does this: every piece is there, as close as it will be.

What can't be drawn yet is said in a short caption, from the shot's "does": whatever someone does without going anywhere or changing
their pose, and a camera that shakes. It stands in the corner where it hides the least of anyone. What can't be heard yet stands at the top
right: every turn of the music, and the key sounds of a beat when it comes (tools/hear.py). The lines are written too, and said by a
temporary voice, the free one that comes with ffmpeg ("flite"), as long as nobody has recorded them. It only speaks English; where there
is none, the words are all there is. A corner shows each shot's id and its length, to say which one is meant.

It is rough on purpose, and costs nothing. Judge the story, the lengths and the moves by it, never how anything looks. tools/board.py puts
it on a page with the questions to answer. OUT.mp4.json says what it was made of: once the plan or the layout has changed, the check of
the stage asks for a new one.
"""

import functools
import json
import math
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animatic  # noqa: E402
import assemble  # noqa: E402
import beats  # noqa: E402
import effects  # noqa: E402
import episode  # noqa: E402
import hear  # noqa: E402
import layout  # noqa: E402
import moves  # noqa: E402
import view  # noqa: E402
import voices  # noqa: E402
from images import Refused  # noqa: E402

FPS = assemble.FPS
WIDE, HIGH = 960, 540  # in points; upright, the two change places (shape), and so they do in the next two
PLAIN, SOFT = (480, 270), (320, 180)  # how large a place in plain shapes is drawn, frame by frame, and an effect
OFF = 0.5  # points: how far off its true place something may be, so that its course can be told in a few straight pieces
MOST = 100_000  # letters: a longer list of filters doesn't fit on a command line
EDGE, SOFTLY = 0.2, 0.03  # so far past a painted place, in shares of it, it is mirrored; from there on its soft edge lies on plain shapes
SHARP = 2  # at most so many times as wide as the film is a painted place kept, for a camera that goes close
MELT = 0.35, 0.65  # of its way: where the camera goes from one picture to another
BLINK = 4  # frames in which someone, or an effect, comes and goes
HARSH = 8  # how much stronger light and dark differ in the frames of an impact: enough for a picture of ink and paper
HOP, STRIDE, WALKS = 0.018, 8, 0.25  # how high someone who walks bobs, as a share of them; how many frames a step takes; and metres a second
SHADOW = 1.5, 120  # how much wider than their feet the shadow under someone is, soft at its edge, and how dark, of 255
SOONER, LATER = 0.5, 1.5  # seconds that a sound is written on the screen before and after its beat
FASTEST = 2  # how many times as fast a temporary voice may speak, to fit its shot
CAPTION, ROW, LETTER = 25, 37, 0.46  # points: how large a caption is, and from one line of it to the next; and how wide a letter, in shares of that
BELOW = 84  # points: so far down begin those at the top, below the shot's number and what we hear
LINE, SAYS, HEARD = 64, 62, 200  # letters in a row: of a line that is spoken, of a caption, and of what we hear
UNSEEN = "picture", "video_prompt", "still_prompt", "end_prompt", "still_refs", "link", "about", "shows", "threat_seen", "split", "no_end"


def shape(plan):
    """From here on every picture of a rough cut has the shape that this plan's settings ask for."""
    global WIDE, HIGH, PLAIN, SOFT, LINE, SAYS, HEARD
    assemble.shape(plan, small=True)
    WIDE, HIGH = view.small(960)
    PLAIN, SOFT = view.small(480), view.small(320)
    LINE, SAYS, HEARD = (64, 62, 200) if WIDE > HIGH else (36, 45, 46)


def numbers(values, start=0, off=OFF):
    """A value for every frame, as an ffmpeg expression of `on`, the number of the frame, which counts from 1. `start` is the first
    one's, from 0. It is made of straight pieces, each cut in two where it is furthest off."""
    def piece(a, b):
        far, at = max(((abs(values[n] - moves.mix(values[a], values[b], (n - a) / (b - a))), n) for n in range(a + 1, b)), default=(0, a))
        if far > off:
            return f"if(lt(on,{start + at + 1}),{piece(a, at)},{piece(at, b)})"
        rise = (values[b] - values[a]) / (b - a)
        return f"{values[a]:.1f}" + (f"+{rise:.4f}*(on-{start + a + 1})" if abs(rise) >= 1e-4 else "")
    return piece(0, len(values) - 1) if values[1:] else f"{values[0]:.1f}"


def placed(boxes, start=0, off=OFF, hop=""):
    """The filter that lays a whole picture into these boxes, one for each frame: (left, top, right, bottom), in points."""
    left, top, right, bottom = (numbers([box[k] for box in boxes], start, off) for k in range(4))
    return (f"perspective=x0='{left}':y0='{top}{hop}':x1='{right}':y1='{top}{hop}':x2='{left}':y2='{bottom}{hop}':x3='{right}':"
            f"y3='{bottom}{hop}':sense=destination:eval=frame")


def even(n):
    return int(n) // 2 * 2


HELD = "loop=loop=-1:size=1,settb=1/24,setpts=N"  # a still, for as long as it is wanted


def painted(source, eyes, picture):
    """How a painted place is laid into every frame of a camera on the move: (the filters that cut out the part of it that is seen, how large
    that is in points, its box in each frame, does the camera look past the picture?). `source` is the view that it was painted for, or a crop
    of that, and `picture` its size. Where the camera looks just past its edge it is mirrored there; where it looks further, its edges are
    soft, for the plain shapes behind it."""
    (left, top, share), where = source["part"], []
    across = share * source.get("narrow", 1)  # of the picture's width; `share` of its height
    for eye in eyes:
        turn = max(-1, min(1, math.radians((source["heading"] - eye["heading"] + 180) % 360 - 180)))
        where.append((eye["middle"] + eye["lens"] * turn / view.ASPECT, eye["horizon"], eye["lens"] / source["lens"]))
    # what is seen in each, in shares of the whole picture
    seen = [(left + across * (source["middle"] - x / z), top + share * (source["horizon"] - y / z),
             left + across * (source["middle"] + (1 - x) / z), top + share * (source["horizon"] + (1 - y) / z)) for x, y, z in where]
    ends = [(min(s[k] for s in seen), max(s[k + 2] for s in seen)) for k in (0, 1)]
    past = max(max(-first, last - 1) for first, last in ends)
    beyond, cut, borders = past > EDGE, [], []
    for first, last in ends:
        first, last = (max(0, first), min(1, last)) if beyond else (first, last)
        if last - first < 0.02:
            first, last = 0, 1
        a, b = max(0, min(first, 2 - last)), min(1, max(last, -first))  # as much of it as is mirrored has to be there
        cut.append((min(first, a), max(last, b), a, b))
    (u0, u1, a0, a1), (v0, v1, b0, b1) = cut
    # a camera that goes close needs more points than the frame has, if the picture has them
    more = min(max((u1 - u0) / across, (v1 - v0) / share) * max(z for _, _, z in where), (a1 - a0) * picture[0] / WIDE, SHARP)
    wide, high = (even(size * max(2, round(2 * more)) / 2) for size in (WIDE, HIGH))
    for (first, last, a, b), size in zip(cut, (wide, high)):
        borders += [even((a - first) / (last - first) * size), even((last - b) / (last - first) * size)]
    west, east, north, south = borders
    chain = (f"crop=iw*{a1 - a0:.5f}:ih*{b1 - b0:.5f}:iw*{a0:.5f}:ih*{b0:.5f},scale={wide - west - east}:{high - north - south}:out_range=tv,"
             f"setsar=1,format=yuv{'a' if beyond else ''}420p")
    if any(borders):
        chain += f",pad={wide}:{high}:{west}:{north},fillborders={west}:{east}:{north}:{south}:mirror"
    if beyond:
        soft = SOFTLY * wide
        sides = [far for far, open_ in (("X", ends[0][0] < 0), ("W-1-X", ends[0][1] > 1), ("Y", ends[1][0] < 0), ("H-1-Y", ends[1][1] > 1)) if open_]
        chain += ",geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='255*" + "*".join(f"min(1,({far})/{soft:.0f})" for far in sides) + "'"
    boxes = [tuple(size * (at + ((edge - begins) / part - source[middle]) * z)
                   for edge, begins, part, middle, at, size in (
                       (u0, left, across, "middle", x, wide), (v0, top, share, "horizon", y, high),
                       (u1, left, across, "middle", x, wide), (v1, top, share, "horizon", y, high))) for x, y, z in where]
    return chain, (wide, high), boxes, beyond


def only(first, last):
    """For an overlay that is there from one frame to another. It goes by the time: an overlay may have read a frame ahead, and then it counts one
    too many."""
    return f":enable='between(t,{(first - 0.5) / FPS:.4f},{(last + 0.5) / FPS:.4f})'"


class Clip:
    """One shot of the rough cut, or one piece of it (`n`, from 0): what goes into ffmpeg, and how it is put together."""

    def __init__(self, show, way, head, tail, tmp, n=0, strikes=()):
        self.show, self.way, self.tmp, self.inputs, self.graph, self.n = Path(show), way, Path(tmp), [], [], n
        piece, part = way.pieces[n], way.part(show, n) or moves.WHOLE
        self.first, last = round(piece["at"] * FPS), round(piece["until"] * FPS)
        self.long = head + last - self.first + tail
        # the flashes and impacts of the shot (beats.strikes), each with its first frame in this piece: below 0 if it began before that
        self.strikes = [(e, round((t if t < 0 else beats.shown(way.shot, t)) * FPS) - self.first + head) for e, t in strikes]
        # the moment that each frame shows
        self.at = [min(piece["to"], max(piece["from"], piece["from"] - piece["at"] + (self.first + k - head) / FPS)) for k in range(self.long)]
        self.eyes = [way.eye(t, part) for t in self.at]
        self.people = [way.people(show, t, part) for t in self.at]

    def file(self, *before, path):
        self.inputs += [[*before, "-i", str(path)]]
        return len(self.inputs) - 1

    def layers(self, drawn, size):
        """An input made of pictures drawn here, one after the other. If all of them are the same it is one, held; so (input, filters)."""
        path, first, held = self.tmp / f"{self.way.shot['id']}_{self.n}_{len(self.inputs)}.raw", None, True
        with open(path, "wb") as out:
            for layer in drawn:
                data = bytes(layer.data)
                first = first or data
                held = held and data == first
                out.write(data)
        if held:
            path.write_bytes(first)
        return self.file("-f", "rawvideo", "-pix_fmt", "rgba", "-framerate", str(FPS), "-s", "{}x{}".format(*size), path=path), (
            HELD if held else "settb=1/24,setpts=N")

    def lay(self, base, name, over, more=""):
        self.graph.append(f"[{base}][{over}]overlay=0:0:eof_action=pass{more}[{name}]")
        return name

    def plain(self, place, eyes):
        """A place in plain shapes, as it is seen in these frames."""
        name, still = f"plain{len(self.inputs)}", all(eye == eyes[0] for eye in eyes)
        k, held = self.layers((view.backdrop(eye, place, PLAIN) for eye in (eyes[:1] if still else eyes)), PLAIN)
        self.graph.append(f"[{k}:v]{held},trim=end_frame={len(eyes)},scale={WIDE}:{HIGH}:out_range=tv,setsar=1,format=yuv420p[{name}]")
        return name

    def set(self, seen, place, eyes, off):
        """A place as it is seen in these frames: in the picture that a camera has of it, or in plain shapes."""
        if not seen["picture"]:
            return self.plain(place, eyes)
        path, name = self.show / seen["picture"], f"set{len(self.inputs)}"
        chain, (wide, high), boxes, beyond = painted(seen, eyes, view.picture_size(path))
        lies = "" if all(abs(a - b) < 1 for box in boxes for a, b in zip(box, (0, 0, wide, high))) else "," + placed(boxes, off=off)
        k = self.file(path=path)
        self.graph.append(f"[{k}:v]{chain},{HELD},trim=end_frame={len(eyes)}{lies}{f',scale={WIDE}:{HIGH}' if wide > WIDE else ''}[{name}]")
        return self.lay(self.plain(place, eyes), f"{name}_in", name) if beyond else name

    def sets(self, off):
        """The place behind everyone. From one picture of it to another, or to another place, the two melt into each other."""
        way, (one, other) = self.way, self.way.views
        here, there = way.places[0], way.places[-1]
        alike = here is there and (one["picture"], one["from"]) == (other["picture"], other["from"]) or (
            here is there and not one["picture"] and not other["picture"])
        gone = [way.gone(t) for t in self.at]
        begins = next((n for n, share in enumerate(gone) if share >= MELT[0]), self.long)
        if alike or begins >= self.long:
            return self.set(one, here, self.eyes, off)
        done = max(begins + BLINK, next((n for n, share in enumerate(gone) if share >= MELT[1]), self.long))
        stays = done if here is there else begins  # from then on the first picture isn't seen, or not from where the camera now is
        base = self.set(one, here, self.eyes[:stays] + [self.eyes[stays - 1]] * (self.long - stays), off)
        over = self.set(other, there, self.eyes[begins:], off)
        self.graph.append(f"[{over}]format=yuva420p,fade=t=in:s=0:n={done - begins}:alpha=1,setpts=PTS+{begins}[melt]")
        return self.lay(base, "place", "melt")

    def effects(self, base, behind):
        """The effects over a picture, or under everyone, each from the moment it is there; and, under them, the doors that stand open."""
        found, doors = {}, []
        for n, t in enumerate(self.at):
            place = self.way.places[self.way.nearest(t)]
            for effect in self.way.effects(self.show, t):
                if bool(effect.get("behind")) == behind:
                    layer, soft = view.drawn_effect(effect, place, self.eyes[n], self.people[n], SOFT)
                    found.setdefault((effect["what"], effect["shape"]), []).append((n, layer, soft))
            if behind and self.way.beats[self.way.nearest(t)].get("state"):
                doors.append((n, *view.opened(self.eyes[n], place, self.way.beats[self.way.nearest(t)], SOFT)))
        for drawn in [doors] * any(any(layer.data[3::4]) for _, layer, _ in doors) + list(found.values()):
            runs = []
            for n, layer, soft in drawn:
                if not runs or runs[-1][-1][0] != n - 1:
                    runs.append([])
                runs[-1].append((n, layer, soft))
            for run in runs:
                (first, _, soft), last, name = run[0], run[-1][0] + 1, f"fx{len(self.inputs)}"
                k, held = self.layers((layer for _, layer, _ in run), SOFT)
                comes = f",fade=t=in:s=0:n={BLINK}:alpha=1" if first and drawn is not doors else ""
                goes = f",fade=t=out:s={max(0, last - first - BLINK)}:n={BLINK}:alpha=1" if last < self.long and drawn is not doors else ""
                self.graph.append(f"[{k}:v]{held},trim=end_frame={last - first},gblur=sigma={max(0.4, soft * SOFT[1] / view.SIZE[1]):.1f},"
                                  f"scale={WIDE}:{HIGH},format=yuva420p{comes}{goes},setpts=PTS+{first}[{name}]")
                base = self.lay(base, name + "_on", name)
        return base

    def struck(self, base):
        """The flashes and impacts over all of it: light that fills the picture and fades, and frames of ink and paper with lines that rush at the
        blow."""
        steps, blows = [], []
        for effect, first in self.strikes:
            blow = effect["shape"] == "impact"
            long = effect.get("frames", beats.INK) if blow else round(effect.get("seconds", 0.4) * FPS)
            on = range(max(0, first), min(self.long, first + long))
            if on and blow:
                steps.append(f"eq=contrast={HARSH}:saturation=0:enable='between(n,{on[0]},{on[-1]})'")
                blows.append((effect, on))
            else:
                colour = effect.get("colour", "#ffffff")[1:]
                steps += [f"drawbox=w=iw:h=ih:color=0x{colour}@{(1 - (n - first) / long) ** 2.2:.3f}:t=fill:enable='eq(n,{n})'" for n in on]
        for effect, on in blows:
            seen = self.way.places[self.way.nearest(self.at[on[0]])], self.eyes[on[0]], self.people[on[0]]
            at = view.where(effect["at"], *seen)[:2] if view.in_front(effect["at"], *seen) else (0.5, 0.5)
            k, held = self.layers([effects.rushing({**effect, "centre": at}, n, SOFT) for n in range(len(on))], SOFT)
            name = f"blow{k}"
            self.graph.append(f"[{k}:v]{held},scale={WIDE}:{HIGH},format=yuva420p,setpts=PTS+{on[0]}[{name}]")
            base = self.lay(base, f"{name}_on", name, only(on[0], on[-1]))
        if steps:
            self.graph.append(f"[{base}]{','.join(steps)}[struck]")
        return "struck" if steps else base

    def cutout(self, run, off, shadow):
        """One person in one pose, for as long as they have it: their cut-out, with a soft shadow at their feet, laid into its box in each
        frame. Someone who walks bobs a little, or they would slide like a chess piece."""
        first, last, some = run["first"], run["first"] + len(run["seen"]), run["seen"]
        middle, name = some[len(some) // 2], f"who{len(self.inputs)}"
        wide, high = view.picture_size(middle["path"])
        size = min(0.84 * WIDE / wide, 0.9 * HIGH / high, max(f["box"][3] for f in some) * HIGH / high)
        across, down = max(2, even(wide * size)), max(2, even(high * size))
        x, y = even((WIDE - across) / 2), 2
        k = self.file(path=middle["path"])
        dark = ",lutrgb=r=val*0.25:g=val*0.25:b=val*0.25" if middle["dark"] else ""
        chain = f"[{k}:v]format=rgba{',hflip' if middle['turned'] else ''}{dark},scale={across}:{down}:flags=area"
        if middle["stands"]:
            (left, top, broad, tall), (sx, sy, deep, flat) = middle["box"], middle["stands"]
            a, b = (max(2, min(size_, even(SHADOW[0] * part / tall * down))) for part, size_ in ((deep, WIDE), (flat, HIGH // 4)))
            at = [max(0, min(size_ - part, round(begin + share * long - part / 2))) for size_, part, begin, share, long in (
                (WIDE, a, x, (sx - left) / broad, across), (HIGH, b, y, (sy - top) / tall, down))]
            s = self.file("-f", "rawvideo", "-pix_fmt", "rgba", "-s", "64x64", path=shadow)
            self.graph.append(f"[{s}:v]scale={a}:{b},pad={WIDE}:{HIGH}:{at[0]}:{at[1]}:color=black@0[{name}s]")
            self.graph.append(f"{chain}[{name}f]")
            chain = f"[{name}s][{name}f]overlay={x}:{y}:format=auto"
        else:
            chain += f",pad={WIDE}:{HIGH}:{x}:{y}:color=black@0"
        boxes = []
        for f in some:
            left, top, broad, tall = f["box"]
            sx, sy = broad * WIDE / across, tall * HIGH / down
            boxes.append((left * WIDE - x * sx, top * HIGH - y * sy, (left * WIDE - x * sx) + WIDE * sx, (top * HIGH - y * sy) + HIGH * sy))
        feet = [f["ground"] and f["ground"][0][:2] for f in some]
        steps = [n for n, (a, b) in enumerate(zip(feet, feet[1:])) if a and b and math.dist(a, b) * FPS > WALKS]
        hop = ""
        if steps:
            begins, ends = first + steps[0] + 1, first + steps[-1] + 2
            hop = f"-{HOP * middle['box'][3] * HIGH:.1f}*abs(sin((on-{begins})*PI/{STRIDE}))*between(on,{begins},{ends})"
        comes = f",fade=t=in:s={first}:n={BLINK}:alpha=1" if run["comes"] else ""
        goes = f",fade=t=out:s={max(first, last - BLINK)}:n={BLINK}:alpha=1" if run["goes"] else ""
        self.graph.append(f"{chain},setsar=1,format=yuva420p,{HELD},trim=end_frame={last},"
                          f"{placed(boxes, first, off, hop)}:enable='gte(n,{first})'{comes}{goes}[{name}]")
        return name

    def everyone(self, base, off, shadow):
        """Everyone over the picture, the furthest first."""
        runs, now, order = [], {}, []
        for n, people in enumerate(self.people):
            here, stack = {}, []
            for f in people:
                left, top, broad, tall = f["box"]
                if not f["file"] or left > 1.02 or left + broad < -0.02 or top > 1.02 or top + tall < -0.02 or tall * HIGH < 2:
                    continue
                key = f["who"], f["file"], f["turned"], f["dark"]
                run = now.get(key)
                if not run:
                    comes = n > 0 and f["who"] not in {who for who, *_ in now}
                    run = {"key": key, "first": n, "seen": [], "comes": comes, "goes": False, "id": len(runs)}
                    runs.append(run)
                run["seen"].append(f)
                here[key] = run
                stack.append(run["id"])
            for key, run in now.items():
                run["goes"] = key not in here and key[0] not in {w for w, *_ in here}
            now = here
            if order and sorted(order[-1][2]) == sorted(stack) and self.stacked(n, runs, order[-1][2]):
                order[-1][1] = n + 1
            else:
                order.append([n, n + 1, stack])
        many, used = {}, {}
        for _, _, stack in order:
            for one in stack:
                many[one] = many.get(one, 0) + 1
        names = {run["id"]: self.cutout(run, off, shadow) for run in runs}
        self.graph += [f"[{names[one]}]split={count}" + "".join(f"[{names[one]}_{k}]" for k in range(count))
                       for one, count in many.items() if count > 1]
        for first, last, stack in order:
            for one in stack:
                k = used[one] = used.get(one, -1) + 1
                over = f"{names[one]}_{k}" if many[one] > 1 else names[one]
                base = self.lay(base, f"on{len(self.graph)}", over, only(first, last - 1))
        return base

    def stacked(self, n, runs, stack):
        """Is it still right to draw these in this order: is nobody drawn over someone whom they overlap, and who is nearer?"""
        them = [next(f for f in self.people[n] if f["who"] == runs[one]["key"][0]) for one in stack]
        return all(b["away"] <= a["away"] or not layout.touching(a["box"], b["box"]) for k, a in enumerate(them) for b in them[k + 1:])

    def words(self, base, texts):
        """The captions over all of it: [(text, how large, where, its first frame, the one after its last)]."""
        steps = []
        for k, (text, size, colour, at, first, last) in enumerate(texts):
            path = self.tmp / f"{self.way.shot['id']}_{self.n}_{k}.txt"
            path.write_text(text, encoding="utf-8")
            steps.append(f"drawtext=textfile={path}:fontsize={size}:fontcolor={colour}:box=1:boxcolor=black@0.55:boxborderw=6:{at}"
                         + ("" if (first, last) == (0, self.long) else f":enable='between(n,{first},{last - 1})'"))
        self.graph.append(f"[{base}]{','.join(steps)},format=yuv420p[v]")

    def make(self, texts, shadow, out):
        off = OFF
        while True:
            self.inputs, self.graph = [], []
            base = self.effects(self.sets(off), behind=True)
            self.words(self.struck(self.effects(self.everyone(base, off, shadow), behind=False)), texts)
            if len(";".join(self.graph)) < MOST:
                break
            off *= 2
        assemble.ffmpeg(*[a for i in self.inputs for a in i], "-filter_complex", ";".join(self.graph), "-map", "[v]", "-r", str(FPS),
                        "-frames:v", str(self.long), "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", str(out))


def one_after_the_other(clips, out):
    """Clips without sound, joined to one with a silent sound: a shot out of its pieces."""
    names = out.with_suffix(".txt")
    names.write_text("".join(f"file '{clip}'\n" for clip in clips), encoding="utf-8")
    assemble.ffmpeg("-f", "concat", "-safe", "0", "-i", str(names), "-f", "lavfi", "-i", f"anullsrc=r={assemble.RATE}:cl=stereo", "-map", "0:v",
                    "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest", str(out))


def drawn(way, who, step):
    """Can it be seen in the rough cut that someone does something in a step of a shot: do they go somewhere, or change?"""
    if not way.beats[1:]:
        return False
    (a, b), times = ([way.beats[n]["who"].get(who, {}) for n in (step, step + 1)]), way.times[step:step + 2]
    if beats.seen(a) != beats.seen(b) or a.get("with") != b.get("with"):
        return True
    if "with" in a:
        return drawn(way, a["with"], step)
    if "at" not in a or "at" not in b:
        return False
    places = [way.places[n] for n in (step, step + 1)]
    return places[0] is not places[1] or math.dist(*([*view.spot(place, now["at"]), 0][:3] for place, now in zip(places, (a, b)))) > 0.2 or (
        a.get("grown", 1) != b.get("grown", 1)) or way.pose(who, times[0])[0] != way.pose(who, times[1])[0]


def captions(show, way, news=()):
    """What a shot's captions say, and when, in seconds: [(text, from, to)]. What someone does is said while they are in the picture, or all
    the time if the shot never shows them. There are never more than two at a time: where there are more, they take turns. `news` comes first."""
    shot, looks, words = way.shot, moves.looks(show, way), way.shot.get("camera_move", "")
    there = [view.present(show, way.people(show, t, part)) for t, part, *_ in looks]
    ends, out = [0, *(beats.shown(shot, t) for t in way.times[1:-1]), shot["seconds"]], []
    for step, (start, end) in enumerate(zip(ends, ends[1:])):
        said = [(line, start, end) for line in news] if not step else []
        said += [(f"the camera: {words}", start, end)] if moves.SHAKES.search(words) else []
        for who in shot.get("does", {}):
            says = beats.does(shot, who, step)
            if says and not drawn(way, who, step):
                them = {who, *(b["who"].get(who, {}).get("with", who) for b in way.beats[step:step + 2])}
                seen = [(since, until) for (*_, since, until), some in zip(looks, there) if some & them]
                now = [(since, until) for since, until in seen if start <= (since + until) / 2 <= end]
                if now or not seen:
                    when = (max(start, now[0][0]), min(end, now[-1][1])) if now else (start, end)
                    said.append((f"{moves.called(way.lay, who)}: {says}", *when))
        said.sort(key=lambda line: line[1] + line[2])
        turns = math.ceil(len(said) / 2)
        if turns > 1:
            since, until = min(line[1] for line in said), max(line[2] for line in said)
            said = [(text, *(moves.mix(since, until, k / turns) for k in (n // 2, n // 2 + 1))) for n, (text, *_) in enumerate(said)]
        out += said
    return out


def waiting(names):
    """What a caption says of those who are there as stand-ins, in one line, so that there is room for what everyone does."""
    return [f"{names[0]}: a stand-in, not painted yet"] if len(names) == 1 else [f"stand-ins, not painted yet: {', '.join(names)}"] if names else []


def sounds(way):
    """What can't be heard yet in a shot, and when, in seconds: [(its row, text, from, to)], the turns of the music over its key sounds."""
    out, music, secs = [], hear.turns(way.plan), way.shot["seconds"]
    for row, says in enumerate(("music", "sound")):
        heard = [music[b["id"]] if says == "music" else ", ".join(b.get("hear", {}).get("sounds", [])) for b in way.beats]
        some = [(beats.shown(way.shot, t), text) for t, text in zip(way.times, heard) if text]
        for n, (t, text) in enumerate(some):
            end = min([secs, t + LATER, *(after - SOONER for after, _ in some[n + 1:])])
            out.append((row, f"{says}: {text}", max(0, t - SOONER), end))
    return out


def texts(show, way, head, long, line, news=()):
    """Everything that is written over a shot, for Clip.words: its id and length, its line, its captions above that, and its sounds."""
    said, up, secs = animatic.wrapped(line, LINE), 12, way.shot["seconds"]
    out = [(animatic.label(way.shot), 18, "white", "x=12:y=10", 0, long)]
    for text in reversed(said):
        out.append((text, 28, "white", f"x=(w-tw)/2:y=h-th-{up}", 0, long))
        up += 40

    def frames(start, end):
        return (0 if start == 0 else head + round(start * FPS)), (long if end == secs else head + round(end * FPS))
    now = {}
    for text, *when in captions(show, way, news):
        first, last = frames(*when)
        for part in reversed(animatic.wrapped(text, SAYS)):
            out.append((part, CAPTION, "0xffe08a", up + 4 + ROW * now.get(first, 0), first, last))
            now[first] = now.get(first, 0) + 1
    if WIDE > HIGH:
        return out + [(text, 22, "0xa8dcff", f"x=w-tw-14:y={12 + 34 * row}", *frames(*when)) for row, text, *when in sounds(way)]
    heard = []  # below the shot's number: there is no room beside it
    for _, text, *when in sounds(way):
        first, last = frames(*when)
        for part in animatic.wrapped(text, HEARD):
            row = next(k for k in range(99) if not any(k == other and first < b and a < last for other, a, b in heard))
            heard.append((row, first, last))
            out.append((part, 20, "0xa8dcff", f"x=12:y={44 + 31 * row}", first, last))
    return out


def corners(captions):
    """[(where each of the captions of a piece stands, its left and upper edge and its size, in points)], for every corner that they could stand
    in. A caption says how far above the lower edge it is there; at the top the same lines follow each other from above."""
    highest = {}
    for *_, up, first, _ in captions:
        highest[first] = max(up, highest.get(first, 0))
    for side in ("left", "right", "left at the top", "right at the top"):
        stand = []
        for text, size, _, up, first, _ in captions:
            down = (BELOW if WIDE > HIGH else 3 * BELOW) + highest[first] - up if "top" in side else HIGH - up - ROW
            wide = LETTER * size * len(text)
            stand.append((("x=16" if "left" in side else "x=w-tw-16") + (f":y={down}" if "top" in side else f":y=h-th-{up}"),
                          (16 if "left" in side else WIDE - 16 - wide, down, wide, ROW)))
        yield stand


def hidden(clip, captions, stand):
    """How much of everyone in a piece its captions hide where they stand, in the middle of the time that they are up: 1 is all of somebody, or
    their face."""
    out = 0
    for (*_, first, last), (_, (left, top, wide, high)) in zip(captions, stand):
        for f in clip.people[(first + last) // 2]:
            (x, y, broad, tall), face = f["box"], f["points"].get("face", (-1, -1))
            across = min((left + wide) / WIDE, x + broad) - max(left / WIDE, x)
            down = min((top + high) / HIGH, y + tall) - max(top / HIGH, y)
            out += max(0, across) * max(0, down) / (broad * tall) + (0 < face[0] * WIDE - left < wide and 0 < face[1] * HIGH - top < high)
    return round(out, 2)


def over(texts, clip, head):
    """What of a shot's texts is written over one piece of it, where, and when: its captions in the corner where they hide the least of anyone."""
    first = clip.first + (head if clip.n else 0)
    out = [(*text, max(0, a - first), min(clip.long, b - first)) for *text, a, b in texts if a < first + clip.long and b > first]
    captions = [text for text in out if not isinstance(text[3], str)]
    best = min(corners(captions), key=lambda stand: hidden(clip, captions, stand))
    where = iter(at for at, _ in best)
    out = [text if isinstance(text[3], str) else (*text[:3], next(where), *text[4:]) for text in out]
    return out if len(clip.way.pieces) < 2 else [(animatic.label(clip.way.shot, clip.n), *out[0][1:]), *out[1:]]


def shaded():
    """The soft shadow under everyone's feet, once: 64 by 64 points."""
    out = bytearray()
    for y in range(64):
        for x in range(64):
            far = math.hypot(x - 31.5, y - 31.5) / 32
            out += bytes((0, 0, 0, round(SHADOW[1] * max(0, 1 - far) ** 0.7)))
    return bytes(out)


@functools.lru_cache(maxsize=1)
def speaks():
    """Can this ffmpeg say a line by itself?"""
    return " flite " in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout


def said(words, narrates, seconds, out):
    """Say a line in a temporary voice, faster where it has to fit its shot. Returns the file, or None where there is no such voice."""
    text = out.with_suffix(".txt")
    text.write_text(words, encoding="utf-8")
    source = ["-f", "lavfi", "-i", f"flite=textfile={text}:voice={'slt' if narrates else 'rms'}"]
    assemble.ffmpeg(*source, "-c:a", "pcm_s16le", str(out))
    long = voices.length(out.read_bytes())
    if long > seconds - 0.05:
        fast = min(FASTEST, long / (seconds - 0.05) * 1.02)
        assemble.ffmpeg(*source, "-af", f"atempo={fast:.4f}", "-t", f"{seconds:.3f}", "-c:a", "pcm_s16le", str(out))
    return str(out)


def melts(plan, n):
    """(frames of a shot that are seen before its cut, and after its end), because it melts into the one before or after it."""
    half = [round(over / 2 * FPS) if kind and kind not in ("dip", "flash") else 0 for kind, over in map(episode.transition, plan["shots"])]
    return half[n], (half + [0])[n + 1]


def make(show, ep, lang, out):
    """Make the rough cut. Returns (what is wrong with the file, what isn't in it yet)."""
    show, ep, out = Path(show), Path(ep), Path(out)
    plan, takes, cast = assemble.opened(show, ep)
    if "beats" not in plan:
        raise Refused("only an episode made in stages has beats to play")
    shape(plan)
    lay = layout.load(ep)
    found = layout.misplaced(show, lay, plan, cast)
    if found:
        raise Refused("; ".join(found))
    primary, picks, later, met = episode.languages(plan)[0], takes.get("picks", {}), [], set()
    with tempfile.TemporaryDirectory() as tmp:
        jobs, chosen, spoken, pieces = [], {}, {}, {}
        shadow = Path(tmp) / "shadow.raw"
        shadow.write_bytes(shaded())
        struck = {shot["id"]: beats.strikes(plan, shot) for shot in plan["shots"] if shot.get("beats")}
        for n, shot in enumerate(plan["shots"]):
            sid, words = shot["id"], episode.narration(shot, lang, primary).strip()
            voice = picks.get("voices", {}).get(lang, {}).get(sid) or (
                assemble.newest_that_fits(takes, sid, lang, shot["seconds"], show, words) if words else None)
            if words and not voice and lang == "en" and speaks():
                voice = said(words, shot.get("speaker", "narrator") == "narrator", shot["seconds"], Path(tmp) / f"{sid}.wav")
            if voice:
                spoken[sid] = voice
            elif words:
                later.append(f"{sid}: there is no temporary voice for its line, so it is only written")
            line = words or shot.get("wordless", "")
            for key in ("narration", "wordless"):
                if not voice:
                    shot.pop(key, None)
            gone = [s["file"] for s in shot.get("sounds", []) if not (show / s["file"]).is_file()]
            later += [f"{sid}: no sound file yet: {f}" for f in gone]
            shot["sounds"] = [s for s in shot.get("sounds", []) if s["file"] not in gone]
            shot.pop("continues", None)
            if shot.get("beats"):
                way = moves.Way(lay, plan, {**shot, "camera": beats.camera(shot, 0)} if beats.look(shot) else shot)  # the edit turns that light
                head, tail = melts(plan, n)
                clips = [Clip(show, way, 0 if k else head, 0 if k + 1 < len(way.pieces) else tail, tmp, k, struck[sid]) for k in range(len(way.pieces))]
                new = sorted({f["who"] for clip in clips for people in clip.people for f in people if f["file"] and f["waits"]} - met)
                met |= set(new)
                written = texts(show, way, head, sum(clip.long for clip in clips), line,
                                waiting([moves.called(lay, who) for who in new]))
                chosen[sid], pieces[sid] = str(Path(tmp) / f"{sid}.mp4"), [str(Path(tmp) / f"{sid}_{clip.n}.mp4") for clip in clips]
                jobs += [(clip, over(written, clip, head), shadow, file) for clip, file in zip(clips, pieces[sid])]
            shot.pop("cuts", None)  # they are in the clip
        gone = [b["file"] for b in plan.get("beds", []) if not (show / b["file"]).is_file()]
        later += [f"no sound file yet: {f}" for f in gone]
        plan["beds"] = [b for b in plan.get("beds", []) if b["file"] not in gone]
        music = picks.get("music") if (show / str(picks.get("music"))).is_file() else None
        later += [] if music else ["no music yet"]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda job: job[0].make(*job[1:]), jobs))
            list(pool.map(lambda sid: one_after_the_other(pieces[sid], Path(chosen[sid])), pieces))
        cuts = assemble.cutting_list(show, plan, {"calls": takes["calls"], "picks": {"shots": chosen, "voices": {lang: spoken}}}, cast, lang, True)
        wrong = [line for line in assemble.film(show, cuts, music, out) if " s long" in line or "phones" in line]  # the rest is for the film itself
    plan = episode.load(ep / "episode.json")
    record(out).write_text(json.dumps({"made_of": made_of(show, plan, lay)}) + "\n", encoding="utf-8")
    return wrong, later


def record(out):
    return Path(f"{out}.json")


def made_of(show, plan, lay):
    """What a rough cut is made of: each shot, with a sum of all that is seen and heard in it. A line counts in the first language only:
    another one that is added changes nothing."""
    out, frames, first = [], beats.frames(plan, middle=True), episode.languages(plan)[0]
    music = hear.turns(plan)
    written = {b["id"]: [music[b["id"]], b.get("hear", {}).get("sounds", []), *beats.lights(b, beats.STRIKES)] for b in plan["beats"]}
    for shot in plan["shots"]:
        pictures = [layout.drawn_from(show, lay, plan, f) for f in frames if f["shot"] == shot["id"]]
        plays = {k: v for k, v in shot.items() if k not in UNSEEN} | {"narration": episode.narration(shot, first, first)}
        out.append([shot["id"], layout.summed([plays, pictures, [written[b] for b in shot.get("beats", [])]])])
    return out


def problems(show, ep, out):
    """What is wrong with the film itself, for the check of the stage, as lines of text."""
    if not record(out).is_file():
        return [f"{Path(out).name} has no {record(out).name} beside it: make it with tools/roughcut.py"]
    plan, wrong = episode.load(Path(ep) / "episode.json"), []
    then, now = dict(json.loads(record(out).read_text(encoding="utf-8"))["made_of"]), dict(made_of(show, plan, layout.load(ep)))
    old = [sid for sid in dict.fromkeys([*now, *then]) if now.get(sid) != then.get(sid)]
    if old or list(then) != list(now):
        wrong.append(f"it was made before {', '.join(old) or 'the order of the shots'} changed: make it again")
    plays, secs = assemble.seconds_of(out), sum(s["seconds"] for s in plan["shots"])
    if abs(plays - secs) > 0.05 * secs:
        wrong.append(f"it is {plays:.1f} s long; the plan says {secs:g} s")
    return wrong


def main(argv):
    if len(argv) != 5:
        print("usage: roughcut.py SHOW_DIR EPISODE_DIR LANG OUT.mp4")
        return 2
    try:
        wrong, later = make(*argv[1:])
        plan, lay = episode.load(Path(argv[2]) / "episode.json"), layout.load(argv[2])
        planned = [line for lines in moves.checks(argv[1], lay, plan).values() for line in lines]
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    print("\n".join([f"wrote {argv[4]}", *(f"not there yet: {line}" for line in later), *wrong, *planned]
                    + ([] if wrong or planned else ["ok: it plays as the plan says, and every move is planned"])))
    return 1 if wrong or planned else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
