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
3. the sheet of everyone in the picture, and the face they make, from their expression sheet, if it is big enough to see;
4. the shot's "still_refs", and the place's "pictures" (layout.json) when its camera has no picture of it.

With --rough, the rough frame of a picture stands in for its still until that is picked, for one request or for all of them.

The words come from the beat: what happens (or what the shot "shows" of it, if that is less), the light, the state of things,
what each one holds, the face they make if it is in the picture, and who has just gone out of sight; and from the map: where the
sun stands for this camera, and what it does to everyone. What isn't there isn't named, since a model draws whatever is named.
Write a beat's "what" so that it stands on its own, with names: a model doesn't know who "he" is.
A shot adds to them with "still_prompt" for its start and "end_prompt" for its end. In layout.json a person's "called"
is what prompts call them ("the small blue boy"), when their name makes a model draw somebody else.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import view  # noqa: E402
from images import Refused  # noqa: E402

FACE = 0.18  # of the picture's height: anyone smaller has no face to see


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


def in_sight(show, lay, plan, frame):
    """{who: how they stand in the picture} for everyone of whom something can be seen in one of the plan's pictures."""
    return view.glimpsed(show, view.figures(show, lay, plan, frame))


def request(show, ep, name, rough=False):
    """(prompt, [pictures]) for one keyframe, by its name. Refused if there is nothing to make. With `rough`, a picture that isn't
    painted yet is there as its rough frame: such a request is only for reading."""
    show, ep = Path(show), Path(ep)
    lay, plan, cast = layout.opened(show, ep)
    frames = beats.stills(plan)
    frame = next((f for f in frames if name_of(f) == name), None)
    if not frame:
        raise Refused(f"the plan has no keyframe '{name}'")
    if frame["same"]:
        raise Refused(f"{name} is the picture {name_of({'shot': frame['same'][0], 'which': frame['same'][1]})}: the shot goes on from it")
    drawn = layout.picture(ep, frame)
    if not drawn.is_file():
        raise Refused(f"{name}: its rough frame isn't drawn yet (layout.py draw)")
    shot, takes, film = beats.shot_of(plan, frame["shot"]), images.load_takes(ep), frame["shot"] != beats.THUMBNAIL
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    place = lay["places"][beat["place"]]
    pictures, notes = [drawn], []

    def still(f):
        picked = images.keyframe(takes, f)
        return show / picked if picked else layout.picture(ep, f) if rough else None

    def attach(path, note):
        if path not in pictures:
            pictures.append(path)
            notes.append(f"picture {len(pictures)} is {note}")
        return pictures.index(path) + 1

    before, earlier = frames[frames.index(frame) - 1] if frames.index(frame) else None, {}
    if not film:
        before = next((f for f in frames[:-1] if f["beat"] == frame["beat"]), None)
    if frame["which"] == "end":
        if not still(before):
            raise Refused(f"{name}: pick the shot's start still first, since the end is made from it")
        attach(still(before), "how this shot starts, a moment earlier" + (", before the camera moved" if before["camera"] != frame["camera"] else "")
               + ": the same place, light, clothes and colours")
        earlier = in_sight(show, lay, plan, before)
    elif before and before["beat"] == frame["beat"] and still(before):
        into_the_sun = [view.camera(place, f["camera"]).get("against", False) for f in (before, frame)]
        attach(still(before), f"the same moment {'seen from another side' if film else 'in the film'}"
               + (": the same light, clothes, dust and damage" if into_the_sun[0] == into_the_sun[1]
                  else " and in another light: take from it only what they do and what they wear"))
        earlier = in_sight(show, lay, plan, before)
    shown = in_sight(show, lay, plan, frame)
    order = [w for w in shot.get("cast", []) if w in shown] + [w for w in shown if w not in shot.get("cast", [])]
    said = []
    for who in order:
        now, face = beat["who"][who], cast[who].get("expressions", {}).get(beat["who"][who].get("face"))
        attach(show / cast[who]["sheet"], f"the sheet of {called(lay, who)}")
        words = [f"the {prop} {where}" for prop, where in now.get("props", {}).items()]
        if shown[who]["dark"]:
            words = ["only a dark shape against the light, with a bright edge"]
        elif shown[who]["back"]:
            words.insert(0, "seen from behind")
        elif not view.face_shows(shown[who]):
            words.insert(0, "only the part of them that the first picture shows")
        elif now.get("faces") != "away":
            big = face and shown[who]["box"][3] >= FACE
            words.insert(0, now["face"] + (f", with exactly the face of picture {attach(show / face, f'the face {called(lay, who)} makes')}" if big else ""))
        if words:
            said.append(f"{first_up(called(lay, who))}: {'; '.join(words)}.")
    for ref in shot.get("still_refs", []):
        attach(show / ref, "another picture of the same things: keep to how they look")
    camera, people = view.camera(place, frame["camera"]), view.figures(show, lay, plan, frame)
    sun = view.light(place, camera)
    feet = any(f["stands"] and 0 < f["stands"][0] < 1 and 0 < f["stands"][1] < 1 for f in people)
    shapes = view.seen_effects(view.effects(show, lay, beat), place, camera, people)
    if not camera["picture"]:
        for ref in place.get("pictures", []):
            attach(show / ref, "the real place: the first picture has only plain shapes for it. Take from it what the place looks like, "
                               "never its framing")
    # to name a thing is to ask for it: so nothing of what isn't there, and of the hidden only those whom the picture before shows
    hidden = [f"{called(lay, who)} ({now['hidden']})" for who, now in beat["who"].items() if "hidden" in now and who in earlier]
    state = ", ".join(f"{thing} {how}" for thing, how in beat.get("state", {}).items() if how != "none")
    extra = shot.get("end_prompt" if frame["which"] == "end" else "still_prompt", "")
    prompt = " ".join(filter(None, [
        "One single full-frame picture, not a reference sheet. The first attached picture is a rough layout made of cut-outs: keep "
        "its framing, and everyone's exact place, size, pose and the way they face. Paint it as one finished picture, in which "
        f"everyone stands in the same air and the same light as the place around them{'' if sun else ', with soft shadows where they stand'}."
        + (f" The coloured shapes in it stand for {listed(shapes)}: paint the real thing." if shapes else ""),
        renamed(f"The moment: {beats.says(shot, frame['which'], beat)} {extra.strip()}".strip(), lay),
        f"The light: {beat['light'].strip()}.", view.lit(sun, feet, camera.get("against")), f"The state of things: {state}." if state else "",
        *said,
        f"In the picture: {listed(called(lay, w) for w in order)}, and nobody else"
        + (f". Out of sight, so not in the picture at all: {listed(hidden)}." if hidden else "."),
        f"The other pictures: {'; '.join(notes)}. They only show how things look: never copy their background or their layout.",
        plan["style"].strip()]))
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
