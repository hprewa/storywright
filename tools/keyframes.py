"""Write the request for each keyframe of a staged episode: the words, and the pictures that go with them.

    python3 tools/keyframes.py SHOW_DIR EPISODE_DIR              # every picture the plan needs, and whether it is picked
    python3 tools/keyframes.py SHOW_DIR EPISODE_DIR s08_end      # the request for one

A shot's start still is called by the shot's id (s08), its end still by the id with "_end" (s08_end). images.py sends the
request on the API route; cards.py prints it as a card for the hand route. Nobody writes it by hand, so that no picture is
ever made from words alone. It has, in this order:

1. the rough frame (tools/layout.py): the framing, and everyone's place, size and pose;
2. what must look the same: for an end still, the shot's own start still; for a start still, the end still of the shot
   before, when it shows the same moment from another side;
3. the sheet of everyone in the picture, and the face they make, from their expression sheet, if it is big enough to see;
4. the shot's "still_refs", and the place's "pictures" (layout.json) when its camera has no picture of it.

The words come from the beat: what happens, the light, the state of things, what each one holds and who is out of sight.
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
    return frame["shot"] + ("_end" if frame["which"] == "end" else "")


def called(lay, who):
    man = lay["people"][who]
    return man.get("called", man["name"])


def renamed(text, lay):
    """A text with everyone's name changed into what prompts call them."""
    for man in lay["people"].values():
        if man.get("called"):
            text = re.sub(rf"(^|[.!?:]\s+)?\b{re.escape(man['name'])}\b",
                          lambda m: (m[1] or "") + (man["called"][:1].upper() + man["called"][1:] if m[1] is not None else man["called"]), text)
    return text


def listed(names):
    names = list(names)
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}" if names else "nobody"


def request(show, ep, name):
    """(prompt, [pictures]) for one keyframe, by its name. Refused if there is nothing to make."""
    show, ep = Path(show), Path(ep)
    lay, plan, cast = layout.opened(show, ep)
    frames = beats.frames(plan)
    frame = next((f for f in frames if name_of(f) == name), None)
    if not frame:
        raise Refused(f"the plan has no keyframe '{name}'")
    if frame["same"]:
        raise Refused(f"{name} is the picture {name_of({'shot': frame['same'][0], 'which': frame['same'][1]})}: the shot goes on from it")
    rough = layout.picture(ep, frame)
    if not rough.is_file():
        raise Refused(f"{name}: its rough frame isn't drawn yet (layout.py draw)")
    shot, takes = next(s for s in plan["shots"] if s["id"] == frame["shot"]), images.load_takes(ep)
    beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
    place = lay["places"][beat["place"]]
    pictures, notes = [rough], []

    def attach(path, note):
        if path not in pictures:
            pictures.append(path)
            notes.append(f"picture {len(pictures)} is {note}")
        return pictures.index(path) + 1

    before = frames[frames.index(frame) - 1] if frames.index(frame) else None
    if frame["which"] == "end":
        start = images.keyframe(takes, before)
        if not start:
            raise Refused(f"{name}: pick the shot's start still first, since the end is made from it")
        attach(show / start, "how this shot starts, a moment earlier: the same place, light, clothes and colours")
    elif before and before["beat"] == frame["beat"] and images.keyframe(takes, before):
        attach(show / images.keyframe(takes, before), "the same moment seen from another side: the same light, clothes, dust and damage")
    shown = {f["who"]: f for f in view.figures(show, lay, plan, frame) if view.inside(f["box"]) > 0.02}
    order = [w for w in shot.get("cast", []) if w in shown] + [w for w in shown if w not in shot.get("cast", [])]
    said = []
    for who in order:
        now, face = beat["who"][who], cast[who].get("expressions", {}).get(beat["who"][who].get("face"))
        attach(show / cast[who]["sheet"], f"the sheet of {called(lay, who)}")
        words = [f"the {prop} {where}" for prop, where in now.get("props", {}).items()]
        if now.get("faces") != "away":
            big = face and shown[who]["box"][3] >= FACE
            words.insert(0, now["face"] + (f", with exactly the face of picture {attach(show / face, f'the face {called(lay, who)} makes')}" if big else ""))
        if words:
            said.append(f"{called(lay, who)[:1].upper()}{called(lay, who)[1:]}: {'; '.join(words)}.")
    for ref in shot.get("still_refs", []):
        attach(show / ref, "another picture of the same things: keep to how they look")
    camera = view.camera(place, frame["camera"])
    if not camera["picture"]:
        for ref in place.get("pictures", []):
            attach(show / ref, "the real place: the first picture has only plain shapes for it. Take from it what the place looks like, "
                               "never its framing")
    hidden = [f"{called(lay, who)} ({now['hidden']})" for who, now in beat["who"].items() if "hidden" in now and who in lay["people"]]
    state = ", ".join(f"{thing} {how}" for thing, how in beat.get("state", {}).items())
    extra = shot.get("end_prompt" if frame["which"] == "end" else "still_prompt", "")
    prompt = " ".join(filter(None, [
        "One single full-frame picture, not a reference sheet. The first attached picture is a rough layout made of cut-outs: keep "
        "its framing, and everyone's exact place, size, pose and the way they face. Paint it as one finished picture: one light on "
        "everyone, soft shadows where they stand, no cut-out edges.",
        renamed(f"The moment: {beat['what'].strip()} {extra.strip()}".strip(), lay),
        f"The light: {beat['light'].strip()}." + (f" The state of things: {state}." if state else ""),
        *said,
        f"In the picture: {listed(called(lay, w) for w in order)}, and nobody else"
        + (f". Out of sight, so not in the picture at all: {listed(hidden)}." if hidden else "."),
        f"The other pictures: {'; '.join(notes)}. They only show how things look: never copy their background or their layout.",
        plan["style"].strip()]))
    return prompt, pictures


def main(argv):
    if len(argv) not in (3, 4):
        print("usage: keyframes.py SHOW_DIR EPISODE_DIR [NAME]")
        return 2
    try:
        if len(argv) == 4:
            prompt, pictures = request(*argv[1:])
            print("\n".join(["attach: " + ", ".join(map(str, pictures)), "prompt: " + prompt]))
            return 0
        plan, takes = layout.opened(argv[1], argv[2])[1], images.load_takes(argv[2])
        for f in beats.frames(plan):
            print(f"{name_of(f):9} {f['beat']:4} " + (f"the same picture as {name_of(dict(zip(('shot', 'which'), f['same'])))}" if f["same"]
                                                      else images.keyframe(takes, f) or "not picked yet"))
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
