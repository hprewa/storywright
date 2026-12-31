"""Work out where everyone is in a camera's picture, and draw it roughly, to scale. Used by layout.py, whose header
says how a place, its cameras and the poses are written down.

Everything drawn is measured in shares of the picture: (0, 0) is its top left corner and (1, 1) its bottom right.
"""

import functools
import math
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
from images import Refused  # noqa: E402

SHAPES = {"16:9": (1280, 720), "9:16": (720, 1280)}
SIZE = WIDE = SHAPES["16:9"]  # of the pictures of the plan at hand (shape), in points; and of one that is always wide, such as the lineup
ASPECT = SIZE[0] / SIZE[1]
UPRIGHT = 9 / 16 / ASPECT  # how much of a wide picture's width an upright cut from its middle, 9:16, keeps
MIDDLE = 0.5 - UPRIGHT / 2, 0.5 + UPRIGHT / 2  # and where it lies
NEAR = 0.3  # metres in front of the camera from which something can be seen
WAYS = "left", "right", "us", "away"
BEHIND, ASIDE, LOW = 60, 120, 20  # degrees from where a camera looks: up to there the sun is behind everyone, then beside them; and a low sun
GOLD, SHADED, DARK = "#ffd9a0", 0.72, 0.2  # the light of a sun behind someone, how much of its colour their front keeps, and a dark shape
DIM = 0.34  # the same for a dark shape right in front of the sun, when the place is lit as usual: some of that light falls on its front
FADES = 0.82, 0.94  # of a figure's height: from here to there the bright edge of a dark shape ends, above the feet it stands on
SHINE, SHEEN = 1.15, 0.5  # what that light makes of their own colours: so many times as bright, and so much of its own colour over them
RIM = 1.5, 8, 0.013  # how far that light reaches into a figure: this share of their height, and at least and at most so many points of the picture
ROWS, FINE = 48, 160  # how finely a cut-out is looked at to throw its shadow, and when the shadow itself is what is to be seen
ON_SOMEBODY = 120  # how dark a shadow is on somebody: their face can still be read in it
FINEST = 3000  # rows of an outline, and never more
INKY, ENOUGH = 70, 0.6  # of 255: as dark as a shape against the sun; and how much of the dark a picture is meant to have it must have
GLIMPSE, SPECK = 0.02, 0.0005  # how much of someone must be in a picture to be named in its words; and how much of it a beam or a glow must fill
PUFF = ((0, 0, 0.9, 110), (-0.35, -0.12, 0.6, 120), (0.3, -0.2, 0.65, 120), (0.1, 0.3, 0.6, 130), (-0.25, 0.28, 0.5, 130),
        (0.42, 0.16, 0.45, 110), (0, -0.38, 0.5, 100))
GROWS, FRONDS = ("tree", "palm"), 11  # what stands on one spot, with a trunk and a crown; and how many leaves a palm shows
COLOURS = {"house": "#b98f63", "door": "#6b4a2e", "tree": "#4f6b35", "palm": "#5f7d38", "flat": "#a9c7cf", "box": "#a59a86",
           "ground": "#b08d62", "sky": "#bcd3e2", "haze": "#f3dfb8", "roof": "#a88a50", "trunk": "#6e553c"}


def aspect_of(plan):
    """The shape of a plan's pictures, as it is written: "16:9" if it doesn't say."""
    return plan.get("settings", {}).get("aspect", "16:9")


def shape(plan):
    """From here on every picture is drawn and measured in the shape that this plan's settings ask for."""
    global SIZE, ASPECT
    if aspect_of(plan) not in SHAPES:
        raise Refused(f"no picture can be laid out in the shape {aspect_of(plan)}: it is {' or '.join(SHAPES)}")
    SIZE = SHAPES[aspect_of(plan)]
    ASPECT = SIZE[0] / SIZE[1]


def small(points):
    """A size in the shape of the pictures, whose longer side has so many points."""
    return tuple(round(points * side / max(SIZE)) for side in SIZE)


def camera(place, name):
    """A camera, with a crop worked out: where it stands, its lens, its horizon and middle, and its part of the picture. A crop of a picture
    in another "shape" takes less of its width than of its height: "narrow" is so many times as much."""
    cam = place["cameras"][name]
    if "crop" not in cam:
        return {"middle": 0.5, "picture": None, "part": (0, 0, 1), **cam, "from": name}
    base, zoom, (u, v) = camera(place, cam["crop"]), cam["zoom"], cam["centre"]
    left, top, share = base["part"]
    wide, high = SHAPES[base.pop("shape")] if "shape" in base else SIZE
    less, before = ASPECT * high / wide, base.get("narrow", 1)
    return {**base, **{own: cam[own] for own in ("sun", "light") if own in cam}, "lens": base["lens"] * zoom,
            "horizon": 0.5 + (base["horizon"] - v) * zoom, "middle": 0.5 + (base["middle"] - u) * zoom / less,
            "part": (left + (u - 0.5 * less / zoom) * share * before, top + (v - 0.5 / zoom) * share, share / zoom),
            **({"narrow": before * less} if before * less != 1 else {})}


def seen_from(view, point):
    """A point as the camera has it: (metres to the right, metres away, metres above it)."""
    x, y, z = [*point, 0][:3]
    dx, dy, turn = x - view["at"][0], y - view["at"][1], math.radians(view["heading"])
    return (dx * math.cos(turn) - dy * math.sin(turn), dx * math.sin(turn) + dy * math.cos(turn), z - view["at"][2])


def in_picture(view, seen):
    """(across, down, picture heights per metre) for a point as the camera has it: 0 to 1 is inside the picture."""
    right, away, up = seen
    per = view["lens"] / away
    return view["middle"] + right * per / ASPECT, view["horizon"] - up * per, per


def lit_by(place, beat, name):
    """The light of a picture in words: that of its beat, or its camera's own."""
    return camera(place, name).get("light", beat["light"]).strip()


def travel(place, first, last, into=None):
    """How a camera moves from one view to another, in words, and whether the light turns meanwhile; "" if all stays as it is.
    `into` is the place where it ends, for a shot that goes from one place to another."""
    if into is not None and into is not place:
        return "moves slowly"
    a, b = camera(place, first), camera(place, last)
    spot, closer = a["at"] == b["at"] and a["heading"] == b["heading"], b["lens"] / a["lens"]
    moves = "" if spot and all(abs(a[key] - b[key]) < 1e-6 for key in ("lens", "horizon", "middle")) else "moves slowly" + (
        "" if not spot else " closer" if closer > 1.02 else " back" if closer < 0.98 else " across")
    return f"{moves or 'stays where it is'}, and the light turns" if a.get("light") != b.get("light") else moves


def sun_over(place, view):
    """The sun of a place, moved for a camera that has one of its own; None if there is none."""
    return {**place.get("sun", {}), **view.get("sun", {})} or None


def light(place, view):
    """Where the sun is for a camera: how far to the right of where it looks ("turn", in degrees; behind it at 180), and how
    high ("up"). None for a place without a sun."""
    sun = sun_over(place, view)
    return sun and {"turn": (sun["from"] - view["heading"] + 180) % 360 - 180, "up": sun["up"]}


def disc(view, place):
    """Where the sun itself stands in a camera's picture, (across, down), or outside it. None if the camera has its back to it."""
    sun = light(place, view)
    if not sun or abs(sun["turn"]) >= 90:
        return None
    turn, up = math.radians(sun["turn"]), math.radians(sun["up"])
    return view["middle"] + view["lens"] * math.tan(turn) / ASPECT, view["horizon"] - view["lens"] * math.tan(up) / math.cos(turn)


def lit(sun, ground=True, against=False):
    """What the sun does to everyone in a picture, in words for whoever paints it. `ground` is whether anyone's feet are in it, and
    `against` whether the camera looks straight into it."""
    if not sun:
        return ""
    if against:
        return (f"The camera looks straight into the {'low ' if sun['up'] < LOW else ''}sun, which stands in the picture behind everyone. So the "
                "whole picture is in shade: the ground, the houses, the trees and everyone in front of that bright sky are dark shapes, nearly "
                "black, with a thin bright edge where the light comes round them. Nothing and nobody is lit from the front.")
    off, side, other, wraps = abs(sun["turn"]), *(("right", "left") if sun["turn"] > 0 else ("left", "right")), ""
    low, long = ("low ", "long ") if sun["up"] < LOW else ("", "")
    if off < BEHIND:
        aside = "" if off < 8 else "a little to the {}" if off < 35 else "to the {}"
        stands, falls = f"{low}behind everyone" + (f", {aside.format(side)}" if aside else ""), "towards the camera" + (
            f" and {aside.format(other)}" if aside else "")
        does = ["every front lies in soft shade"]
        wraps = (f" Its light falls on everyone from behind, {f'most of all on their {side} side, ' if aside else ''}and wraps softly round "
                 "their hair, their shoulders and their clothes. Where it falls, their own colours turn warm and bright, and fade gently "
                 "into the shade.")
    elif off <= ASIDE:
        stands, falls = f"{low}on the {side}", f"to the {other}"
        does = [f"the {side} side of everyone is bright and the other in soft shade"]
    else:
        stands, falls, does = f"{low}behind the camera", "away from the camera", ["every front is fully lit"]
    does += [f"{long}shadows fall over the ground {falls}"] if ground else []
    return f"The sun stands {stands}: " + (", ".join(does[:-1]) + ", and " if does[1:] else "") + does[-1] + "." + wraps


def spot(place, at):
    return list(place["spots"][at] if isinstance(at, str) else at)


def before_sun(f, view, place):
    """Does the sun stand right behind someone (one of `figures`), as a camera sees them: do they cover a part of its disc?"""
    sun, (left, top, broad, tall) = disc(view, place), f["box"]
    if not sun or not f["file"]:
        return False
    reach = sun_over(place, view).get("wide", 0.05) / 2
    return any(math.hypot(max(left + a * broad - sun[0], sun[0] - left - b * broad, 0), (top + (row + 0.5) / ROWS * tall - sun[1]) / ASPECT) < reach
               for row, runs in enumerate(outline(f["path"], f["turned"])) for a, b in runs)


def picture_size(path):
    return measured_size(str(path), Path(path).stat().st_mtime if Path(path).is_file() else 0)


@functools.lru_cache(maxsize=None)
def measured_size(path, _changed):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout.split()
    if not out:
        raise Refused(f"can't read the picture {path}")
    return tuple(int(n) for n in out[0].split(",")[:2])


def facing(place, beat, who, view):
    """The way someone faces as this camera sees it: left, right, us or away."""
    now = beat["who"][who]
    if now["faces"] in WAYS:
        return now["faces"]
    other = beat["who"].get(now["faces"], {}).get("at", now["faces"])
    here, there = (seen_from(view, spot(place, p)) for p in (now["at"], other))
    return "right" if there[0] > here[0] else "left"


def figure(show, lay, place, view, beat, who, poses={}):
    """Where one person's pose goes in the picture: its box (left, top, wide, tall, in shares of the picture),
    how far away it is and its file. None for someone hidden or behind the camera. Someone who is "with" another
    is drawn in the other's pose: they share its box, and have no file of their own."""
    now = beat["who"].get(who, {})
    if "with" in now:
        both = figure(show, lay, place, view, beat, now["with"], poses)
        return both and {**both, "who": who, "file": None}
    if "at" not in now:
        return None
    at = spot(place, now["at"])
    seen = seen_from(view, at)
    if seen[1] < NEAR:
        return None
    man = lay["people"][who]
    pose = man["poses"][poses.get(who) or now.get("pose", "stand")]
    (x, y, per), away, foot = in_picture(view, seen), seen[1], pose.get("foot", [0.5, 1])
    if "held" in now:  # where the holder's own picture has that hand, whatever the map says: everyone is a flat board that faces the camera
        holder, _, hand = now["held"].partition(".")
        by = figure(show, lay, place, view, beat, holder, poses)
        if not by or hand not in by["points"]:
            return None
        (x, y), per, away, foot = by["points"][hand], by["per"], by["away"] - 0.001, pose.get("held", [0.5, 0.5])
    wide, high = picture_size(Path(show) / pose["file"])
    tall = man["tall"] * pose.get("tall", 1) * now.get("grown", 1) * per
    broad = tall * wide / high / ASPECT
    turned = facing(place, beat, who, view) in ("left", "right") and pose.get("looks", "right") in ("left", "right") \
        and facing(place, beat, who, view) != pose.get("looks", "right")
    flip = (lambda at: [1 - at[0], at[1]]) if turned else (lambda at: at)
    u, v = flip(foot)
    left, top, up = x - u * broad, y - v * tall, pose.get("flies") or "held" in now
    return {"who": who, "box": (left, top, broad, tall), "away": away, "per": per, "turned": turned,
            "file": pose["file"], "path": str(Path(show) / pose["file"]),
            "stands": None if up else (x, y, 0.45 * man["tall"] * per, 0.45 * man["tall"] * per * min(1, view["at"][2] / away)),
            "ground": None if up or at[2:] and at[2] else (at, (u, v), broad * ASPECT / per, tall / per),
            "front": [flip(p) for p in pose.get("front", [])], "back": pose.get("back", pose.get("looks") == "away"),
            "glows": man.get("glows"), "shines": pose.get("shines", False), "sheet": pose.get("sheet"), "waits": pose.get("waits", False),
            "points": {k: (left + flip(p)[0] * broad, top + p[1] * tall) for k, p in pose.get("points", {}).items()}}


def figures(show, lay, plan, frame):
    """Everyone in one of the plan's pictures, the furthest first."""
    shape(plan)
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    place = lay["places"][beat["place"]]
    view = camera(place, frame["camera"])
    found, into_it, out = [figure(show, lay, place, view, beat, who, frame.get("poses") or {}) for who in beat["who"]], bool(view.get("against")), []
    for f in filter(None, found):
        dark = into_it or f["who"] in (frame.get("dark") or [])
        out.append({**f, "dark": dark, "dim": dark and not into_it and before_sun(f, view, place)})
    return sorted(out, key=lambda f: -f["away"])


def inside(box):
    """How much of a box is in the picture, as a share of the box or of the picture, whichever is the smaller."""
    left, top, wide, tall = box
    across = max(0, min(1, left + wide) - max(0, left))
    down = max(0, min(1, top + tall) - max(0, top))
    return across * down / max(min(wide * tall, 1), 1e-9)


def seen(show, f, most=1, across=(0, 1)):
    """How much of someone (one of `figures`) is in the picture, as a share of them or of `most` of the picture, whichever is the
    smaller; or in a part of it only, from here to there `across`. Only where their cut-out is solid: the empty corner under a wing is nobody."""
    if not f["file"]:
        left, top, broad, tall = f["box"]
        first, last = max(left, across[0]), min(left + broad, across[1])
        return inside((first, top, max(0, last - first), tall)) if across != (0, 1) else inside(f["box"])
    (left, top, broad, tall), here, whole = f["box"], 0, 0
    for row, runs in enumerate(outline(f["path"], f["turned"])):
        down = max(0, min(1, top + (row + 1) / ROWS * tall) - max(0, top + row / ROWS * tall))
        for a, b in runs:
            here += max(0, min(across[1], left + b * broad) - max(across[0], left + a * broad)) * down
            whole += (b - a) * broad * tall / ROWS
    return here / max(min(whole, most), 1e-9)


def present(show, people):
    """Who can be said to be in a picture: a fifth of them is, or they fill a good part of it."""
    return {f["who"] for f in people if seen(show, f, 1 / 3) >= 0.2}


def face_shows(figure):
    """Is their face in the picture? It is, unless the pose's point "face" (layout.json) lies outside it, or it shows their back."""
    x, y, *_ = figure["points"].get("face", (0.5, 0.5))
    return not figure["back"] and 0 < x < 1 and 0 < y < 1


def glimpsed(show, people):
    """{who: how they stand in the picture} for everyone of whom something can be seen in it."""
    return {f["who"]: f for f in people if seen(show, f) > GLIMPSE}


# --- drawing -----------------------------------------------------------------------------------------------------

def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


class Layer:
    """A picture of flat shapes, see-through where nothing is drawn. Points are in shares of the picture."""

    def __init__(self, size=None, colour="#000000"):
        size = size or SIZE
        self.size, self.data = size, bytearray(bytes((*rgb(colour), 0)) * (size[0] * size[1]))

    def shape(self, points, colour, alpha=255):
        wide, high = self.size
        pts = [(x * wide, y * high) for x, y in points]
        paint = bytes((*(rgb(colour) if isinstance(colour, str) else colour), alpha))
        for row in range(max(0, math.floor(min(y for _, y in pts))), min(high, math.ceil(max(y for _, y in pts)) + 1)):
            at, cross = row + 0.5, []
            for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                if (y0 <= at) != (y1 <= at):
                    cross.append(x0 + (at - y0) * (x1 - x0) / (y1 - y0))
            cross.sort()
            for a, b in zip(cross[::2], cross[1::2]):
                a, b = max(0, round(a)), min(wide, round(b))
                if b > a:
                    self.data[(row * wide + a) * 4:(row * wide + b) * 4] = paint * (b - a)

    def oval(self, x, y, across, down, colour, alpha=255):
        self.shape([(x + across / 2 * math.cos(k * math.pi / 24), y + down / 2 * math.sin(k * math.pi / 24))
                    for k in range(48)], colour, alpha)


def shade(colour, by):
    return tuple(min(255, max(0, round(c * by))) for c in rgb(colour))


def solid(view, points):
    """The part of a flat shape in front of the camera, as points of the picture."""
    seen, out = [seen_from(view, p) for p in points], []
    for a, b in zip(seen, seen[1:] + seen[:1]):
        if a[1] >= NEAR:
            out.append(a)
        if (a[1] >= NEAR) != (b[1] >= NEAR):
            k = (NEAR - a[1]) / (b[1] - a[1])
            out.append(tuple(p + k * (q - p) for p, q in zip(a, b)))
    return [in_picture(view, p)[:2] for p in out] if len(out) > 2 else []


def shows_thing(view, place, name):
    """Is something of the place, by its "id" (a door), in a camera's picture? Whatever isn't on the map can be anywhere: dust, say."""
    flat = [solid(view, points) for t in place.get("things", []) if t.get("id") == name for points, *_ in faces(t)]
    boxes = [(min(x), min(y), max(x) - min(x), max(y) - min(y)) for x, y in (zip(*points) for points in flat if points)]
    return any(inside(box) >= 0.1 for box in boxes) if flat else True


def grounded(thing):
    """Does a thing lie on the ground, such as water? A flat one whose points have a height hangs in the air: the edge of a roof."""
    return thing["kind"] == "flat" and len(thing["shape"][0]) < 3


def faces(thing):
    """The flat faces of a thing: (points, colour, how light)."""
    colour, kind = thing.get("colour", COLOURS[thing["kind"]]), thing["kind"]
    up = (lambda p, z: [*p, z])
    if kind == "flat":
        return [([p if len(p) == 3 else up(p, 0) for p in thing["shape"]], colour, 1)]
    if kind == "door":
        a, b, t = thing["from"], thing["to"], thing["tall"]
        return [([up(a, 0), up(b, 0), up(b, t), up(a, t)], colour, 1)]
    base, tall = thing["base"], thing.get("wall", thing.get("tall"))
    out = [([up(a, 0), up(b, 0), up(b, tall), up(a, tall)], colour, 1 - 0.12 * (k % 2))
           for k, (a, b) in enumerate(zip(base, base[1:] + base[:1]))]
    if kind == "box":
        return out + [([up(p, tall) for p in base], colour, 1.1)]
    mid = [sum(p[k] for p in base) / 4 for k in (0, 1)]
    a, b, c, d = ([m + (p - m) * 1.14 for p, m in zip(q, mid)] for q in base)  # the eaves stand out past the walls
    r1, r2 = ([(p + q) / 2 for p, q in zip(*pair)] for pair in ((a, d), (b, c)))
    top, low, thatch = thing["ridge"], tall - 0.15, thing.get("roof", COLOURS["roof"])
    return out + [([up(a, low), up(b, low), up(r2, top), up(r1, top)], thatch, 1.05),
                  ([up(c, low), up(d, low), up(r1, top), up(r2, top)], thatch, 0.85),
                  ([up(a, low), up(d, low), up(r1, top)], thatch, 0.75), ([up(b, low), up(c, low), up(r2, top)], thatch, 0.9)]


def grown(thing, x, y, per, shaded):
    """A tree or a palm as flat shapes, the trunk before the crown. The leaves of a tree begin low down, those of a palm all stand at its top."""
    tall, crown, trunk = (thing[k] * per for k in ("tall", "crown", "trunk"))
    bark, leaf = shade(thing.get("bark", COLOURS["trunk"]), shaded), shade(thing.get("colour", COLOURS[thing["kind"]]), shaded)
    if thing["kind"] == "tree":
        return [("shape", [(x - trunk / 2 / ASPECT, y), (x + trunk / 2 / ASPECT, y), (x + trunk / 2 / ASPECT, y - tall * 0.6),
                           (x - trunk / 2 / ASPECT, y - tall * 0.6)], bark), ("oval", x, y - tall * 0.68, crown / ASPECT, tall * 0.64, leaf)]
    top, star = y - tall + crown * 0.4, []
    for k in range(2 * FRONDS):
        turn, out = math.pi * (k / FRONDS - 0.5), crown / 2 * (0.38 if k % 2 else 1)
        star.append((x + out * math.cos(turn) / ASPECT, top + out * (0.8 * math.sin(turn) + 0.3 * abs(math.cos(turn)))))  # their tips hang down
    return [("shape", [(x - trunk / 2 / ASPECT, y), (x + trunk / 2 / ASPECT, y), (x + trunk * 0.3 / ASPECT, top), (x - trunk * 0.3 / ASPECT, top)],
             bark), ("shape", star, leaf)]


def backdrop(view, place, size=None):
    """The place in plain shapes, for a camera that has no picture of it."""
    size = size or SIZE
    layer, line, shaded = Layer(size), view["horizon"], DARK if view.get("against") else 1
    colours = {k: rgb(place.get("colours", {}).get(k, COLOURS[k])) for k in ("sky", "haze", "ground")}
    for row in range(size[1]):
        y = row / size[1]
        k = max(0, min(1, (line - y) / 0.6))
        paint = tuple(round(h + (s - h) * k) for h, s in zip(colours["haze"], colours["sky"])) if y < line else tuple(
            round(c * shaded * (1.12 - 0.2 * min(1, (y - line) / 0.6))) for c in colours["ground"])
        layer.data[row * size[0] * 4:(row + 1) * size[0] * 4] = bytes((*paint, 255)) * size[0]
    sun = disc(view, place)
    if sun:
        broad = sun_over(place, view).get("wide", 0.05)
        layer.oval(*sun, broad, broad * ASPECT, "#fff6d8")
    drawn = []
    for thing in place.get("things", []):
        if thing["kind"] in GROWS:
            seen = seen_from(view, thing["at"])
            if seen[1] >= NEAR:
                drawn.append((seen[1], grown(thing, *in_picture(view, seen), shaded)))
            continue
        for points, colour, light in faces(thing):
            flat = solid(view, points)
            if flat:
                far = 1e6 if grounded(thing) else sum(seen_from(view, p)[1] for p in points) / len(points)
                drawn.append((far - (0.5 if thing["kind"] == "door" else 0), [("shape", flat, shade(colour, light * shaded))]))
    for _, parts in sorted(drawn, key=lambda d: -d[0]):
        for what, *args in parts:
            getattr(layer, what)(*args)
    return layer


def inky(picture, part=(0, 0, 1), narrow=1):
    """How much of a picture (a file, or a part of one; or a Layer) is as dark as a shape against the sun, as a share of it."""
    if isinstance(picture, Layer):
        points = [(3 * r + 6 * g + b) / 10 for r, g, b in zip(*(picture.data[k::4] for k in range(3)))]
    else:
        left, top, share = part
        run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(picture), "-vf",
                              f"crop=iw*{share * narrow:.5f}:ih*{share:.5f}:iw*{left:.5f}:ih*{top:.5f},"
                              "scale={}:{}:flags=area,format=gray".format(*small(160)), "-frames:v", "1", "-f", "rawvideo", "-"], capture_output=True)
        if run.returncode:
            raise Refused(f"can't read the picture {picture}")
        points = run.stdout
    return sum(p < INKY for p in points) / len(points)


def where(at, place, view, people):
    """(across, down, picture heights per metre) of a spot, or of someone or a point of their pose ("hero.hand")."""
    name, _, point = at.partition(".") if isinstance(at, str) else ("", "", "")
    f = next((f for f in people if f["who"] == name), None)
    if f:
        left, top, wide, tall = f["box"]
        return (*f["points"].get(point, (left + wide / 2, top + tall / 2)), f["per"])
    return in_picture(view, seen_from(view, spot(place, at)))


def touched(name, beat, place, view, people):
    """The box of what a contact names: a person, a point of their pose, or one of the beat's effects."""
    effect = next((e for e in beat.get("effects", []) if e["what"] == name), None)
    if effect:
        x, y, per = where(effect["at"], place, view, people)
        big = effect["size"] * per
        return x - big / ASPECT / 2, y - big / 2, big / ASPECT, big
    person = next(f for f in people if f["who"] == name.partition(".")[0])
    if "." not in name:
        return person["box"]
    x, y, per = where(name, place, view, people)
    return x - 0.2 * per / ASPECT, y - 0.2 * per, 0.4 * per / ASPECT, 0.4 * per


def effects(show, lay, beat, bare=False):
    """A beat's effects; a shadow in the shape of one of somebody's poses ("as": "giant.wings") comes with the file it is taken from. Without what is
    over in a moment (beats.strikes), and, for a picture that is `bare`, without all the light that the edit draws."""
    def path(shape):
        who, _, pose = shape.partition(".")
        return str(Path(show) / lay["people"][who]["poses"][pose]["file"])
    gone = beats.lights(beat) if bare else beats.lights(beat, beats.STRIKES)
    return [{**e, "path": path(e["as"])} if "as" in e else e for e in beat.get("effects", []) if e not in gone]


def cast_on(layer, names, place, view, people):
    """Leave of a layer only what falls on these things of the place, and on these people."""
    on, white = Layer(layer.size), "#ffffff"
    for thing in place.get("things", []):
        for points, _, _ in faces(thing) if thing["kind"] not in GROWS and thing.get("name") in names else []:
            on.shape(solid(view, points) or [(0, 0)], white)
    for f in people:
        if f["who"] in names and f["file"]:
            left, top, wide, tall = f["box"]
            for row, runs in enumerate(outline(f["path"], f["turned"], FINE)):
                for a, b in runs:
                    on.shape([(left + p * wide, top + (row + q) / FINE * tall) for p, q in ((a, 0), (b, 0), (b, 1), (a, 1))], white, ON_SOMEBODY)
    layer.data[3::4] = bytes(map(min, layer.data[3::4], on.data[3::4]))


def in_front(at, place, view, people):
    """Is a spot, or someone's hand, in front of the camera? Someone behind it is not among the `people` it sees."""
    if isinstance(at, str) and at not in place["spots"]:
        return any(f["who"] == at.partition(".")[0] for f in people)
    return seen_from(view, spot(place, at))[1] >= NEAR


def drawn_effect(effect, place, view, people, size=None):
    """One effect as a layer of its own, and how soft its edges are."""
    size = size or SIZE
    layer = Layer(size, effect["colour"] if effect["shape"] != "shade" else "#000000")
    if not all(in_front(effect[k], place, view, people) for k in ("at", "from", "to") if k in effect):
        return layer, 1  # it begins or ends behind the camera
    if effect["shape"] == "beam":
        (x0, y0, p0), (x1, y1, p1) = (where(effect[k], place, view, people) for k in ("from", "to"))
        dx, dy = (x1 - x0) * ASPECT, y1 - y0
        long = math.hypot(dx, dy) or 1
        nx, ny = -dy / long / 2, dx / long / 2
        for share, colour in ((1, effect["colour"]), (0.4, "#ffffff")):
            a, b = effect["size"] * share * p0, effect["size"] * share * p1
            layer.shape([(x0 + nx * a / ASPECT, y0 + ny * a), (x1 + nx * b / ASPECT, y1 + ny * b),
                         (x1 - nx * b / ASPECT, y1 - ny * b), (x0 - nx * a / ASPECT, y0 - ny * a)], colour, 230)
        return layer, 4 + effect["size"] * max(p0, p1) * size[1] / 9
    x, y, per = where(effect["at"], place, view, people)
    big = effect["size"] * per
    if effect["shape"] == "dome":
        layer.oval(x, y, big / ASPECT, big, effect["colour"], 220)
        layer.oval(x, y, big * 0.95 / ASPECT, big * 0.95, effect["colour"], 60)
        return layer, 2
    if effect["shape"] == "puff":
        for dx, dy, share, alpha in PUFF:
            layer.oval(x + dx * big / ASPECT, y + dy * big, big * share / ASPECT, big * share, effect["colour"], alpha)
        return layer, 9
    if effect["shape"] == "bits":
        many, half = effect.get("many", 24), effect["each"] * per / 2 / (4 / 3) if "each" in effect else 0.05 * big
        for k in range(many):  # small slivers, spread like the seeds of a sunflower
            turn, out, long = k * 2.4, big / 2 * math.sqrt((k + 0.5) / many), half * (1 + k % 3 / 3)
            cx, cy, dx, dy = x + out * math.cos(turn) / ASPECT, y + out * math.sin(turn), long * math.cos(turn * 1.7), long * math.sin(turn * 1.7)
            layer.shape([(cx - dx / ASPECT, cy - dy), (cx - dy * 0.3 / ASPECT, cy + dx * 0.3), (cx + dx / ASPECT, cy + dy),
                         (cx + dy * 0.3 / ASPECT, cy - dx * 0.3)], effect["colour"], 235)
        return layer, 1
    if effect["shape"] == "shade":
        if "path" in effect:
            wide, high = picture_size(effect["path"])
            tall, turn = big * high / wide * effect.get("flat", 1), math.radians(effect.get("turn", 0))
            # as fine as the picture itself, or a slanting edge gets steps; but the shadow right at a camera's feet is bigger than any file can be
            fine = min(FINEST, max(FINE, math.ceil(max(tall, big) * size[1])))

            def thrown(over, squash=1):
                for row, runs in enumerate(outline(effect["path"], fine=fine)):
                    for a, b in runs:
                        square = [((p - 0.5) * big, ((row + q) / fine - 0.5) * tall) for p, q in ((a, 0), (b, 0), (b, 1.1), (a, 1.1))]
                        over.shape([(x + (dx * math.cos(turn) - dy * math.sin(turn)) / ASPECT,
                                     y + squash * (dx * math.sin(turn) + dy * math.cos(turn)))
                                    for dx, dy in square], "#000000", 165)

            thrown(layer)
        else:
            layer.oval(x, y, big / ASPECT, big * effect.get("flat", 0.35), "#000000", 120)
        if "on" in effect:
            cast_on(layer, effect["on"], place, view, people)
            if "path" in effect and str(effect["at"]) in place["spots"] and not any(spot(place, effect["at"])[2:]) and all(
                    n not in effect["on"] for n in (t.get("name") for t in place.get("things", []))):
                ground = Layer(size, "#000000")  # whoever stands in it stands on ground that it lies on too, seen as flat as the ground is
                thrown(ground, min(1, max(0.05, view["at"][2] / seen_from(view, spot(place, effect["at"]))[1])))
                layer.data[3::4] = bytes(max(a, b * 2 // 3) for a, b in zip(layer.data[3::4], ground.data[3::4]))
        return layer, 1 if "path" in effect else 3 if "on" in effect else 14
    if str(effect["at"]).endswith(".face"):  # a light that comes out of a face doesn't hide it
        for k in range(8):
            layer.oval(x, y, big * (1 - k / 8) / ASPECT, big * (1 - k / 8), effect["colour"], 15)
        return layer, 10
    for k in range(8):
        layer.oval(x, y, big * (1 - k / 8) / ASPECT, big * (1 - k / 8), effect["colour"] if k < 5 else "#ffffff", 40 + 26 * k)
    return layer, 10


def shows(effect, place, view, people, across=(0, 1)):
    """How much of the picture an effect covers, as a share of it, or of a part of it, from here to there `across`."""
    wide, high = small(320)
    alpha, (first, last) = drawn_effect(effect, place, view, people, size=(wide, high))[0].data[3::4], (round(at * wide) for at in across)
    return 1 - sum(alpha.count(0, row * wide + first, row * wide + last) for row in range(high)) / (high * (last - first))


def seen_effects(drawn, place, view, people):
    """What some `effects` of a beat are called, those that can be seen in the picture."""
    return list(dict.fromkeys(e["what"] for e in drawn if shows(e, place, view, people) > SPECK))


def opened(view, place, beat, size=None):
    """The doors that stand open in this beat ("state": {"door": "open"}, for the door with that "id"), as dark holes."""
    layer = Layer(size)
    for thing in place.get("things", []):
        if thing["kind"] == "door" and beat.get("state", {}).get(thing.get("id")) == "open":
            layer.shape(solid(view, faces(thing)[0][0]) or [(0, 0)], "#1a120d", 245)
    return layer, 1


def shadows(show, place, view, people, size=None):
    """The shadows on the ground of everyone who stands on it, and how soft their edges are. Everyone is a board that faces the camera."""
    layer, head, sun = Layer(size), math.radians(view["heading"]), sun_over(place, view)
    turn, slope = math.radians(sun["from"]), math.tan(math.radians(max(1, sun["up"])))
    for f in people:
        if not f["file"] or not f["ground"] or f["shines"]:
            continue
        (x, y, *_), (u, v), broad, tall = f["ground"]

        def falls(across, down):
            side, far = (across - u) * broad, max(0, v - down) * tall / slope
            return [x + side * math.cos(head) - far * math.sin(turn), y - side * math.sin(head) - far * math.cos(turn)]
        for row, runs in enumerate(outline(f["path"], f["turned"])):
            for a, b in runs:
                flat = solid(view, [falls(p, (row + q) / ROWS) for p, q in ((a, 0), (b, 0), (b, 1), (a, 1))])
                if flat:
                    layer.shape(flat, "#000000", 95)
    return layer, 4


def outline(path, turned=False, fine=ROWS):
    """Where a cut-out is solid: for each of its rows, from the top, the stretches of it, [(from, to)] in shares of its width."""
    rows = measured_outline(str(path), Path(path).stat().st_mtime, fine)
    return [[(1 - b, 1 - a) for a, b in runs] for runs in rows] if turned else rows


@functools.lru_cache(maxsize=None)
def measured_outline(path, _changed, fine):
    smooth = "" if fine <= FINE else ",format=gray,gblur=sigma=3"  # made larger, a slanting edge comes out as a flight of stairs
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={fine}:{fine}:flags=area,format=rgba,alphaextract{smooth}",
                          "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    if run.returncode:
        raise Refused(f"can't read the picture {path}")
    rows = []
    for row in range(fine):
        solid_here = {k for k in range(fine) if run.stdout[row * fine + k] > 127}
        first, last = (sorted(k for k in solid_here if k + step not in solid_here) for step in (-1, 1))
        rows.append([(a / fine, (b + 1) / fine) for a, b in zip(first, last)])
    return rows


def relit(n, path, tall, turn, keep=SHADED, glows=None, dark=False, stands=False):
    """What an ffmpeg chain needs to put a cut-out, lit from the front, between the camera and the sun: its front keeps so much of
    its colour, and the light falls on it from above and from the sun's side, on the colours that are there: strongest at the outline, gone
    a little further in, and none where the sun can't reach, or it would be a line drawn round them. It is thin where a leg or a beak is.
    A `dark` shape has the sun right behind it, and a thin bright edge all round, but for the feet it `stands` on: with a line of light under
    them it floats. What glows is as bright as ever. All this is done at the size it has in its file, before it is made as tall as it will be:
    an edge of two points can't be rounded. `n` keeps its labels its own."""
    least, most, usual = (2, 5, 0.009) if dark else RIM
    reach, sheen = min(most, max(least, usual * tall)) * picture_size(path)[1] / tall, 0.95 if dark else SHEEN

    def within(share, outline):  # what the light of that share of its reach leaves in the shade: the outline, moved away from the sun
        if dark:
            return f";[{outline}{n}]gblur=sigma={share * reach / 2:.2f},lut=c0='clip((val-155)*2.7,0,255)'"
        aside, down = round(share * reach * min(1, abs(turn) / 20)), round(share * reach)
        here, there = (aside, 0) if turn > 0 else (0, aside)
        return (f";[{outline}{n}]crop=iw-{aside}:ih-{down}:{here}:0,pad=iw+{aside}:ih+{down}:{there}:{down},gblur=sigma={share * reach:.2f},"
                "lut=c0='clip((val-38)*1.25,0,255)'")

    shine = ":".join(f"{c}='clip(255-(255-min(255,val*{SHINE}))*{1 - sheen * own / 255:.3f},0,255)'" for c, own in zip("rgb", rgb(GOLD)))
    eyes = f";[d{n}]colorkey=0x{glows[1:]}:0.2:0.1,lutrgb=a=negval[e{n}];[h{n}][e{n}]overlay=format=auto" if glows else ""
    thin, narrow = (1 / 3, 0.6) if dark else (1 / 4, 1.2)
    # shrunk and grown again, whatever was thin is gone: only there does the thin light count
    reached = (f"split=4[m{n}][s{n}][q{n}][r{n}]" + within(1, "s") + f"[t{n}]" + within(thin, "q") + f"[z{n}]"
               f";[r{n}]gblur=sigma={narrow * reach:.2f},lut=c0='clip((val-205)*8,0,255)',gblur=sigma={narrow * reach:.2f},"
               f"lut=c0='clip((110-val)*2.6,0,255)'[y{n}];[z{n}][y{n}]blend=all_mode=darken[k{n}];[t{n}][k{n}]blend=all_mode=lighten")
    if dark and stands:
        steps = ((FADES[0] + k * (FADES[1] - FADES[0]) / 11, 0.25 if k < 11 else 1) for k in range(12))
        reached += ",format=gray" + "".join(f",drawbox=y=ih*{down:.4f}:h=ih:w=iw:color=white@{share}:t=fill" for down, share in steps)
    return (f",split={4 if glows else 3}[a{n}][b{n}][c{n}]" + (f"[d{n}]" if glows else "")
            + f";[a{n}]alphaextract,format=gray,{reached},format=gray,format=gbrp[i{n}]"  # grey up to here, or `lut` would change one colour of three
            f";[b{n}]lutrgb=r=val*{keep}:g=val*{keep}:b=val*{keep},format=gbrp[f{n}];[c{n}]lutrgb={shine},format=gbrp[o{n}]"
            f";[o{n}][f{n}][i{n}]maskedmerge[g{n}];[g{n}][m{n}]alphamerge" + (f"[h{n}]" + eyes if glows else ""))


def compose(show, back, people, effects, out, size=None, under=(), sun=None):
    """Lay the people over the backdrop, the furthest first, then the effects, and save the picture. `under` are layers that
    lie on the ground, and `sun` is where it stands for this camera (`light`). A picture `back` comes with its part, and with how much
    less of its width than of its height is seen, if it has another shape."""
    wide, high = size = size or SIZE
    with tempfile.TemporaryDirectory() as tmp:
        inputs, graph = [], []

        def raw(layer):
            path = Path(tmp) / f"{len(inputs)}.raw"
            path.write_bytes(layer.data)
            inputs.append(["-f", "rawvideo", "-pix_fmt", "rgba", "-s", "{}x{}".format(*layer.size), "-i", str(path)])
            return len(inputs) - 1

        if isinstance(back, Layer):
            graph.append(f"[{raw(back)}:v]format=rgb24[p0]")
        else:
            path, (left, top, share), narrow = (*back, 1)[:3]
            inputs.append(["-i", str(path)])
            graph.append(f"[0:v]crop=iw*{share * narrow:.5f}:ih*{share:.5f}:iw*{left:.5f}:ih*{top:.5f},"
                         f"scale={wide}:{high}:flags=lanczos,setsar=1,format=rgb24[p0]")
        feet = Layer(size)
        for x, y, broad, deep in (f["stands"] for f in people if f["file"] and f["stands"]):
            feet.oval(x, y, broad / ASPECT, deep, "#000000", 90)
        layers = [(f"[{raw(layer)}:v]gblur=sigma={soft}", 0, 0) for layer, soft in (*under, (feet, 5))]
        everyone = [f for f in people if f["file"]]
        for f, front in [(f, None) for f in everyone] + [(f, f["front"]) for f in everyone if f.get("front")]:
            left, top, broad, tall = f["box"]
            across, down = max(1, round(broad * wide)), max(1, round(tall * high))
            inputs.append(["-i", str(Path(show) / f["file"])])
            n = len(inputs) - 1
            chain = f"[{n}:v]format=rgba" + (",hflip" if f["turned"] else "")
            if f.get("grey"):
                chain += ",lutrgb=r=128:g=128:b=128"
            elif not f.get("shines") and (f.get("dark") or sun and abs(sun["turn"]) < BEHIND):
                dark = bool(f.get("dark"))
                keeps = f.get("keeps", DIM if f.get("dim") else DARK if dark else SHADED)
                chain += relit(n, Path(show) / f["file"], down, sun["turn"] if sun else 0, keeps, f.get("glows"), dark, bool(f["stands"]))
            chain += f",scale={across}:{down}"
            if front:  # a part of them drawn once more, in front of whoever they hold
                part = Layer((across, down))
                part.shape(front, "#ffffff")
                k = len(inputs)
                raw(part)
                chain += (f",split[u{k}][v{k}];[v{k}]alphaextract[w{k}];[{k}:v]alphaextract[x{k}];[w{k}][x{k}]blend=all_mode=darken[y{k}]"
                          f";[u{k}][y{k}]alphamerge")
            layers.append((chain, round(left * wide), round(top * high)))
        layers += [(f"[{raw(layer)}:v]gblur=sigma={soft}", 0, 0) for layer, soft in effects]
        for k, (chain, x, y) in enumerate(layers):
            graph.append(f"{chain}[l{k}]")
            graph.append(f"[p{k}][l{k}]overlay={x}:{y}:format=auto[p{k + 1}]")
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        run = subprocess.run(["ffmpeg", "-v", "error", "-y", *[a for i in inputs for a in i], "-filter_complex", ";".join(graph),
                              "-map", f"[p{len(layers)}]", "-frames:v", "1", "-update", "1", "-q:v", "3", str(out)],
                             capture_output=True, text=True)
    if run.returncode:
        raise Refused("ffmpeg failed: " + run.stderr[-600:])


def rough(show, lay, plan, frame, out, size=None):
    """Draw one of the plan's pictures roughly, everyone at their true size."""
    shape(plan)
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    place = lay["places"][beat["place"]]
    view, people = camera(place, frame["camera"]), figures(show, lay, plan, frame)
    back = (Path(show) / view["picture"], view["part"], view.get("narrow", 1)) if view["picture"] else backdrop(view, place, size)
    sun, under = light(place, view), [opened(view, place, beat, size)]
    behind, before = ([drawn_effect(e, place, view, people, size) for e in effects(show, lay, beat, frame["bare"]) if bool(e.get("behind")) == lies]
                      for lies in (True, False))
    compose(show, back, people, before, out, size, under + ([shadows(show, place, view, people, size)] if sun else []) + behind, sun)


def alone(show, lay, plan, frame, who, out, size=None):
    """Draw one person of a picture and nothing else, but for the grey shapes of the others, which may cover a part of
    them: what can be seen of them there, in the colours of their sheet, inside the bright edge that a low sun gives them.
    Someone who is "with" another is drawn together with them."""
    shape(plan)
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    drawn, place = beat["who"][who].get("with", who), lay["places"][beat["place"]]
    grey = Layer(size)
    grey.shape([(0, 0), (1, 0), (1, 1), (0, 1)], "#808080")
    compose(show, grey, [{**f, "stands": None, "dark": False, "keeps": 1, "grey": f["who"] != drawn} for f in figures(show, lay, plan, frame)],
            [], out, size, sun=light(place, camera(place, frame["camera"])))


def lineup(show, lay, out, only=None, size=WIDE):
    """Everyone side by side beside the landmark, at their true sizes. Returns [(who, left, wide, tall)] in shares of the
    picture, the landmark last as (None, ...). It is wide, whatever shape the film has: a row is."""
    row, aspect = [], size[0] / size[1]
    for who, man in sorted(lay["people"].items(), key=lambda p: p[1]["tall"]):
        if only is None or who in only:
            pose = man["poses"]["stand"]
            (wide, high), tall = picture_size(Path(show) / pose["file"]), man["tall"] * pose.get("tall", 1)
            row.append((who, tall * wide / high, tall, pose["file"]))
    mark = lay["landmark"]
    wide, high = picture_size(Path(show) / mark["file"])
    row.insert(0, (None, mark["tall"] * wide / high, mark["tall"], mark["file"]))
    gap = 0.12 * sorted(t for _, _, t, _ in row)[len(row) // 2]
    per = min(0.88 / max(t for _, _, t, _ in row), 0.94 * aspect / (sum(w for _, w, _, _ in row) + gap * (len(row) - 1)))
    back, x = Layer(size), (1 - per * (sum(w for _, w, _, _ in row) + gap * (len(row) - 1)) / aspect) / 2
    back.shape([(0, 0), (1, 0), (1, 1), (0, 1)], "#e6e4df")
    back.shape([(0, 0.93), (1, 0.93), (1, 1), (0, 1)], "#cfc8bb")
    for metre in range(1, math.ceil(0.93 / per)):
        back.shape([(0, 0.93 - metre * per), (1, 0.93 - metre * per), (1, 0.93 - metre * per + 0.002), (0, 0.93 - metre * per + 0.002)],
                   "#c9c5bc")
    people, placed = [], []
    for who, broad, tall, file in row:
        people.append({"box": (x, 0.93 - tall * per, broad * per / aspect, tall * per), "file": file, "turned": False, "stands": None})
        placed.append((who, x, broad * per / aspect, tall * per))
        x += (broad + gap) * per / aspect
    compose(show, back, people, [], out, size)
    return placed


def cut(picture, box, out, holes=()):
    """Cut a pose out of a sheet with a plain background: whatever looks like the background and touches the edge goes, and so
    does what lies round the points in `holes` (between two legs, say)."""
    left, top, right, bottom = box
    wide, high = right - left, bottom - top
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(picture), "-vf", f"format=rgb24,crop={wide}:{high}:{left}:{top}", "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    if run.returncode or len(run.stdout) != wide * high * 3:
        raise Refused(f"can't cut {box} out of {picture}: {run.stderr.decode()[-200:]}")
    edge = [run.stdout[(y * wide + x) * 3:][:3] for y in range(high) for x in (0, wide - 1)]
    plain = [sorted(p[k] for p in edge)[len(edge) // 2] for k in range(3)]
    keyed = subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{wide}x{high}", "-i", "-", "-vf",
                            "format=rgba,colorkey=0x{:02x}{:02x}{:02x}:0.09:0.05".format(*plain), "-f", "rawvideo",
                            "-pix_fmt", "rgba", "-"], input=run.stdout, capture_output=True).stdout
    data, alpha = bytearray(keyed), keyed[3::4]
    outside, todo = bytearray(wide * high), [y * wide + x for y in range(high) for x in (0, wide - 1)]
    todo += [y * wide + x for y in (0, high - 1) for x in range(wide)] + [(y - top) * wide + x - left for x, y in holes]
    while todo:
        at = todo.pop()
        if outside[at] or alpha[at] > 200:
            continue
        outside[at] = 1
        x, y = at % wide, at // wide
        todo += [at + step for step, ok in ((-1, x), (1, x < wide - 1), (-wide, y), (wide, y < high - 1)) if ok]
    for at in range(wide * high):
        if not outside[at]:
            data[at * 4 + 3] = 255
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{wide}x{high}", "-i", "-",
                    "-frames:v", "1", *(["-c:v", "libwebp"] if str(out).endswith(".webp") else []),  # or it makes an animation of it
                    "-quality", "90", str(out)], input=bytes(data), check=True)
