"""Draw someone who has no sheet yet out of plain shapes, so that a layout and a rough cut can be made before anything is paid for.

A pose in layout.json has the "file" of its cut-out, or, as long as there is no sheet to cut it from, a "stand_in":

    "stand":  {"stand_in": "beast", "looks": "left"},
    "strike": {"stand_in": {"wide": 1.6, "parts": [["oval", 0.45, 0.5, 0.6, 0.3], ["line", 0.08, [0.2, 0.5], [0.1, 0.95]],
                                                   ["shape", [0.8, 0.3], [0.95, 0.2], [0.9, 0.4], "#ff2a1e"]]}, "looks": "left"}

- "person", "beast" and "door" are drawn already. A person has the points "face" and "hand", a beast "face", "mouth" and "hoof". They are
  seen from the side; one that "looks" "us" shows both eyes, and one that looks "away" has no face;
- anything else is a list of "parts", as wide as it is said to be ("wide", in times its height), the first ones behind the others. All its
  points are shares of its picture, like the "points" of a pose: ["oval", across, down, how wide, how tall], ["line", how thick, a point,
  a point, ...] (the thickness is a share of its height) and ["shape", a point, a point, a point, ...]. A colour at the end is its own.

It is drawn in the person's "colour". Whatever stands in for a painting must look like it at a glance: nobody should judge a face by it.
Nothing is painted from a stand-in: tools/keyframes.py asks for the cut-out first. The pictures lie in the computer's own folder for
temporary files, never in the show's.

What waits to be painted when a layout is approved is written into the approval: the poses that are stand-ins, the cameras of a place that
have no picture of it yet, and the faces whose sheet isn't made. All that can be put in later without having the layout approved again.
"""

import functools
import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path

import beats

TALL = 600  # points
EYE, BACK = "#1c1a1f", 0.72  # the colour of an eye, and how light an arm or a leg on the far side is
WIDE = {"person": 0.5, "beast": 1.5, "door": 0.55}
POINTS = {"person": {"face": [0.6, 0.1], "hand": [0.95, 0.4]}, "beast": {"face": [0.88, 0.16], "mouth": [0.97, 0.21], "hoof": [0.72, 0.97]},
          "door": {}}


def shapes(kind, looks):
    """The parts of a drawing that is there already."""
    if kind == "door":
        return [["shape", [0, 0], [1, 0], [1, 1], [0, 1]], ["shape", [0.1, 0.06], [0.9, 0.06], [0.9, 1], [0.1, 1], BACK],
                ["oval", 0.8, 0.52, 0.1, 0.05, EYE]]
    side, us = looks in ("left", "right"), looks == "us"
    if kind == "person":
        face = [["shape", [0.76, 0.08], [0.88, 0.13], [0.74, 0.15]], ["oval", 0.68, 0.09, 0.07, 0.035, EYE]] if side else [
            ["oval", x, 0.1, 0.07, 0.035, EYE] for x in (0.44, 0.62)] if us else []
        return [["line", 0.06, [0.42, 0.27], [0.22, 0.4], [0.3, 0.52], BACK], ["line", 0.08, [0.45, 0.58], [0.36, 0.96], BACK],
                ["oval", 0.4, 0.975, 0.24, 0.05, BACK], ["shape", [0.33, 0.21], [0.72, 0.21], [0.7, 0.62], [0.37, 0.62]],
                ["line", 0.08, [0.6, 0.58], [0.64, 0.96]], ["oval", 0.69, 0.975, 0.24, 0.05], ["oval", 0.54, 0.1, 0.46, 0.2], *face,
                ["line", 0.06, [0.6, 0.27], [0.76, 0.42], [0.95, 0.4]]]
    face = [["oval", 0.89, 0.13, 0.026, 0.04, EYE]] if side else [["oval", x, 0.13, 0.026, 0.04, EYE] for x in (0.84, 0.91)] if us else []
    return [["line", 0.08, [0.3, 0.5], [0.33, 0.97], BACK], ["line", 0.08, [0.62, 0.5], [0.59, 0.97], BACK],
            ["line", 0.04, [0.14, 0.36], [0.05, 0.32], [0.03, 0.56]], ["oval", 0.43, 0.44, 0.64, 0.36], ["line", 0.09, [0.2, 0.48], [0.18, 0.97]], ["line", 0.09, [0.7, 0.48], [0.72, 0.97]],
            ["line", 0.18, [0.68, 0.36], [0.83, 0.19]], ["shape", [0.79, 0.12], [0.77, 0], [0.85, 0.08]], ["oval", 0.87, 0.16, 0.18, 0.2],
            ["oval", 0.945, 0.2, 0.1, 0.13], *face]


def drawn(spec, looks, colour):
    """The file of a stand-in, drawn if it isn't there yet."""
    return _drawn(json.dumps([spec, looks, colour], sort_keys=True))


@functools.lru_cache(maxsize=None)
def _drawn(text):
    import view  # here, because it needs the tools that need this one
    spec, looks, colour = json.loads(text)
    known = isinstance(spec, str)
    if known and spec not in WIDE or not known and not (spec.get("wide") and spec.get("parts")):
        raise ValueError(f"a stand-in is one of {', '.join(WIDE)}, or has its 'wide' and its 'parts', not {json.dumps(spec)}")
    folder = Path(tempfile.gettempdir()) / "storywright-stand-ins"
    out = folder / f"{hashlib.sha256((text + Path(__file__).read_text(encoding='utf-8')).encode()).hexdigest()[:16]}.png"
    if out.is_file():
        return str(out)
    wide = WIDE[spec] if known else spec["wide"]
    size = round(TALL * wide), TALL
    layer = view.Layer(size, colour)
    for what, *rest in shapes(spec, looks) if known else spec["parts"]:
        tint = rest.pop() if isinstance(rest[-1], str) or known and rest[-1] == BACK else colour
        paint = view.shade(colour, tint) if isinstance(tint, float) else tint
        if what == "oval":
            layer.oval(*rest, paint)
        elif what == "shape":
            layer.shape(rest, paint)
        else:
            thick, points = rest[0], rest[1:]
            for a, b in zip(points, points[1:]):
                dx, dy = (b[0] - a[0]) * wide, b[1] - a[1]
                long = math.hypot(dx, dy) or 1
                nx, ny = -dy / long * thick / 2 / wide, dx / long * thick / 2
                layer.shape([(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)], paint)
            for x, y in points:
                layer.oval(x, y, thick / wide, thick, paint)
    folder.mkdir(exist_ok=True)
    part = out.with_suffix(f".{id(layer)}.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "{}x{}".format(*size), "-i", "-", "-frames:v", "1",
                    "-update", "1", str(part)], input=bytes(layer.data), check=True)
    part.replace(out)
    return str(out)


def waits(thing):
    """Is a pose, or the landmark, still a stand-in?"""
    return "stand_in" in thing and "file" not in thing


def put_in(lay):
    """A layout with a drawing in the place of every cut-out that it doesn't have yet, marked "waits"."""
    def ready(thing, colour):
        spec, looks = thing["stand_in"], thing.get("looks", "right")
        points = {}
        if isinstance(spec, str):  # those that are there already look right, whichever way the painting will
            points, looks = POINTS.get(spec, {}), "right" if looks == "left" else looks
        return {**thing, "looks": looks, "file": drawn(spec, looks, colour), "waits": True, "points": {**points, **thing.get("points", {})}}
    out = dict(lay)
    if waits(lay.get("landmark", {})):
        out["landmark"] = ready(lay["landmark"], "#6b4a2e")
    out["people"] = {who: {**man, "poses": {name: ready(pose, man.get("colour", "#8a8a8a")) if waits(pose) else pose
                                             for name, pose in man.get("poses", {}).items()}} for who, man in lay.get("people", {}).items()}
    return out


def waiting(show, lay, plan, cast):
    """What a layout, as it is written, has no painting of yet: {"poses": [[who, pose]], "cameras": [[place, camera]], "faces": [[who, face]],
    "landmark": True}, without what isn't missing. Of the faces, only those that the beats show: the others are there for other episodes."""
    shown = beats.faces(plan)
    out = {"poses": [[who, name] for who, man in lay["people"].items() for name, pose in man["poses"].items() if waits(pose)],
           "cameras": [[name, one] for name, place in lay["places"].items() for one, how in place["cameras"].items()
                       if "crop" not in how and not how.get("picture")],
           "faces": [[who, face] for who in lay["people"] for face, sheet in cast.get(who, {}).get("expressions", {}).items()
                     if (who, face) in shown and not (Path(show) / sheet).is_file()], "landmark": waits(lay["landmark"])}
    return {what: some for what, some in out.items() if some}


def without(lay, faces, waited):
    """(a layout, everyone's faces) but for what waited to be painted: what an approval holds, whatever is put in later."""
    if not waited:
        return lay, faces
    poses, cameras, some = ({tuple(one) for one in waited.get(what, [])} for what in ("poses", "cameras", "faces"))
    people = {who: {**man, "poses": {name: None if (who, name) in poses else pose for name, pose in man["poses"].items()}}
              for who, man in lay["people"].items()}
    places = {name: {k: v for k, v in place.items() if k != "pictures" or not any(at == name for at, _ in cameras)}
              | {"cameras": {one: {k: v for k, v in how.items() if k != "picture" or (name, one) not in cameras}
                             for one, how in place["cameras"].items()}} for name, place in lay["places"].items()}
    mark = {k: v for k, v in lay["landmark"].items() if k not in ("file", "stand_in")} if waited.get("landmark") else lay["landmark"]
    return {**lay, "people": people, "places": places, "landmark": mark}, {
        who: known and {face: None if (who, face) in some else sheet for face, sheet in known.items()} for who, known in faces.items()}
