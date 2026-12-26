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
from images import Refused  # noqa: E402

ASPECT, SIZE = 16 / 9, (1280, 720)
NEAR = 0.3  # metres in front of the camera from which something can be seen
WAYS = "left", "right", "us", "away"
PUFF = ((0, 0, 0.9, 110), (-0.35, -0.12, 0.6, 120), (0.3, -0.2, 0.65, 120), (0.1, 0.3, 0.6, 130), (-0.25, 0.28, 0.5, 130),
        (0.42, 0.16, 0.45, 110), (0, -0.38, 0.5, 100))
COLOURS = {"house": "#b98f63", "door": "#6b4a2e", "tree": "#4f6b35", "flat": "#a9c7cf", "box": "#a59a86",
           "ground": "#b08d62", "sky": "#bcd3e2", "haze": "#f3dfb8", "roof": "#a88a50", "trunk": "#6e553c"}


def camera(place, name):
    """A camera, with a crop worked out: where it stands, its lens, its horizon and middle, and its part of the picture."""
    cam = place["cameras"][name]
    if "crop" not in cam:
        return {"middle": 0.5, "picture": None, "part": (0, 0, 1), **cam, "from": name}
    base, zoom, (u, v) = camera(place, cam["crop"]), cam["zoom"], cam["centre"]
    left, top, share = base["part"]
    return {**base, "lens": base["lens"] * zoom, "horizon": 0.5 + (base["horizon"] - v) * zoom,
            "middle": 0.5 + (base["middle"] - u) * zoom,
            "part": (left + (u - 0.5 / zoom) * share, top + (v - 0.5 / zoom) * share, share / zoom)}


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


def spot(place, at):
    return list(place["spots"][at] if isinstance(at, str) else at)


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
    seen = seen_from(view, spot(place, now["at"]))
    if seen[1] < NEAR:
        return None
    x, y, per = in_picture(view, seen)
    man = lay["people"][who]
    pose = man["poses"][poses.get(who) or now.get("pose", "stand")]
    wide, high = picture_size(Path(show) / pose["file"])
    tall = man["tall"] * pose.get("tall", 1) * now.get("grown", 1) * per
    broad = tall * wide / high / ASPECT
    turned = facing(place, beat, who, view) in ("left", "right") and pose.get("looks", "right") in ("left", "right") \
        and facing(place, beat, who, view) != pose.get("looks", "right")
    u, v = pose.get("foot", [0.5, 1])
    flip = (lambda at: [1 - at[0], at[1]]) if turned else (lambda at: at)
    left, top = x - flip([u, v])[0] * broad, y - v * tall
    return {"who": who, "box": (left, top, broad, tall), "away": seen[1], "per": per, "file": pose["file"], "turned": turned,
            "stands": None if pose.get("flies") else (x, y, 0.45 * man["tall"] * per),
            "points": {k: (left + flip(p)[0] * broad, top + p[1] * tall) for k, p in pose.get("points", {}).items()}}


def figures(show, lay, plan, frame):
    """Everyone in one of the plan's pictures, the furthest first."""
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    place = lay["places"][beat["place"]]
    view = camera(place, frame["camera"])
    found = [figure(show, lay, place, view, beat, who, frame.get("poses") or {}) for who in beat["who"]]
    return sorted([f for f in found if f], key=lambda f: -f["away"])


def inside(box):
    """How much of a box is in the picture, as a share of the box or of the picture, whichever is the smaller."""
    left, top, wide, tall = box
    across = max(0, min(1, left + wide) - max(0, left))
    down = max(0, min(1, top + tall) - max(0, top))
    return across * down / max(min(wide * tall, 1), 1e-9)


# --- drawing -----------------------------------------------------------------------------------------------------

def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


class Layer:
    """A picture of flat shapes, see-through where nothing is drawn. Points are in shares of the picture."""

    def __init__(self, size=SIZE, colour="#000000"):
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


def faces(thing):
    """The flat faces of a thing: (points, colour, how light)."""
    colour, kind = thing.get("colour", COLOURS[thing["kind"]]), thing["kind"]
    up = (lambda p, z: [*p, z])
    if kind == "flat":
        return [([up(p, 0) for p in thing["shape"]], colour, 1)]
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


def backdrop(view, place, size=SIZE):
    """The place in plain shapes, for a camera that has no picture of it."""
    layer, line = Layer(size), view["horizon"]
    colours = {k: rgb(place.get("colours", {}).get(k, COLOURS[k])) for k in ("sky", "haze", "ground")}
    for row in range(size[1]):
        y = row / size[1]
        k = max(0, min(1, (line - y) / 0.6))
        paint = tuple(round(h + (s - h) * k) for h, s in zip(colours["haze"], colours["sky"])) if y < line else tuple(
            round(c * (1.12 - 0.2 * min(1, (y - line) / 0.6))) for c in colours["ground"])
        layer.data[row * size[0] * 4:(row + 1) * size[0] * 4] = bytes((*paint, 255)) * size[0]
    if "sun" in place:
        turn, up = math.radians(place["sun"]["from"]), math.radians(place["sun"]["up"])
        seen = seen_from(view, [view["at"][0] + 900 * math.sin(turn), view["at"][1] + 900 * math.cos(turn),
                                view["at"][2] + 900 * math.tan(up)])
        if seen[1] > 0:
            x, y, _ = in_picture(view, seen)
            layer.oval(x, y, 0.05, 0.05 * ASPECT, "#fff6d8")
    drawn = []
    for thing in place.get("things", []):
        if thing["kind"] == "tree":
            seen = seen_from(view, thing["at"])
            if seen[1] < NEAR:
                continue
            x, y, per = in_picture(view, seen)
            tall, crown, trunk = (thing[k] * per for k in ("tall", "crown", "trunk"))
            drawn.append((seen[1], [("shape", [(x - trunk / 2 / ASPECT, y), (x + trunk / 2 / ASPECT, y),
                                               (x + trunk / 2 / ASPECT, y - tall * 0.6), (x - trunk / 2 / ASPECT, y - tall * 0.6)],
                                     rgb(COLOURS["trunk"])),
                                    ("oval", x, y - tall * 0.68, crown / ASPECT, tall * 0.64, rgb(thing.get("colour", COLOURS["tree"])))]))
            continue
        for points, colour, light in faces(thing):
            flat = solid(view, points)
            if flat:
                far = 1e6 if thing["kind"] == "flat" else sum(seen_from(view, p)[1] for p in points) / len(points)
                drawn.append((far - (0.5 if thing["kind"] == "door" else 0), [("shape", flat, shade(colour, light))]))
    for _, parts in sorted(drawn, key=lambda d: -d[0]):
        for what, *args in parts:
            getattr(layer, what)(*args)
    return layer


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


def drawn_effect(effect, place, view, people, size=SIZE):
    """One effect as a layer of its own, and how soft its edges are."""
    layer = Layer(size, effect["colour"] if effect["shape"] != "shade" else "#000000")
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
        for k in range(effect.get("many", 24)):  # small dark slivers, spread like the seeds of a sunflower
            turn, out, long = k * 2.4, big / 2 * math.sqrt((k + 0.5) / effect.get("many", 24)), 0.05 * big * (1 + k % 3 / 3)
            cx, cy, dx, dy = x + out * math.cos(turn) / ASPECT, y + out * math.sin(turn), long * math.cos(turn * 1.7), long * math.sin(turn * 1.7)
            layer.shape([(cx - dx / ASPECT, cy - dy), (cx - dy * 0.3 / ASPECT, cy + dx * 0.3), (cx + dx / ASPECT, cy + dy),
                         (cx + dy * 0.3 / ASPECT, cy - dx * 0.3)], effect["colour"], 235)
        return layer, 1
    if effect["shape"] == "shade":
        layer.oval(x, y, big / ASPECT, big * effect.get("flat", 0.35), "#000000", 120)
        return layer, 14
    for k in range(8):
        layer.oval(x, y, big * (1 - k / 8) / ASPECT, big * (1 - k / 8), effect["colour"] if k < 5 else "#ffffff", 40 + 26 * k)
    return layer, 10


def shows(effect, place, view, people):
    """How much of the picture an effect covers, as a share of it."""
    alpha = drawn_effect(effect, place, view, people, size=(320, 180))[0].data[3::4]
    return 1 - alpha.count(0) / len(alpha)


def opened(view, place, beat, size=SIZE):
    """The doors that stand open in this beat ("state": {"door": "open"}, for the door with that "id"), as dark holes."""
    layer = Layer(size)
    for thing in place.get("things", []):
        if thing["kind"] == "door" and beat.get("state", {}).get(thing.get("id")) == "open":
            layer.shape(solid(view, faces(thing)[0][0]) or [(0, 0)], "#1a120d", 245)
    return layer, 1


def compose(show, back, people, effects, out, size=SIZE, holes=None):
    """Lay the people over the backdrop, the furthest first, then the effects, and save the picture."""
    wide, high = size
    with tempfile.TemporaryDirectory() as tmp:
        inputs, graph = [], []

        def raw(layer):
            path = Path(tmp) / f"{len(inputs)}.raw"
            path.write_bytes(layer.data)
            inputs.append(["-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{wide}x{high}", "-i", str(path)])
            return len(inputs) - 1

        if isinstance(back, Layer):
            graph.append(f"[{raw(back)}:v]format=rgb24[p0]")
        else:
            path, (left, top, share) = back
            inputs.append(["-i", str(path)])
            graph.append(f"[0:v]crop=iw*{share:.5f}:ih*{share:.5f}:iw*{left:.5f}:ih*{top:.5f},"
                         f"scale={wide}:{high}:flags=lanczos,setsar=1,format=rgb24[p0]")
        under = Layer(size)
        for x, y, broad in (f["stands"] for f in people if f["file"] and f["stands"]):
            under.oval(x, y, broad / ASPECT, broad * 0.22, "#000000", 90)
        layers = [(f"[{raw(layer)}:v]gblur=sigma={soft}", 0, 0) for layer, soft in filter(None, (holes, (under, 5)))]
        for f in people:
            if not f["file"]:
                continue
            left, top, broad, tall = f["box"]
            inputs.append(["-i", str(Path(show) / f["file"])])
            layers.append((f"[{len(inputs) - 1}:v]format=rgba,scale={max(1, round(broad * wide))}:{max(1, round(tall * high))}"
                           + (",hflip" if f["turned"] else "") + (",lutrgb=r=128:g=128:b=128" if f.get("grey") else ""),
                           round(left * wide), round(top * high)))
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


def rough(show, lay, plan, frame, out, size=SIZE):
    """Draw one of the plan's pictures roughly, everyone at their true size."""
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    place = lay["places"][beat["place"]]
    view, people = camera(place, frame["camera"]), figures(show, lay, plan, frame)
    back = (Path(show) / view["picture"], view["part"]) if view["picture"] else backdrop(view, place, size)
    compose(show, back, people, [drawn_effect(e, place, view, people, size) for e in beat.get("effects", [])], out, size,
            opened(view, place, beat, size))


def alone(show, lay, plan, frame, who, out, size=SIZE):
    """Draw one person of a picture and nothing else, but for the grey shapes of the others, which may cover a part of
    them: what can be seen of them there. Someone who is "with" another is drawn together with them."""
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    drawn = beat["who"][who].get("with", who)
    grey = Layer(size)
    grey.shape([(0, 0), (1, 0), (1, 1), (0, 1)], "#808080")
    compose(show, grey, [{**f, "stands": None, "grey": f["who"] != drawn} for f in figures(show, lay, plan, frame)], [], out, size)


def lineup(show, lay, out, only=None, size=SIZE):
    """Everyone side by side beside the landmark, at their true sizes. Returns [(who, left, wide, tall)] in shares of the
    picture, the landmark last as (None, ...)."""
    row = []
    for who, man in sorted(lay["people"].items(), key=lambda p: p[1]["tall"]):
        if only is None or who in only:
            pose = man["poses"]["stand"]
            (wide, high), tall = picture_size(Path(show) / pose["file"]), man["tall"] * pose.get("tall", 1)
            row.append((who, tall * wide / high, tall, pose["file"]))
    mark = lay["landmark"]
    wide, high = picture_size(Path(show) / mark["file"])
    row.insert(0, (None, mark["tall"] * wide / high, mark["tall"], mark["file"]))
    gap = 0.12 * sorted(t for _, _, t, _ in row)[len(row) // 2]
    per = min(0.88 / max(t for _, _, t, _ in row), 0.94 * ASPECT / (sum(w for _, w, _, _ in row) + gap * (len(row) - 1)))
    back, x = Layer(size), (1 - per * (sum(w for _, w, _, _ in row) + gap * (len(row) - 1)) / ASPECT) / 2
    back.shape([(0, 0), (1, 0), (1, 1), (0, 1)], "#e6e4df")
    back.shape([(0, 0.93), (1, 0.93), (1, 1), (0, 1)], "#cfc8bb")
    for metre in range(1, math.ceil(0.93 / per)):
        back.shape([(0, 0.93 - metre * per), (1, 0.93 - metre * per), (1, 0.93 - metre * per + 0.002), (0, 0.93 - metre * per + 0.002)],
                   "#c9c5bc")
    people, placed = [], []
    for who, broad, tall, file in row:
        people.append({"box": (x, 0.93 - tall * per, broad * per / ASPECT, tall * per), "file": file, "turned": False, "stands": None})
        placed.append((who, x, broad * per / ASPECT, tall * per))
        x += (broad + gap) * per / ASPECT
    compose(show, back, people, [], out, size)
    return placed


def cut(picture, box, out):
    """Cut a pose out of a sheet with a plain background: whatever looks like the background and touches the edge goes."""
    left, top, right, bottom = box
    wide, high = right - left, bottom - top
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(picture), "-vf", f"crop={wide}:{high}:{left}:{top}", "-frames:v", "1",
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
    todo += [y * wide + x for y in (0, high - 1) for x in range(wide)]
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
