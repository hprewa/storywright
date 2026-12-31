"""Lay an episode out before any picture is made: where everyone stands, how big they are, what each camera sees.

    python3 tools/layout.py check SHOW_DIR EPISODE_DIR     # exit 0 if the layout holds
    python3 tools/layout.py draw SHOW_DIR EPISODE_DIR      # the lineup and one rough frame per picture, to scale
    python3 tools/layout.py cut PICTURE LEFT TOP RIGHT BOTTOM OUT.webp [X,Y ...]    # a pose, off a sheet's plain background

What is seen of that background between two legs doesn't touch the edge: name a point of it, X,Y, for it to go too.
The plan's beats (tools/beats.py) say who is where; EPISODE_DIR/layout.json says where that is, in metres:

    {"landmark": {"name": "the door", "tall": 1.8, "file": "cast/poses/door.webp"},
     "people": {"hero": {"name": "The hero", "tall": 1.1, "colour": "#2f7fd0", "poses": {
         "stand": {"file": "cast/poses/hero_stand.webp", "looks": "right"},
         "crouch": {"file": "cast/poses/hero_crouch.webp", "looks": "right", "tall": 0.62, "points": {"hand": [0.9, 0.95]}}}}},
     "places": {"yard": {"name": "the yard", "sun": {"from": 22, "up": 6}, "map": [-9, 4, 14, 21], "close": [-5, 7, 9, 15],
         "things": [{"kind": "house", "name": "the hut", "base": [[-3, 6], [-2, 11], [-7, 12], [-8, 7]], "wall": 2, "ridge": 3},
                    {"kind": "door", "id": "door", "from": [-2.8, 8], "to": [-2.6, 9], "tall": 1.8},
                    {"kind": "tree", "name": "the big tree", "at": [-2, 14], "trunk": 1.4, "tall": 8, "crown": 10},
                    {"kind": "flat", "name": "the river", "shape": [[3, 19], [6, 12], [30, 12], [30, 60]], "colour": "#a9c7cf"}],
         "spots": {"on the edge of the roof": [-1.9, 9.6, 2.3], "in the doorway": [-2.4, 8.6]},
         "cameras": {"main": {"at": [0, 0, 1.2], "heading": 0, "lens": 1.67, "horizon": 0.55, "picture": "cast/yard.jpg"},
                     "close": {"crop": "main", "zoom": 1.6, "centre": [0.45, 0.6]}}}}}

- x runs right and y away from the main camera; a spot's third number is its height above the ground. Its name is
  written into the map and the continuity sheet, so make it words anyone can read. In a fight, where every step is another spot, a beat can say
  "at": [2.1, 9.6] instead: that is called after the nearest spot that has a name.
- a "palm" is written like a tree. Its trunk is bare, and all its leaves stand at the top. Both can have a "bark" of their own colour, for a night.
- "map" and "close" are the parts the set map shows (tools/setmap.py): [left, near, right, far].
- "tall": a character's standing height in metres; a pose's is its share of that (1 if not given).
- a pose's "looks" is the way it faces in its file: it is turned round when a beat faces the other way. "foot" is the
  point of the file that stands on the spot ([0.5, 1], the middle of its lower edge) and "points" names others: a "hand"
  that touches, or the "face", so that nobody asks for an expression where it is out of the picture. A
  pose that "flies" casts no shadow at its feet, and one that "shines" is made of light: it is neither shaded nor casts a shadow.
  A pose that looks like no other, such as a monster set free, has a "sheet" of its own, sent in place of the person's.
  Someone "with" another in the beats is part of that one's pose.
- someone in another's hand or jaws: "held": "giant.hand" in the beat, a point of the holder's pose, and "held": [0.5, 0.6] in
  their own pose, the point they are held by. Then they hang there in every picture. Everyone is a flat board that faces the camera,
  so a spot on the map that is in the hand as one camera sees it is beside it for the next. Their "at" is still written: the map and
  the sheets go by it.
- a pose's "props" say where its picture has what they hold or wear, {"stick": "in his hand"}, in the beats' own words; as soon as
  one of a person's poses names a thing, all of them have to. One that "looks" "away", or has "back": true, is seen from behind, and
  nobody asks it for a face. "front" is a part of it, by its corners, that is drawn over everyone else: the jaw in front of whom it holds.
- a person's "glows" is a colour that stays as bright in the shade: "#ff2a1e", for red eyes. "also" lists what else the beats call
  them, ["the monster"], or ["the children"] for each of the children: the check on the words below goes by it.
- "sun": "from" is where it stands, in degrees to the right of y, and "up" how high. With the sun behind them, everyone's front
  lies in shade, its light falls on them from above and from its own side, on their own colours, and their shadows fall along the
  ground, long ones if it is low.
- a camera: its place and height, the way it looks ("heading", degrees to the right of y), its "lens" (how far away
  something as tall as the picture is, in picture heights per metre: 1.67 sees 56 degrees across a 16:9 picture),
  where the "horizon" lies (0 the top of the picture, 1 the bottom), and the "picture" of the place it took, if there
  is one ("middle", when what lies straight ahead isn't in the middle of it). A camera can be a "crop" of another: the
  same spot, seen closer. Without a picture, the things are drawn as plain shapes. A camera that moves in a shot is two of these.
- a camera's own "sun": {"up": 20} moves it for that camera alone, as films do, to have it behind a head; "wide" is how much of the
  picture's width its disc takes. "against": true is a camera that looks straight into it: the place and everyone in it are dark shapes.
- a camera's own "light", in words, is for a "picture" that was painted in another light than the beats': the same view at sunset. A shot
  that goes from a camera to one with the same framing and another light has the light turn on screen. The edit turns it, with the shot's
  "grade" (tools/grade.py), so the end of that shot is drawn twice: as the film shows it, and as it is painted and filmed.
- a door with an "id" is drawn open when a beat's "state" says so: {"door": "open"}.
- a "flat" thing whose points have a height, [x, y, z], hangs in the air. It isn't on the map. Trace the edge of a painted roof with
  it where the plain one here ends too soon, so that a shadow can fall on it.
- a beat's "effects" are drawn too: {"what": "the dome", "shape": "dome", "at": "hero", "size": 3, "colour": "#ffd27a"},
  shapes dome, glow, puff, bits and shade ("at" a person, a "hero.hand" or a spot; "size" in metres), and beam ("from", "to").
  One that is a part of somebody without being "at" or "from" them says whose it is: a shadow on the ground is "of": "giant".
  A soft "shade" only makes a picture darker. A shadow that must be seen has a shape, "as": "giant.wings" (a pose; "turn" turns it, in
  degrees), and falls on something: "on": ["the hut", "hero"], things of the place and people. "behind": true draws an effect behind
  everyone, such as smoke in front of which somebody stands. "bits" are "many" flakes, "each" as long as that, in metres.
- the light among them is drawn over the take by the edit (tools/light.py), and isn't painted or filmed: every beam and every glow in front of
  everyone, once its beat says what is "filmed" without it (tools/beats.py), and two more shapes, which have no "size", because they are over in
  a moment: "flash", light that fills the whole picture, and "impact", two frames of ink and paper for a blow. Both come when their beat does,
  from the place they are "at". A picture that has such light is drawn twice: as the film shows it, and bare, as it is painted. What
  tools/effects.py knows of a light may stand here too: "twist", "rays", "sparks", "grow", "fade", "cast", "seconds", "frames", "colours", "jolt".
- "dark": ["giant"] in a shot, a dark shape against the light. Right in front of the sun someone can be that alone, in a place that is
  lit as usual, and then a little of their own colour is left.
- a film that is made upright says so in the plan ("settings": {"aspect": "9:16"}), and all of its pictures are drawn and measured in that
  shape. A camera whose "picture" was painted wide has its "shape": "16:9", and only crops of it are looked through: "centre" is in shares of
  the wide picture, and "zoom" goes by its height. "clear": {"below": 0.25, "right": 0.15} is how much of an upright picture the buttons
  and the text of the place it is shown in may cover: no face and no blow lies there. Those two are what it is if nothing is written.
- "more": [{"title": "The logo", "says": "...", "file": "cast/logo.png"}] is what else the pack shows, for the person to decide on.
- "upright": 0.25, if an upright cut (a Short) will be made from the middle of it: how far from the edges the middle of whoever a picture
  is about must stay, as a share of the width. That is the first in the shot's cast, unless its "about" names another, {"end": "hero"}.
  The cut itself is measured too: see "Checked".

The rough frames show what each picture must show, everyone at their true size. They are the check on the story
before a picture is paid for, what goes to the image model so that it keeps the places and sizes, and what
tools/scale.py measures its pictures against. A long shot's moments on the way are drawn too, for the eye; nobody pays for those.

Checked: everyone placed, in a known pose, with a face that is on their sheet; the first shot of a place shows everyone
who is there, or the next shot's "link" says what ties the two views together; whoever is in a shot is in its picture,
and whoever is in its picture is in its cast; who touches does touch; the threat of a fight, or something of it, is in a
picture of every one of its shots, whatever its "threat_seen" says; the two sides of a fight keep their sides; a cut
at the same moment changes the view enough not to look like a jump; nobody who matters is too small to see on a phone;
nobody far off seems to touch someone near; a pose holds what the beat says; the words of a picture name nobody of whom it shows
nothing; the light doesn't change at a cut inside one place; the thumbnail, whether it is a shot's still or one of its own, shows the
face of the first in its cast, big enough for a phone; a big dark shape stands in a place that is dark too, with the sun in the picture,
or right in front of the sun. If an upright cut will be made, it keeps whoever a picture is about, and the place where two touch; and in
each shot it shows, at one end at least, the face of either side of a fight that the wide picture shows, and something of the threat.
In a film that is made upright, no face and no blow lies where buttons and text will cover it ("clear").
Someone is in a picture when their outline is: the empty corner under a wing is nobody.
"""

import hashlib
import json
import math
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
import episode  # noqa: E402
import images  # noqa: E402
import stage  # noqa: E402
import standins  # noqa: E402
import view  # noqa: E402
from images import Refused  # noqa: E402

SMALL = 0.06  # of the picture's height: anyone smaller is lost on a phone
HINT = 0.01  # of the picture: the least that must be seen of a fight's threat, or of its beam or shadow
JUMP = 1.25  # two views of one moment from the same side must differ more than this in size
BLACK = 0.3  # of the picture's height: a dark shape as tall as this isn't far off, so whatever is around it is dark too
POSTER = 0.5  # of the picture's height: the least that whoever a thumbnail is about must be, or a phone shows no face
KEPT, AIR = 0.9, 0.03  # an upright cut keeps so much of whoever a picture is about, and a face no nearer its edge than this, in picture widths
COVERED = {"below": 0.25, "right": 0.15}  # of an upright picture, as good as covered by buttons and text where Shorts are watched
CHIN = 0.07  # from the middle of a face to its edge, as a share of whoever has it
FAR, ROOM = 1.5, 1.5  # someone so many times as far away as another seems to touch them, unless so many of that one's heights lie between


def load(ep):
    """layout.json, with a drawing in the place of every cut-out that waits for its sheet."""
    show = next((up for up in Path(ep).resolve().parents if (up / "cast.json").is_file()), Path("."))
    return standins.put_in(images.read(Path(ep) / "layout.json"), show)


def summed(what):
    """A short sum of anything that can be written down, to see later whether it has changed."""
    return hashlib.sha256(json.dumps(what, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def drawn_from(show, lay, plan, frame):
    """A short sum of all that one rough frame is drawn from: where another one comes out, the frame is out of date."""
    view.shape(plan)
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    place, there = lay["places"][beat["place"]], {}
    gone = beats.lights(beat) if frame["bare"] else beats.lights(beat, beats.STRIKES)
    effects = [e for e in beat["effects"] if e not in gone] if beat.get("effects") else beat.get("effects")
    eye = view.camera(place, frame["camera"])
    for who, now in beat["who"].items():
        if "at" in now:
            man = lay["people"][who]
            pose = man["poses"][frame["poses"].get(who) or now.get("pose", "stand")]
            there[who] = [{k: man.get(k) for k in ("tall", "glows")},
                          {k: v for k, v in pose.items() if k not in ("file", "props", "has", "sheet")},
                          None if pose.get("waits") else stage.sum_of(Path(show) / pose["file"]), view.spot(place, now["at"]),
                          {k: v for k, v in now.items() if k not in ("face", "props", "why")}]
    shaped = [view.aspect_of(plan)] if view.aspect_of(plan) != "16:9" else []  # the older sums, all of wide pictures, stay what they were
    return summed([there, {k: place.get(k) for k in ("things", "sun", "colours")}, {k: v for k, v in eye.items() if k not in ("from", "has")},
                   eye["picture"] and stage.sum_of(Path(show) / eye["picture"]), beats.things(plan, beat) or None, effects,
                   place["spots"] if effects else None, frame["dark"], *shaped])


def shapeless(lay, plan):
    """What is wrong with the cameras that a plan looks through, for the shape of its pictures, as lines of text."""
    out, where, aspect = [], {b["id"]: b["place"] for b in plan["beats"]}, view.aspect_of(plan)
    if aspect == "9:16" and lay.get("upright"):
        out.append("the film is made upright, so nothing is cut from its middle: leave 'upright' out of the layout")
    used = dict.fromkeys((where.get(bid), name) for s in filter(None, [*plan["shots"], beats.poster(plan)]) if s.get("beats")
                         for bid, name in ((s["beats"][end], beats.camera(s, end)) for end in (0, -1)))
    for at, name in used:
        cameras = lay.get("places", {}).get(at, {}).get("cameras", {})
        if name not in cameras or cameras[name].get("crop", name) not in cameras:
            continue
        eye = view.camera(lay["places"][at], name)
        if eye.get("shape", aspect) != aspect:
            out.append(f"the camera '{name}' in {at} has the shape {eye['shape']}: see it through a crop, in the film's own, {aspect}")
        (left, top, share), narrow = eye["part"], eye.get("narrow", 1)
        if eye["picture"] and narrow != 1 and min(left, top, 1 - left - share * narrow, 1 - top - share) < -1e-3:
            out.append(f"the camera '{name}' in {at} looks past the edge of its picture: move its centre, or go closer")
    return out


def misplaced(show, lay, plan, cast):
    """What the beats name and the layout or the sheets don't have. Nothing else can be checked until this is empty."""
    view.shape(plan)
    out, show = shapeless(lay, plan), Path(show)
    mark = lay.get("landmark", {})
    if not mark.get("tall") or not (show / mark.get("file", "?")).is_file():
        out.append("the landmark needs its height ('tall') and a picture ('file') for the lineup")
    for who, man in lay.get("people", {}).items():
        if not man.get("tall") or "stand" not in man.get("poses", {}):
            out.append(f"{who}: needs a height ('tall') and a pose called 'stand'")
        out += [f"{who}: no picture {p.get('file')} for the pose '{name}'" for name, p in man.get("poses", {}).items()
                if not (show / p.get("file", "?")).is_file()]
    for beat in plan["beats"]:
        bid, place = beat["id"], lay.get("places", {}).get(beat["place"])
        if not place:
            out.append(f"{bid}: the layout has no place '{beat['place']}'")
            continue
        for who, now in beat["who"].items():
            man = lay.get("people", {}).get(who)
            if not man:
                out.append(f"{bid}: the layout has no height for {who}")
                continue
            if "with" in now and "at" not in beat["who"].get(now["with"], {}):
                out.append(f"{bid}: {who} is drawn with {now['with']}, who isn't there")
            sheet = cast.get(who, {}).get("expressions", {}).get(now.get("face"))
            if "hidden" not in now and not sheet and now["face"] != beats.FACELESS:
                out.append(f"{bid}: {who}'s face '{now['face']}' is on no sheet: draw it first ('expressions' in cast.json)")
            if "at" not in now:
                continue
            if isinstance(now["at"], str) and now["at"] not in place["spots"]:
                out.append(f"{bid}: there is no spot '{now['at']}' in {beat['place']}")
            if now["faces"] not in (*view.WAYS, *beat["who"], *place["spots"]):
                out.append(f"{bid}: {who} faces '{now['faces']}': say left, right, us, away, or someone or some spot there")
            if now.get("pose", "stand") not in man.get("poses", {}):
                out.append(f"{bid}: {who} has no pose '{now.get('pose')}'")
            holder, _, hand = now.get("held", "").partition(".")
            by = beat["who"].get(holder, {})
            if "held" in now and (holder == who or "at" not in by or hand not in lay["people"].get(holder, {}).get("poses", {}).get(
                    by.get("pose", "stand"), {}).get("points", {})):
                out.append(f"{bid}: {who} is held by '{now['held']}', but nobody else there has such a point in their pose")
        there = {*beat["who"], *(thing.get("name") for thing in place.get("things", []))}
        for effect in beat.get("effects", []):
            out += [f"{bid}: {effect['what']} falls on '{name}', but there is no such thing or person there"
                    for name in effect.get("on", []) if name not in there]
            whose, _, pose = effect.get("as", "").partition(".")
            if "as" in effect and pose not in lay.get("people", {}).get(whose, {}).get("poses", {}):
                out.append(f"{bid}: {effect['what']} has the shape of '{effect['as']}', but there is no such pose")
        for light in beats.lights(beat):
            needs = ("from", "to", "size", "colour") if light["shape"] == "beam" else ("at", "size", "colour") if light["shape"] == "glow" else ("at",)
            out += [f"{bid}: {light['what']} is {'an' if light['shape'] == 'impact' else 'a'} {light['shape']}, so it needs '{key}'"
                    for key in needs if key not in light]
            for key in ("at", "from", "to"):
                name, _, point = (light[key] if isinstance(light.get(key), str) else "").partition(".")
                now = beat["who"].get(name, {})
                poses = lay.get("people", {}).get(name, {}).get("poses", {})
                if name and light[key] not in place["spots"] and ("at" not in now or point and point not in poses.get(
                        now.get("pose", "stand"), {}).get("points", {})):
                    out.append(f"{bid}: {light['what']} is {key} '{light[key]}', but there is no such spot, and nobody there with such a point in their pose")
    for shot in filter(None, [*plan["shots"], beats.poster(plan)]):
        if shot.get("beats"):
            where = {b["id"]: b["place"] for b in plan["beats"]}  # a shot can begin in one place and end in another
            for place, name in dict.fromkeys((where[shot["beats"][end]], beats.camera(shot, end)) for end in (0, -1)):
                if name not in lay.get("places", {}).get(place, {}).get("cameras", {}):
                    out.append(f"{called(shot['id'])}: there is no camera '{name}' in {place}")
    return out


def called(sid):
    """What a shot is called in a message; the thumbnail is called the thumbnail."""
    return f"the {sid}" if sid == beats.THUMBNAIL else sid


def touching(a, b):
    """Do two boxes overlap, by at least a little?"""
    return min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > 0 and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 0


def apart(a, b):
    """The gap between two boxes, in picture heights; 0 if they overlap."""
    return math.hypot(max(a[0] - b[0] - b[2], b[0] - a[0] - a[2], 0) * view.ASPECT, max(a[1] - b[1] - b[3], b[1] - a[1] - a[3], 0))


def seeming(lay, beat, people, shown):
    """Who seems to touch someone, being much further off, in one picture: [(the one far away, the near one)]. Where their feet
    can be seen on the ground, anyone can tell how far off they are."""
    pairs, out = [{name.partition(".")[0] for name in pair} for pair in beat.get("contact", [])], []
    for far in shown:
        foot = people[far]["stands"]
        if foot and 0 < foot[0] < 1 and 0 < foot[1] < 1:
            continue
        out += [(far, near) for near in shown if people[far]["away"] > FAR * people[near]["away"] and {far, near} not in pairs
                and apart(people[far]["box"], people[near]["box"]) < ROOM * people[near]["box"][3]]
    return out


def holds(man, now, pose, bid):
    """Where a pose's picture has the things someone holds or wears, against where the beat has them. As soon as one of their poses
    says where it has a thing, every pose they are seen in must."""
    known, says, out = {thing for p in man["poses"].values() for thing in p.get("props", {})}, man["poses"][pose].get("props", {}), []
    for thing in sorted(known):
        meant = now.get("props", {}).get(thing, "nowhere")
        if thing not in says:
            out.append(f"{man['name']}'s pose '{pose}' doesn't say where its picture has the {thing}")
        elif says[thing] != meant:
            out.append(f"{man['name']} has the {thing} {says[thing]} in the pose '{pose}', but {meant} in {bid}")
    return out


def named(show, lay, shot, frame, beat, people):
    """The names in the words of one of the plan's pictures of whom it shows nothing. What is drawn of someone, such as their
    shadow, may be named. A name that several share ("the children") needs one of them there."""
    place, extra = lay["places"][beat["place"]], {"start": "still_prompt", "end": "end_prompt"}.get(frame["which"])
    words, there, names = f"{beats.says(shot, frame['which'], beat, filmed=True)} {shot.get(extra, '')}", view.glimpsed(show, people), {}
    for what in view.seen_effects(view.effects(show, lay, beat, bare=True), place, view.camera(place, frame["camera"]), people):
        words = re.sub(re.escape(what), "", words, flags=re.I)
    for who, man in lay["people"].items():
        for name in (man["name"], *man.get("also", [])):
            names.setdefault(name.lower(), set()).add(who)
    return sorted(name for name, whose in names.items() if not whose & set(there) and re.search(rf"\b{re.escape(name)}\b", words, re.I))


def against(show, place, eye, people, shown):
    """What is wrong with one picture that has a dark shape in it, or looks into the sun."""
    if not eye.get("against"):
        return [f"{who} is a dark shape, but the place around it is lit as usual, so it looks painted black: see it through a camera that looks "
                "against the light (\"against\": true), with a picture of the place that is in shade too, or have the sun right behind them"
                for who in sorted(shown) if people[who]["dark"] and not people[who]["dim"] and people[who]["box"][3] >= BLACK]
    out, sun = [], view.disc(eye, place)
    if not sun or not all(0 < at < 1 for at in sun):
        out.append("its camera looks against the light, but the sun isn't in its picture: turn it, or give it a sun of its own")
    if eye["picture"]:
        now, meant = view.inky(Path(show) / eye["picture"], eye["part"], eye.get("narrow", 1)), view.inky(view.backdrop(eye, place, view.small(160)))
        if now < view.ENOUGH * meant:
            out.append(f"its camera looks against the light, but its picture of the place is lit from the front: {now:.0%} of it is dark, and "
                       f"{meant:.0%} would be")
    return out


def poster(show, lay, plan, frame, people, lead):
    """What is wrong with one of the plan's pictures if people are to choose the film by it: they look for a face."""
    if frame["shot"] != beats.THUMBNAIL and plan.get("thumbnail") != frame["shot"] + {"start": "", "end": "_end"}.get(frame["which"], "?"):
        return []
    name, tall = lay["people"].get(lead, {"name": lead})["name"], people[lead]["box"][3] if lead in people else 0
    lacks = (f"it doesn't show {name}'s face: turn them to the camera, or make the thumbnail a still of its own"
             if lead not in view.present(show, people.values()) or not view.face_shows(people[lead]) else
             f"{name} is only {tall:.0%} of its height: go closer, so that their face can be read on a phone" if tall < POSTER else None)
    return [f"people choose the film by this picture, and {lacks}"] if lacks else []


def threat_shown(show, lay, plan, frame, threat, across=(0, 1)):
    """Is the threat, or something of it (a beam, a shadow), in one of the plan's pictures, or in a part of it, from here to there `across`?"""
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    place, people = lay["places"][beat["place"]], view.figures(show, lay, plan, frame)
    if any(p["who"] == threat and view.seen(show, p, across=across) >= HINT for p in people):
        return True
    eye = view.camera(place, frame["camera"])
    return any(threat in (e.get("of"), *(str(e.get(k)).partition(".")[0] for k in ("at", "from")))
               and view.shows(e, place, eye, people, across) >= HINT for e in view.effects(show, lay, beat))


def face_in_cut(f):
    """Is someone's face in an upright cut from the middle of a picture, and not right at its edge? Where their pose names no face, it is
    the middle of what is seen of them."""
    left, _, broad, _ = f["box"]
    face = f["points"]["face"][0] if "face" in f["points"] and view.face_shows(f) else (max(0, left) + min(1, left + broad)) / 2
    return view.MIDDLE[0] + AIR < face < view.MIDDLE[1] - AIR


def kept(show, f):
    """How much an upright cut keeps of what is seen of someone. Of someone broader than the cut it is all or nothing: their face."""
    if f["box"][2] > view.UPRIGHT:
        return float(face_in_cut(f))
    return view.seen(show, f, across=view.MIDDLE) / max(view.seen(show, f), 1e-9)


def cut_off(share, called):
    """What an upright cut does to someone of whom it keeps so little, in words."""
    return f"an upright cut would {'lose' if share < 0.05 else f'keep only {share:.0%} of'} {called}"


def cut_upright(show, lay, plan, pictures):
    """What an upright cut (a Short) from the middle of the plan's pictures would lose of the story: whoever a picture is about, and the
    place where two touch; in every shot, the face of either side of the fight, if it is seen at all, and something of the threat."""
    out, shots, gone, by_id = [], {}, set(), {b["id"]: b for b in plan["beats"]}
    fight, (first, last) = plan.get("fight", {}), view.MIDDLE
    for frame, people in pictures:
        shot, beat, name = beats.shot_of(plan, frame["shot"]), by_id[frame["beat"]], f"{called(frame['shot'])} {frame['which']}"
        place, there = lay["places"][beat["place"]], view.present(show, people.values())
        eye, lead = view.camera(place, frame["camera"]), beats.about(shot, frame["which"])
        shots.setdefault(frame["shot"], []).append((frame, people, there))
        share = kept(show, people[lead]) if lead in there else 1
        if share < KEPT:
            gone.add((frame["shot"], lead))
            out.append(f"{name}: {cut_off(share, lay['people'][lead]['name'])}: keep them between {first:.0%} and {last:.0%} across the picture, "
                       "or bring the camera round behind them")
        for a, b in beat.get("contact", []):
            if all(n.partition(".")[0] in there for n in (a, b) if n not in {e["what"] for e in beat.get("effects", [])}):
                one, other = (view.touched(n, beat, place, eye, list(people.values())) for n in (a, b))
                where = (max(one[0], other[0]) + min(one[0] + one[2], other[0] + other[2])) / 2
                if touching(one, other) and not first < where < last:
                    out.append(f"{name}: {a} and {b} touch in {beat['id']}, but outside the upright cut, {first:.0%} to {last:.0%} across")
    fought = {*episode.fought(plan), *([beats.THUMBNAIL] if beats.poster(plan) else [])}
    for sid, them in shots.items():
        own, faces = sid == beats.THUMBNAIL, set()
        for who in fight.get("sides", {}).values():
            seen = [face_in_cut(people[who]) for _, people, there in them if who in there and view.face_shows(people[who])]
            faces |= {who} if seen else set()
            if seen and not any(seen) and (sid, who) not in gone:
                out.append(f"{called(sid)}: {lay['people'][who]['name']}'s face is in " + (
                    "it, but not in its upright cut" if own else "its pictures, but in no upright cut of them") + ": bring the two closer together, "
                    "one in front of the other")
        threat = fight.get("threat")
        if sid in fought and threat not in faces and not any(threat_shown(show, lay, plan, f, threat, view.MIDDLE) for f, _, _ in them):
            out.append(f"{called(sid)}: an upright cut would show nothing of {lay['people'][threat]['name']} in " + (
                "it" if own else f"{'any' if them[2:] else 'either'} of its pictures"))
    return out


def clear(lay, plan):
    """How much of the pictures of an upright film may be covered where it is shown: {"below", "right"}, in shares; None for a wide one."""
    return {**COVERED, **lay.get("clear", {})} if view.aspect_of(plan) == "9:16" else None


def covered(show, lay, plan, pictures):
    """The faces and the blows of an upright film that lie under the buttons and the text of the place where it is shown, as lines of text."""
    out, over, by_id = [], clear(lay, plan), {b["id"]: b for b in plan["beats"]}
    below, right = f"in the bottom {over['below']:.0%}", f"in the last {over['right']:.0%} at the right"
    for frame, people in pictures:
        if frame["shot"] == beats.THUMBNAIL:
            continue
        beat, name = by_id[frame["beat"]], f"{frame['shot']} {frame['which']}"
        place, there = lay["places"][beat["place"]], view.present(show, people.values())
        eye = view.camera(place, frame["camera"])
        for who in sorted(there):
            f = people[who]
            if "face" in f["points"] and view.face_shows(f):
                x, y, chin = *f["points"]["face"], CHIN * f["box"][3]
                out += [f"{name}: {lay['people'][who]['name']}'s face lies {where}, where buttons and text cover it: {how}" for bad, where, how in (
                    (over["below"] and y + chin > 1 - over["below"], below, "tilt the camera down, or go wider"),
                    (over["right"] and x + chin / view.ASPECT > 1 - over["right"], right, "move them, or the camera")) if bad]
        for a, b in beat.get("contact", []):
            if all(n.partition(".")[0] in there for n in (a, b) if n not in {e["what"] for e in beat.get("effects", [])}):
                boxes = [view.touched(n, beat, place, eye, list(people.values())) for n in (a, b)]
                x, y = ((max(p[k] for p in boxes) + min(p[k] + p[k + 2] for p in boxes)) / 2 for k in (0, 1))
                out += [f"{name}: {a} and {b} touch in {beat['id']}, but {where}, where buttons and text cover it"
                        for bad, where in ((y > 1 - over["below"], below), (x > 1 - over["right"], right)) if bad]
    return out


def turning(show, lay, shot, by_id):
    """What is wrong with how the light of a shot turns, as lines of text: the edit does that, and no video model."""
    (first, last), (start, end) = (by_id[b] for b in beats.ends(shot)), (beats.camera(shot, n) for n in (0, -1))
    place, sid = lay["places"][first["place"]], shot["id"]
    if first["place"] != last["place"]:  # it travels to another place, which has a light of its own
        return [f"{sid}: its grade needs two cameras with the same view, and it goes to another place"] if beats.look(shot) else []
    was, now = view.lit_by(place, first, start), view.lit_by(place, last, end)
    turns = was != now and not view.travel(place, start, end).startswith("moves")
    look = beats.look(shot)
    if not look:
        return [f"{sid}: its light turns, from '{was}' to '{now}', and a video model changes the place along with it: let the edit turn it, "
                "with a 'grade' (tools/grade.py)"] if turns else []
    return ([] if turns else [f"{sid}: its grade needs two cameras with the same view, the second one in the light that the look gives it"]) + (
        [] if (Path(show) / look).is_file() else [f"{sid}: there is no look {look}"])


def problems(show, lay, plan, cast):
    """Every reason the layout is not ready, as lines of text."""
    out = misplaced(show, lay, plan, cast)
    if out:
        return out
    shots, by_id = {s["id"]: s for s in plan["shots"]}, {b["id"]: b for b in plan["beats"]}
    every = beats.stills(plan, middle=True)
    pictures = [(f, {p["who"]: p for p in view.figures(show, lay, plan, f)}) for f in every]
    sides = plan.get("fight", {}).get("sides", {})
    met, before = set(), None
    for sid in episode.fought(plan):
        both, threat = [f for f in every if f["shot"] == sid], plan["fight"]["threat"]
        if both and not any(threat_shown(show, lay, plan, f, threat) for f in both):
            says = shots[sid].get("threat_seen")
            out.append(f"{sid}: " + (f"it should show '{says}', but nothing" if says else "nothing") + f" of the {threat} is in "
                       f"{'any' if both[2:] else 'either'} of its pictures: move the camera, or draw what is seen of it as an effect "
                       f"(\"of\": \"{threat}\")")
    for frame, people in pictures:
        shot, name = beats.shot_of(plan, frame["shot"]), f"{frame['shot']} {frame['which']}"
        shown = view.present(show, people.values())
        beat = by_id[frame["beat"]]
        for who in shown - set(shot.get("cast", [])):
            out.append(f"{name}: {who} is in the picture but not in the shot's cast, so their sheet won't be sent")
        place = lay["places"][beat["place"]]
        eye, lit = view.camera(place, frame["camera"]), view.lit_by(place, beat, frame["camera"])
        out += [f"{name}: {line}" for line in against(show, place, eye, people, shown)]
        for pair in beat.get("contact", []):
            if all(n.partition(".")[0] in shown for n in pair if n not in {e["what"] for e in beat.get("effects", [])}):
                if not touching(*(view.touched(n, beat, place, eye, list(people.values())) for n in pair)):
                    out.append(f"{name}: {pair[0]} and {pair[1]} touch in {beat['id']}, but they are apart in the picture")
        for who in sorted(w for w in people if people[w]["file"]):
            now = beat["who"][who]
            pose = frame["poses"].get(who) or now.get("pose", "stand")
            out += [f"{name}: {line}" for line in holds(lay["people"][who], now, pose, beat["id"])]
        for who in sorted(shown):
            if people[who]["box"][3] < SMALL:
                out.append(f"{name}: {who} is only {people[who]['box'][3]:.0%} of the picture's height, too small to see on a phone")
        said = named(show, lay, shot, frame, beat, list(people.values()))
        if said:
            out.append(f"{name}: its words name {' and '.join(said)}, but it shows nothing of them, and a model paints whatever is named: "
                       f"say in the shot's 'shows' what this picture does show ({{\"{frame['which']}\": \"...\"}})")
        for far, near in seeming(lay, beat, people, sorted(shown)):
            out.append(f"{name}: {lay['people'][far]['name']} is {people[far]['away']:.0f} m away and {lay['people'][near]['name']} "
                       f"{people[near]['away']:.0f} m, but it seems to touch them: move one of them, or the camera, until there is room between them")
        lead, film = beats.about(shot, frame["which"]), frame["shot"] != beats.THUMBNAIL
        out += [f"{name}: {line}" for line in poster(show, lay, plan, frame, people, lead)]
        if film and lead in shown and lay.get("upright"):
            middle = people[lead]["box"][0] + people[lead]["box"][2] / 2
            if not lay["upright"] <= middle <= 1 - lay["upright"]:
                out.append(f"{name}: {lead} stands {middle:.0%} across the picture, so an upright cut has no room round them: "
                           f"keep them between {lay['upright']:.0%} and {1 - lay['upright']:.0%}")
        if {sides.get("left"), sides.get("right")} <= shown:
            a, b = (people[sides[k]]["box"] for k in ("left", "right"))
            if a[0] + a[2] / 2 >= b[0] + b[2] / 2:
                out.append(f"{name}: {sides['left']} belongs on the left of {sides['right']}, and is on the right")
        if film and before and before[0]["shot"] != frame["shot"] and before[0]["beat"] == frame["beat"] and not frame["same"]:
            old, new = (view.camera(place, f["camera"]) for f in (before[0], frame))
            if old["from"] == new["from"] and 1 / JUMP < new["lens"] / old["lens"] < JUMP:
                keep = "" if before[0]["look"] else "keep the same camera, or "  # a shot can't go straight on from a look
                out.append(f"{name}: nearly the same view of the same moment as the shot before, so the cut will look like a "
                           f"jump: {keep}go closer, wider or round")
        if film and before and before[0]["shot"] != frame["shot"] and not shot.get("transition") and before[1] is place and before[2] != lit:
            out.append(f"{name}: the light jumps at the cut, from '{before[2]}' to '{lit}': let it turn within a shot (its second camera has "
                       "the same framing and the other light), or behind a transition")
        out += [f"the {frame['shot']}: {who} is in its cast, but not in its picture" for who in ([] if film else shot["cast"])
                if who in lay["people"] and who not in shown]
        before = (frame, place, lit)
    out += cut_upright(show, lay, plan, pictures) if lay.get("upright") else []
    out += covered(show, lay, plan, pictures) if clear(lay, plan) else []
    for sid, shot in shots.items():
        if not shot.get("beats"):
            continue
        out += turning(show, lay, shot, by_id)
        seen = {w for f, people in pictures if f["shot"] == sid for w in view.present(show, people.values())}
        place = by_id[shot["beats"][0]]["place"]
        out += [f"{sid}: {who} is in its cast, but in neither of its pictures" for who in shot.get("cast", [])
                if who in lay["people"] and who not in seen and not shot.get("no_end")]
        if place not in met:
            met.add(place)
            order = list(shots)
            after = shots.get(order[order.index(sid) + 1]) if order.index(sid) + 1 < len(order) else None
            here = {w for b in {*shot["beats"], *((after or {}).get("beats") or [])[:1]} for w, n in by_id[b]["who"].items()
                    if "at" in n and by_id[b]["place"] == place}
            for who in sorted(here - seen):
                if not (after or {}).get("link"):
                    out.append(f"{sid}: opens on {place} without {who}, so the viewer won't know where they are: show everyone, "
                               "or tie the next shot to this one and say how in its 'link' (a shadow passing over them, say)")
    return out


def opened(show, ep):
    """(layout, plan, cast by id) of an episode; Refused if its plan has a fault of its own."""
    plan = episode.load(Path(ep) / "episode.json")
    found = episode.problems(plan)
    if found or "beats" not in plan:
        raise Refused("; ".join(found) or "the plan has no beats yet (tools/beats.py says how to write them)")
    view.shape(plan)
    return load(ep), plan, images.cast_of(show, ep)


def picture(ep, frame):
    """The file of a rough frame; one that repeats the picture before it has the same file, and one as it is filmed, before the edit turns its
    light or draws some over it, has its own."""
    shot, which = frame["same"] or (frame["shot"], frame["which"])
    return Path(ep) / "layout" / f"{shot}_{which.replace(' ', '')}{'_filmed' if frame['bare'] or frame['filmed'] and not frame['look'] else ''}.jpg"


def drawn(plan):
    """Every rough frame that is needed: the film's, and once more as it is filmed each still whose light the edit turns, or draws."""
    return beats.stills(plan, middle=True) + [beats.as_filmed(f) for f in beats.stills(plan) if f["look"] or f["lit"]]


def outdated(show, ep, lay, plan):
    """The rough frames that were drawn before the layout changed, as lines of text. layout/drawn.json says what each was drawn from."""
    path = Path(ep) / "layout" / "drawn.json"
    was = images.read(path) if path.is_file() else {}
    return list(dict.fromkeys(f"{f['shot']} {f['which']}: its rough frame was drawn before the layout changed (layout.py draw)" for f in drawn(plan)
                              if not f["same"] and picture(ep, f).name in was and was[picture(ep, f).name] != drawn_from(show, lay, plan, f)))


def draw(show, ep):
    """Draw the lineup and every rough frame. Returns the lines to print."""
    lay, plan, _ = opened(show, ep)
    found = [line for line in misplaced(show, lay, plan, {}) if "'expressions'" not in line]
    if found:
        raise Refused("; ".join(found))
    view.lineup(show, lay, Path(ep) / "layout" / "lineup.jpg")
    wanted = [f for f in drawn(plan) if not f["same"]]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        list(pool.map(view.rough, *zip(*((show, lay, plan, f, picture(ep, f)) for f in wanted))))
    made = {picture(ep, f).name: drawn_from(show, lay, plan, f) for f in wanted}
    (Path(ep) / "layout" / "drawn.json").write_text(json.dumps(made, indent=1) + "\n", encoding="utf-8")
    return [f"wrote {Path(ep) / 'layout'}: the lineup and {len(wanted)} rough frames"]


def main(argv):
    try:
        if len(argv) >= 8 and argv[1] == "cut":
            view.cut(argv[2], [int(n) for n in argv[3:7]], argv[7], [tuple(map(int, at.split(","))) for at in argv[8:]])
            print(f"wrote {argv[7]}")
            return 0
        if len(argv) != 4 or argv[1] not in ("check", "draw"):
            print("usage: layout.py check|draw SHOW_DIR EPISODE_DIR\n"
                  "       layout.py cut PICTURE LEFT TOP RIGHT BOTTOM OUT.webp [X,Y ...]")
            return 2
        if argv[1] == "draw":
            print("\n".join(draw(argv[2], argv[3])))
            return 0
        lay, plan, cast = opened(argv[2], argv[3])
        found = problems(argv[2], lay, plan, cast)
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    print("\n".join(found) or f"ok: {len(plan['beats'])} beats, {len([f for f in beats.stills(plan) if not f['same']])} pictures to make")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
