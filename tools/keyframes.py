"""Write the request for each keyframe of a staged episode: the words, and the pictures that go with them.

    python3 tools/keyframes.py SHOW_DIR EPISODE_DIR              # every picture the plan needs, and whether it is picked
    python3 tools/keyframes.py SHOW_DIR EPISODE_DIR s08_end      # the request for one
    python3 tools/keyframes.py SHOW_DIR EPISODE_DIR --rough      # every request, to read before the first is paid for

A shot's start still is called by the shot's id (s08), its end still by the id with "_end" (s08_end), and a thumbnail that is
a still of its own "thumbnail". images.py sends the request on the API route; cards.py prints it as a card for the hand route.
Nobody writes it by hand, so that no picture is ever made from words alone. It has, in this order:

1. the rough frame (tools/layout.py): the framing, and everyone's place, size and pose;
2. what must look the same: for an end still, the shot's own start still; for a start still, the end still of the shot
   before, when it shows the same moment from another side; for the thumbnail, the film's own still of that moment;
3. the sheet of everyone in the picture, and the face they make, from their expression sheet, if it is big enough to see; but not of
   whoever stands dark before the sun, since a painter takes the light of a sheet along with its colours;
4. the shot's "still_refs", or those of this end of it ({"end": ["cast/grip.jpg"]}), and the place's "pictures" (layout.json) when its
   camera has no picture of it.

With --rough, the rough frame of a picture stands in for its still until that is picked, for one request or for all of them.

The words come from the beat: what happens (or what the shot "shows" of it, if that is less), the light, the state of things,
what each one holds, the dust, damage and tiredness that are on them by then (a beat's "state": tools/beats.py), the face they make
if it is in the picture, and who has just gone out of sight; and from the map: where the sun stands for this camera, and what it does
to everyone. If the picture before is in another light, the words say so, or the painter would take its light from there. If the edit
turns the light of a shot (tools/grade.py), its end is asked for in the light it starts in,
and the shot after it takes after that end with the look on it. Beams, glows, flashes and impacts are drawn by the edit too (tools/light.py):
the rough frame comes without them, the words are what the beat has "filmed", and a request that names such light is refused. What isn't there
isn't named, since a model draws whatever is named: a door counts as there when this camera sees it on the map.
Write a beat's "what" so that it stands on its own, with names: a model doesn't know who "he" is.
A shot adds to them with "still_prompt" for its start and "end_prompt" for its end. In layout.json a person's "called"
is what prompts call them ("the small blue boy"), when their name makes a model draw somebody else. In cast.json their "wears" is what a
painter gets wrong about their clothes, as what is there: {"body": "bare arms and bare wrists", "feet": "bare ankles"}, the feet only
where they are in the picture.
Someone nobody may recognise yet has a "disguise" in cast.json, by pose: {"lying, mouth open": "the hill with the cave"}. In that pose
they are never named, and neither their sheet nor their state goes along. "parts" (["jaws"]) are the things of a beat's state that are
theirs: those aren't named either while they are out of sight.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
import grade  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import view  # noqa: E402
from images import Refused  # noqa: E402

FACE = 0.18  # of the picture's height: anyone smaller has no face to see
WEIGHT = "Whoever stands on the ground stands firmly on it: the earth, the grass or the water closes round their feet."
KEEP = ("Keep this frame exactly as it is: the same camera and the same framing, with nothing closer and nothing further away, and everything in "
        "the place at the same spot and just as big. Everyone stays at exactly the same place and exactly as big or as small as they are there, in "
        "the same pose, and faces the same way.")  # asked to paint a layout "as one finished picture", it moved the camera in
CHANGE = ("What has to change is how they are painted: the cut-outs are rough, lit flat and evenly, and look pasted on. Paint everyone anew, sharp "
          "and whole, as a part of this place, in its air and in its light")
DARK = ", and feet as dark as the ground they stand on"  # with a line of light under them they float


def on_them(plan, lay, beat, sight, unseen=()):
    """{who: what has to be seen on them in a beat}, in the words of a request: the dust, damage and tiredness on everyone in `sight` who isn't just a
    dark shape there. Whatever names somebody who isn't in the picture is left out."""
    return {who: renamed(how, lay) for who, how in beats.on_them(plan)[beat["id"]].items()
            if who in sight and not sight[who]["dark"] and not any(names(lay, other, how) for other in unseen)}


def name_of(frame):
    return frame["shot"] + ("" if frame["which"] == "start" else "_" + frame["which"])


def called(lay, who):
    man = lay["people"][who]
    return man.get("called", man["name"])


def renamed(text, lay):
    """A text with everyone's name changed into what prompts call them."""
    for man in lay["people"].values():
        if man.get("called"):
            first, rest = man["name"][0], man["name"][1:]
            text = re.sub(rf"(^|[.!?:]\s+)?\b[{first.upper()}{first.lower()}]{re.escape(rest)}\b",
                          lambda m: (m[1] or "") + (man["called"][:1].upper() + man["called"][1:] if m[1] is not None else man["called"]), text)
    return text


def listed(names):
    names = list(names)
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}" if names else "nobody"


def first_up(words):
    return words[:1].upper() + words[1:]


def names(lay, who, text):
    """Does a text name someone? A painter paints whatever is named, wanted or not."""
    man = lay["people"][who]
    return any(re.search(rf"\b{re.escape(re.sub(r'^(the|a|an) ', '', n, flags=re.I))}\b", text, re.I) for n in {man["name"], called(lay, who)})


def in_sight(show, lay, plan, frame):
    """{who: how they stand in the picture} for everyone of whom something can be seen in one of the plan's pictures."""
    return view.glimpsed(show, view.figures(show, lay, plan, frame))


def request(show, ep, name, rough=False):
    """(prompt, [pictures]) for one keyframe, by its name. Refused if there is nothing to make. With `rough`, a picture that isn't
    painted yet is there as its rough frame: such a request is only for reading."""
    show, ep = Path(show), Path(ep)
    lay, plan, cast = layout.opened(show, ep)
    frames = beats.stills(plan)
    at = next((n for n, f in enumerate(frames) if name_of(f) == name), None)
    if at is None:
        raise Refused(f"the plan has no keyframe '{name}'")
    frame = beats.as_filmed(frames[at])
    if frame["same"]:
        raise Refused(f"{name} is the picture {name_of({'shot': frame['same'][0], 'which': frame['same'][1]})}: the shot goes on from it")
    drawn = layout.picture(ep, frame)
    if not drawn.is_file():
        raise Refused(f"{name}: its rough frame isn't drawn yet (layout.py draw)")
    shot, takes, film = beats.shot_of(plan, frame["shot"]), images.load_takes(ep), frame["shot"] != beats.THUMBNAIL
    if beats.stray(plan, frame["shot"]):
        raise Refused("; ".join(beats.stray(plan, frame["shot"])))
    by_id = {b["id"]: b for b in plan["beats"]}
    beat = by_id[frame["beat"]]
    lit = by_id[frames[at - 1]["beat"]] if frame["filmed"] else beat  # the light of its start, if the edit is to turn it
    place = lay["places"][beat["place"]]
    pictures, notes = [drawn], []

    def still(f):
        picked = images.keyframe(takes, f)
        return grade.shown(show, f, picked) if picked else layout.picture(ep, f if f["look"] else beats.as_filmed(f)) if rough else None

    def attach(path, note):
        if path not in pictures:
            pictures.append(path)
            notes.append(f"picture {len(pictures)} is {note}")
        return pictures.index(path) + 1

    shown, before, earlier = in_sight(show, lay, plan, frame), frames[at - 1] if at else None, {}
    waits = [called(lay, who) for who in sorted(shown) if shown[who]["waits"]]
    if waits and not rough:
        raise Refused(f"{name}: {listed(waits)} {'is' if len(waits) == 1 else 'are'} only a stand-in in it: have the sheet made, cut the pose out of "
                      "it (layout.py cut), put its 'file' into the layout, and draw that again")
    if not film:
        before = next((f for f in frames[:-1] if f["beat"] == frame["beat"]), None)

    came = lay["places"][by_id[before["beat"]]["place"]] if before else place  # a shot can begin in one place and end in another

    def alike():  # is the light the same in the picture before: the cameras', and on everyone who is in both
        eyes = [view.camera(place, f["camera"]) for f in (before, frame)]
        return all(eyes[0].get(key) == eyes[1].get(key) for key in ("against", "light")) and all(
            shown[who]["dark"] == earlier[who]["dark"] for who in shown if who in earlier)
    if frame["which"] == "end":
        if not still(before):
            raise Refused(f"{name}: pick the shot's start still first, since the end is made from it")
        earlier = in_sight(show, lay, plan, before)
        if came is not place:
            if set(earlier) & set(shown):
                attach(still(before), "how this shot starts, in another place: take from it only how everyone looks and what they wear, "
                                      "never its place or its light")
        else:
            since = [what for what, true in (
                ("the camera moved", view.travel(place, before["camera"], frame["camera"]).startswith("moves")),
                ("the light turned", not alike())) if true]
            attach(still(before), "how this shot starts, a moment earlier" + (f", before {listed(since)}" if since else "")
                   + (": the same place, light, clothes and colours" if alike() else ": the same place, clothes and dust"))
    elif before and before["beat"] == frame["beat"] and still(before):
        earlier = in_sight(show, lay, plan, before)
        attach(still(before), f"the same moment {'seen from another side' if film else 'in the film'}"
               + (": the same light, clothes, dust and damage" if alike()
                  else ", in another light: take from it only what they do and what they wear"))
    camera, people = view.camera(place, frame["camera"]), view.figures(show, lay, plan, frame)
    feet = {f["who"]: bool(f["ground"]) for f in people if f["stands"] and 0 < f["stands"][0] < 1 and 0 < f["stands"][1] < 1}
    order = [w for w in shot.get("cast", []) if w in shown] + [w for w in shown if w not in shot.get("cast", [])]
    # someone nobody may recognise yet, such as a demon that looks like a hill: painted as that, and never named
    poses = {w: frame["poses"].get(w) or beat["who"][w].get("pose") for w in order}
    veiled = {w: cast[w]["disguise"][poses[w]] for w in order if poses[w] in cast[w].get("disguise", {})}
    order = [w for w in order if w not in veiled]
    unseen = [w for w in lay["people"] if w not in order]
    said, marked = [], on_them(plan, lay, beat, shown, unseen)
    for who in order:
        now, face = beat["who"][who], cast[who].get("expressions", {}).get(beat["who"][who].get("face"))
        if not shown[who]["dark"]:
            attach(show / (shown[who]["sheet"] or cast[who]["sheet"]), f"the sheet of {called(lay, who)}")
        words, dark = [f"the {prop} {where}" for prop, where in now.get("props", {}).items()], DARK if feet.get(who) else ""
        words += [worn for part, worn in cast[who].get("wears", {}).items() if part != "feet" or who in feet]
        words += [marked[who]] if who in marked else []
        if shown[who]["dark"] and not shown[who]["dim"]:
            words = ["only a dark shape against the light, with a bright edge" + dark]
        elif shown[who]["back"]:
            words.insert(0, "seen from behind")
        elif not view.face_shows(shown[who]):
            words.insert(0, "only the part of them that the first picture shows")
        elif now.get("faces") != "away" and now["face"] != beats.FACELESS:
            big = face and shown[who]["box"][3] >= FACE and not shown[who]["dark"]
            words.insert(0, now["face"] + (
                f", with exactly the face of picture {attach(show / face, f'the face {called(lay, who)} makes')}" if big else ""))
        if shown[who]["dim"]:
            words.insert(0, "as dark as in the first picture, nearly black against the bright sky, because the sun stands right behind: the colours "
                            "can only just be made out, with a thin bright edge along the head and the back" + dark)
        if words:
            said.append(f"{first_up(called(lay, who))}: {'; '.join(words)}.")
    refs = shot.get("still_refs", [])
    for ref in refs.get(frame["which"], []) if isinstance(refs, dict) else refs:
        attach(show / ref, "another picture of the same things: keep to how they look")
    sun = view.light(place, camera)
    shapes = view.seen_effects(view.effects(show, lay, beat, bare=True), place, camera, people)
    if not camera["picture"]:
        for ref in place.get("pictures", []):
            attach(show / ref, "the real place: the first picture has only plain shapes for it. Take from it what the place looks like, "
                               "never its framing")
    # to name a thing is to ask for it: so nothing of what isn't there or in view, and of the hidden only those whom the picture before shows
    hidden = [f"{called(lay, who)} ({now['hidden']})" for who, now in beat["who"].items() if "hidden" in now and who in earlier]
    state = ", ".join(f"{thing} {how}" for thing, how in beats.things(plan, beat).items()
                      if how != "none" and view.shows_thing(camera, place, thing)
                      and not veiled and not any(names(lay, w, f"{thing} {how}") or thing in cast[w].get("parts", []) for w in unseen if w in cast))
    light, moment = view.lit_by(place, lit, frame["camera"]), beats.says(shot, frame["which"], beat, filmed=True)
    if sun and any(names(lay, w, light) for w in unseen):
        light = ""  # it names someone who isn't there, and where the sun stands is said anyway
    for who, words in veiled.items():
        moment = re.sub(re.escape(lay["people"][who]["name"]), words, moment, flags=re.I)
    extra = shot.get("end_prompt" if frame["which"] == "end" else "still_prompt", "")
    prompt = " ".join(filter(None, [
        "Finish the first attached picture. It is one frame of a film, put together roughly: "
        f"{'the place in it is painted already' if camera['picture'] else 'the place in it is drawn in plain shapes'}, and everyone in it is a "
        "cut-out, pasted on top. " + KEEP, CHANGE + ("." if sun else ", with soft shadows where they stand."),
        f"The light: {light}." if light else "", view.lit(sun, bool(feet), camera.get("against")),
        f"The coloured shapes in the picture stand for {listed(shapes)}: paint the real thing." if shapes else "",
        renamed(f"The moment: {moment} {extra.strip()}".strip(), lay),
        WEIGHT if any(feet.values()) else "",
        f"The state of things: {state}." if state else "",
        *said,
        (f"In the picture: {listed(called(lay, w) for w in order)}, and nobody else" if order else "In the picture: the place alone, with no person "
         "and no animal in it")
        + (f". Out of sight, so not in the picture at all: {listed(hidden)}." if hidden else "."),
        f"The other pictures: {'; '.join(notes)}. They only show how things look: never copy their background or their layout." if notes else "",
        plan["style"].strip()]))
    gone = [p.relative_to(show).as_posix() for p in pictures if not p.is_file()]
    if gone and not rough:
        raise Refused(f"{name}: not made yet, and it is sent along: {', '.join(gone)}")
    return prompt, pictures


def main(argv):
    rough, argv = "--rough" in argv, [a for a in argv if a != "--rough"]
    if len(argv) not in (3, 4):
        print("usage: keyframes.py SHOW_DIR EPISODE_DIR [NAME] [--rough]")
        return 2
    try:
        if rough or argv[3:]:
            plan = layout.opened(argv[1], argv[2])[1]
            for name in argv[3:] or [name_of(f) for f in beats.stills(plan) if not f["same"]]:
                prompt, pictures = request(argv[1], argv[2], name, rough)
                print("\n".join([f"== {name}"] * (not argv[3:]) + ["attach: " + ", ".join(map(str, pictures)), "prompt: " + prompt]))
            return 0
        plan, takes = layout.opened(argv[1], argv[2])[1], images.load_takes(argv[2])
        for f in beats.stills(plan):
            print(f"{name_of(f):9} {f['beat']:4} " + (f"the same picture as {name_of(dict(zip(('shot', 'which'), f['same'])))}" if f["same"]
                                                      else images.keyframe(takes, f) or "not picked yet"))
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
