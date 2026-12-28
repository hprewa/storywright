"""A small episode made in stages, for the tests: a hero, a child and a giant in a yard, in three shots and four beats.

Its pictures are drawn here, in a temporary folder, out of flat shapes, and its clips are made of them by ffmpeg, so the
repo holds no media. `show(self)` gives a test its own copy to break; `picked(...)` adds keyframes that are right, `film(...)`
a take that is right, and each has ways to go wrong. `rough(...)` is a rough cut of it that nobody would want to watch.
"""

import copy
import functools
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import beats  # noqa: E402
import budget  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import roughcut  # noqa: E402
import view  # noqa: E402

budget.PRICES = ROOT / "tests" / "prices.json"  # fixed, so refreshing a price can't change what the tests show

STYLE = "Flat cartoon, no text, no dialogue."
CAST = [
    {"id": "hero", "name": "Hero", "sheet": "cast/hero.png", "look": "a small blue boy in a yellow skirt",
     "key": [{"hue": [200, 230], "saturation": [0.4, 1], "value": [0.3, 1]}, {"hue": [48, 60], "saturation": [0.6, 1], "value": [0.6, 1]}],
     "expressions": {"calm": "cast/faces/hero_calm.png", "scared": "cast/faces/hero_scared.png"}},
    {"id": "child", "name": "Child", "sheet": "cast/child.png", "look": "a child in a pink coat",
     "key": {"hue": [300, 348], "saturation": [0.4, 1], "value": [0.4, 1]},  # towards red: the low sun's edge makes a thin leg warmer
     "expressions": {"scared": "cast/faces/child_scared.png"}},
    {"id": "giant", "name": "Giant", "sheet": "cast/giant.png", "look": "a purple giant with red eyes",
     "key": {"hue": [255, 285], "saturation": [0.25, 1], "value": [0.2, 1]},
     "marks": {"red eyes": {"hue": [350, 370], "saturation": [0.8, 1], "value": [0.8, 1]}},
     "expressions": {"angry": "cast/faces/giant_angry.png", "shocked": "cast/faces/giant_shocked.png"}}]
LAYOUT = {
    "landmark": {"name": "the door", "tall": 1.8, "file": "cast/door.png"},
    "people": {
        "hero": {"name": "the hero", "called": "the small blue boy", "tall": 1.2, "colour": "#2f7fd0", "poses": {
            "stand": {"file": "cast/hero.png", "looks": "right"}, "crouch": {"file": "cast/hero_crouch.png", "looks": "right", "tall": 0.6}}},
        "child": {"name": "the child", "tall": 1.0, "colour": "#d04f9a", "poses": {"stand": {"file": "cast/child.png", "looks": "right"}}},
        "giant": {"name": "the giant", "tall": 6.0, "colour": "#6b45a0", "glows": "#ff1414", "poses": {
            "stand": {"file": "cast/giant.png", "looks": "left", "points": {"hand": [0.1, 0.55]}},
            "bend": {"file": "cast/giant_bend.png", "looks": "left", "tall": 0.75, "points": {"hand": [0.04, 0.92]}}}}},
    "places": {"yard": {
        "name": "the yard", "sun": {"from": 20, "up": 8}, "pictures": ["cast/yard.jpg"],
        "things": [{"kind": "house", "name": "the house", "base": [[-4, 9], [-3, 13], [-8, 14], [-9, 10]], "wall": 2.4, "ridge": 4},
                   {"kind": "door", "id": "door", "from": [-3.8, 10], "to": [-3.5, 11], "tall": 1.8},
                   {"kind": "tree", "name": "the tree", "at": [-1, 20], "trunk": 0.8, "tall": 6, "crown": 5},
                   {"kind": "flat", "name": "the pond", "shape": [[3, 20], [12, 18], [20, 40], [4, 40]], "colour": "#a9c7cf"}],
        "spots": {"by the door": [-2.4, 10], "on the path": [-1.2, 10], "in the doorway": [-3.3, 9.9], "by the gate": [2.6, 11],
                  "in front of the gate": [-0.25, 10.4]},
        "cameras": {"main": {"at": [0, 0, 1.4], "heading": 0, "lens": 1.3, "horizon": 0.66, "picture": "cast/yard.jpg"},
                    "close": {"crop": "main", "zoom": 1.5, "centre": [0.42, 0.62]},
                    "low": {"at": [-1.2, 3, 0.6], "heading": 6, "lens": 1.1, "horizon": 0.72}}}}}


def who(**people):
    """The people of a beat, each written as "spot, faces, pose, face"."""
    out = {}
    for name, says in people.items():
        if isinstance(says, dict):
            out[name] = says
            continue
        at, faces, pose, face = says.split(", ")
        out[name] = {"at": at, "faces": faces, "pose": pose, "face": face}
    return out


INSIDE = {"hidden": "inside the house", "shown": "b2"}
BEATS = [
    {"id": "b1", "what": "The giant comes through the gate, and the hero sees it.", "state": {"door": "open"},
     "who": who(hero="by the door, right, stand, calm", child="on the path, right, stand, scared", giant="by the gate, left, stand, angry")},
    {"id": "b2", "what": "The child is in the doorway. The giant's hand is on the hero.", "state": {"door": "open"},
     "contact": [["giant.hand", "hero"]],
     "who": who(hero="by the door, right, stand, scared", child="in the doorway, left, stand, scared", giant="in front of the gate, left, bend, angry")},
    {"id": "b3", "what": "The hero ducks under the hand.", "state": {"door": "shut"},
     "who": who(hero="by the door, right, crouch, scared", child=INSIDE, giant="in front of the gate, left, bend, shocked")},
    {"id": "b4", "what": "The giant backs away, with light on its chest.", "filmed": "The giant backs away and holds its chest.", "state": {"door": "shut"},
     "effects": [{"what": "the light", "shape": "glow", "at": "giant", "size": 1.2, "colour": "#ffe9a8"}],
     "who": who(hero="by the door, right, stand, calm", child=INSIDE, giant="by the gate, left, stand, shocked")}]
HEAR = {"b1": {"music": "a low drum starts", "sounds": ["heavy steps"]}, "b2": {"music": "goes on", "sounds": ["a hand slaps the ground"]},
        "b3": {"music": "stops dead", "sounds": ["the door slams"]}, "b4": {"music": "one soft flute"}}
for _beat in BEATS:
    _beat["hear"] = HEAR[_beat["id"]]
    _beat.update(place="yard", light="morning sun, low, from the right")
    _beat["who"]["hero"]["props"] = {"stick": "in his belt"}
PLAN = {
    "show": "Test", "episode": 1, "title": "The Gate", "target_seconds": 4, "style": STYLE,
    "cast": [{"id": c["id"], "sheet": c["sheet"]} for c in CAST],
    "fight": {"threat": "giant", "from": "s01", "to": "s03", "sides": {"left": "hero", "right": "giant"}},
    "beats": BEATS,
    "shots": [
        {"id": "s01", "seconds": 1.5, "picture": "The giant reaches for the hero.", "cast": ["hero", "giant", "child"], "beats": ["b1", "b2"],
         "camera": "main", "does": {"hero": "lifts his stick", "child": "runs for the doorway", "giant": "strides in and grabs at the hero"}},
        {"id": "s02", "seconds": 1.5, "picture": "Closer: he ducks.", "cast": ["hero", "giant", "child"], "beats": ["b2", "b3"], "camera": "close",
         "does": {"hero": "ducks under the hand", "child": "slips inside", "giant": "swings its hand and misses"}},
        {"id": "s03", "seconds": 1, "picture": "It backs away.", "cast": ["hero", "giant"], "beats": ["b3", "b4"], "camera": "main",
         "does": {"hero": "gets up and grins", "giant": "stumbles back, holding its chest"}}]}
PRODUCTION = {"budget_per_episode": 15.0, "routes": dict.fromkeys(("cast", "stills", "shots", "narration", "music"), "api"),
              "resolution": {"try": "360p", "final": "720p"}, "image_size": "2k"}


def run(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def save(layer, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "{}x{}".format(*layer.size), "-i", "-",
                    "-frames:v", "1", "-update", "1", str(path)], input=bytes(layer.data), check=True)


def figure(path, size, skin, clothes=None, eyes="#101010", bend=0, iris=None):
    """A person out of ovals: a head with eyes (an iris of another colour in them, if asked), a striped body, two legs, an
    arm that points left or right."""
    layer = view.Layer(size)
    dark = "#{:02x}{:02x}{:02x}".format(*(round(c * 0.62) for c in view.rgb(skin)))
    left = 0.3 if bend else 0.5
    layer.shape([(left - 0.02, 0.2), (left + 0.12, 0.2), (0.72, 0.68), (0.34, 0.68)] if bend else [(0.3, 0.24), (0.7, 0.24), (0.74, 0.66), (0.26, 0.66)], skin)
    layer.shape([(0.32, 0.6), (0.48, 0.6), (0.46, 1), (0.3, 1)], skin)
    layer.shape([(0.54, 0.6), (0.7, 0.6), (0.72, 1), (0.56, 1)], skin)
    arm = [(left, 0.3), (left + 0.08, 0.36), (0.08, bend + 0.03), (0, bend - 0.03)] if bend else [(0.3, 0.28), (0.36, 0.36), (0.14, 0.58), (0.06, 0.54)]
    layer.shape(arm, skin)
    layer.oval(left, 0.13, 0.46 * min(1, size[1] / size[0] / 2), 0.25, skin)
    for k in range(9):  # stripes: detail that a melted part loses
        layer.shape([(0.4, 0.3 + 0.036 * k), (0.62, 0.3 + 0.036 * k), (0.62, 0.314 + 0.036 * k), (0.4, 0.314 + 0.036 * k)], dark)
    if clothes:
        layer.shape([(0.26, 0.54), (0.74, 0.54), (0.78, 0.72), (0.22, 0.72)], clothes)
    for x in (-0.09, 0.07):
        for share, colour in ((1, eyes), (0.36, iris)) if iris else ((1, eyes),):
            layer.oval(left + x * min(1, size[1] / size[0] / 2), 0.12, 0.09 * share * min(1, size[1] / size[0] / 2), 0.05 * share, colour)
    save(layer, path)


@functools.lru_cache(maxsize=1)
def template():
    """The show, drawn once for all the tests of a run."""
    show = Path(tempfile.mkdtemp())
    cast, blue, pink, purple = show / "cast", "#3f7fd8", "#d9489c", "#7a52b8"
    figure(cast / "hero.png", (200, 400), blue, "#f2d21a")
    figure(cast / "hero_crouch.png", (260, 260), blue, "#f2d21a")
    figure(cast / "child.png", (200, 400), pink)
    figure(cast / "giant.png", (330, 660), purple, eyes="#ff1414")
    figure(cast / "giant_bend.png", (520, 500), purple, eyes="#ff1414", bend=0.92)
    for name, colour, eyes in (("hero_calm", blue, "#101010"), ("hero_scared", blue, "#ffffff"), ("child_scared", pink, "#ffffff"),
                               ("giant_angry", purple, "#ff1414"), ("giant_shocked", purple, "#ff1414")):
        face = view.Layer((300, 300))
        face.shape([(0, 0), (1, 0), (1, 1), (0, 1)], "#d8d8d8")
        face.oval(0.5, 0.5, 0.8, 0.9, colour)
        for x in (0.34, 0.66):
            face.oval(x, 0.42, 0.16, 0.12, eyes)
        save(face, cast / "faces" / f"{name}.png")
    door = view.Layer((180, 300))
    door.shape([(0, 0), (1, 0), (1, 1), (0, 1)], "#6b4a2e")
    save(door, cast / "door.png")
    place = LAYOUT["places"]["yard"]
    save(view.backdrop(view.camera({**place, "cameras": {"main": {**place["cameras"]["main"], "picture": None}}}, "main"), place), cast / "yard.jpg")
    ep = show / "episodes" / "01"
    ep.mkdir(parents=True)
    write(show, cast={"cast": CAST}, production={**PRODUCTION, "stage": {"episodes/01": {"at": "beats", "approved": {}}}})
    write(ep, episode=PLAN, layout=LAYOUT, takes={"calls": []})
    layout.draw(show, ep)
    return show


def write(folder, **files):
    for name, data in files.items():
        (Path(folder) / f"{name}.json").write_text(json.dumps(data, indent=1), encoding="utf-8")


def show(test):
    """(show folder, episode folder), a copy of the test's own. The layout's rough frames are drawn already."""
    folder = Path(tempfile.mkdtemp())
    test.addCleanup(shutil.rmtree, folder)
    shutil.copytree(template(), folder, dirs_exist_ok=True)
    return folder, folder / "episodes" / "01"


def fresh():
    """(plan, layout, cast by id), to change at will."""
    return copy.deepcopy(PLAN), copy.deepcopy(LAYOUT), {c["id"]: copy.deepcopy(c) for c in CAST}


def frame_of(plan, name):
    sid, _, end = name.partition("_")
    return next(f for f in beats.frames(plan) if (f["shot"], f["which"]) == (sid, end or "start"))


def colour_at(path, at, seconds=0):
    """The colour of a picture, or of a film at a moment, round a point that is given in shares of its size."""
    seek = ["-ss", str(seconds)] if seconds else []  # ffmpeg gives nothing of a picture that it is told to seek in, not even to its start
    colour = tuple(subprocess.run(["ffmpeg", "-v", "error", *seek, "-i", str(path), "-frames:v", "1", "-vf",
                                   f"crop=iw/20:ih/20:iw*{at[0]}-iw/40:ih*{at[1]}-ih/40,scale=1:1:flags=area,format=rgb24", "-f", "rawvideo", "-"],
                                  capture_output=True, check=True).stdout[:3])
    assert len(colour) == 3, f"no picture in {path} at {seconds} s"
    return colour


LOOK = "cast/dusk.cube"


def look(path, *keeps):
    """A look that keeps so much of the red, the green and the blue."""
    rows = [" ".join(f"{on * keep:g}" for on, keep in zip((r, g, b), keeps)) for b in (0, 1) for g in (0, 1) for r in (0, 1)]
    Path(path).write_text("LUT_3D_SIZE 2\n" + "\n".join(rows) + "\n")


def dusk(folder, ep, **camera):
    """The light turns to dusk in the first shot, and the others go on in it. Returns the plan and the layout. The edit turns it, with a look."""
    plan, lay, _ = fresh()
    cameras = lay["places"]["yard"]["cameras"]
    cameras["dusk"] = {**cameras["main"], "picture": "cast/yard_dusk.jpg", "light": "deep orange light, from a low sun", **camera}
    cameras["close"]["crop"] = "dusk"
    plan["shots"][0].update(camera=["main", "dusk"], grade={"look": LOOK, "from": 0.5, "to": 1})
    plan["shots"][2]["camera"] = "dusk"
    look(Path(folder) / LOOK, 1, 0.8, 0.5)
    run("-i", Path(folder) / "cast" / "yard.jpg", "-vf", f"format=gbrp,lut3d=file={Path(folder) / LOOK}", "-q:v", "2",
        Path(folder) / "cast" / "yard_dusk.jpg")
    write(ep, episode=plan, layout=lay)
    layout.draw(folder, ep)
    return plan, lay


def picked(folder, ep, change=None, plan=PLAN):
    """Pick a still for every keyframe: its rough frame. change(name, plan, layout) may spoil the ones it returns True for."""
    with images.locked(ep) as takes:
        picks = takes.setdefault("picks", {"stills": {}, "ends": {}})
        for frame in beats.frames(plan, filmed=True):
            name = frame["shot"] + ("_end" if frame["which"] == "end" else "")
            out, (plan, lay, _) = Path(ep) / "stills" / f"{name}_try1.jpg", fresh()
            if change and change(name, plan, lay):
                view.rough(folder, lay, plan, frame, out)
            else:
                out.parent.mkdir(exist_ok=True)
                shutil.copy(layout.picture(ep, frame), out)
            picks["ends" if frame["which"] == "end" else "stills"][frame["shot"]] = out.relative_to(folder).as_posix()


def rough(folder, ep, name="rough.mp4"):
    """A film as long as the plan, with the record that it was made of the plan as it is now. Returns its path."""
    plan, out = json.loads((Path(ep) / "episode.json").read_text(encoding="utf-8")), Path(ep) / name
    run("-f", "lavfi", "-i", f"color=gray:s=64x36:r=24:d={sum(s['seconds'] for s in plan['shots'])}", out)
    roughcut.record(out).write_text(json.dumps({"made_of": roughcut.made_of(folder, plan, layout.load(ep))}))
    return out


def film(folder, ep, sid, name="take1", seconds=4.0, stops=99, only=None, people="", clip=""):
    """A take of a shot: everyone goes from their place in its start still to their place in its end still, in front of a
    camera that shakes, until it all stops at `stops`. `only` leaves out the others; {"giant": "hue=h=60:enable='gt(t,2)'"} in `people` changes
    one person, and `clip` is a filter over the whole picture. Returns the file's path in the show."""
    plan, lay, _ = fresh()
    first, last = ({f["who"]: f for f in view.figures(folder, lay, plan, frame_of(plan, n))} for n in (sid, f"{sid}_end"))
    eye = view.camera(lay["places"]["yard"], next(s["camera"] for s in plan["shots"] if s["id"] == sid))
    (left, top, share), turn = eye["part"], view.light(lay["places"]["yard"], eye)["turn"]
    long = next(s["seconds"] for s in plan["shots"] if s["id"] == sid)
    inputs, graph = ["-loop", "1", "-framerate", "24", "-t", seconds, "-i", folder / eye["picture"]], [
        f"[0:v]crop=iw*{share:.5f}:ih*{share:.5f}:iw*{left:.5f}:ih*{top:.5f},scale=640:360,setsar=1,format=rgb24[p0]"]
    k = f"clip((min(t,{stops})-1)/{long},0,1)"
    for n, (who_is, a) in enumerate([(w, f) for w, f in first.items() if only is None or w in only], 1):
        b = last.get(who_is, a)
        inputs += ["-loop", "1", "-framerate", "24", "-t", seconds, "-i", folder / a["file"]]
        more = (people or {}).get(who_is, "")
        x, y, tall = [(a["box"][i], b["box"][i]) for i in (0, 1, 3)]
        across, down = round(a["box"][2] * 640), round(a["box"][3] * 360)
        graph += [f"[{n}:v]format=rgba" + (",hflip" if a["turned"] else "") + view.relit(n, folder / a["file"], 2 * down, turn, glows=a["glows"])
                  + f",scale={across}:{down}:flags=area" + (f",{more}" if more else "") + f"[f{n}]",
                  f"[p{n - 1}][f{n}]overlay=x='{x[0] * 640:.1f}+{(x[1] - x[0]) * 640:.1f}*{k}':"
                  f"y='{y[0] * 360:.1f}+{(y[1] + tall[1] - tall[0] - y[0]) * 360:.1f}*{k}':format=auto:eval=frame[p{n}]"]
    # half a second on: so the shaking camera is on the move, and not nearly at rest, where a good take is cut
    shake = f"crop=620:348:x='10+9*sin(9*(min(t,{stops})+0.5))':y='6+5*cos(11*(min(t,{stops})+0.5))',scale=640:360"
    graph.append(f"[p{len(graph) // 2}]{shake}{',' + clip if clip else ''},format=yuv420p[v]")
    out = Path(ep) / "takes" / f"{sid}_{name}.mp4"
    out.parent.mkdir(exist_ok=True)
    run(*inputs, "-filter_complex", ";".join(graph), "-map", "[v]", "-t", seconds, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", out)
    return out.relative_to(folder).as_posix()
