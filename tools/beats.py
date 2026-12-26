"""The beats of a staged plan: who is where, facing what, holding what, at every moment a picture must show.

`tools/episode.py check` runs these checks. A plan has beats when the episode is made in stages (SPEC.md,
"Stages"): the pictures come first, and each one shows a beat. In episode.json:

    "beats": [{"id": "b1", "what": "The giant steps over the wall; the children run.",
               "place": "yard", "light": "morning sun, low, from the right", "state": {"door": "open"},
               "who": {"hero":  {"at": "roof_edge", "faces": "right", "pose": "sit", "face": "alarmed",
                                 "props": {"flute": "at his waist"}},
                       "child": {"hidden": "inside the hut", "shown": "b0"}},
               "contact": [["giant", "hero"]]}]

- "at" is a spot on the place's map (layout.json), "pose" one of the poses drawn there, "face" an expression
  on the character's sheet (cast.json). tools/layout.py checks those three. Whoever smiles while the threat of the plan's
  fight is there needs a "why" ("he dares it to come closer"). Someone drawn in one picture with another
  (three children huddled together) is "with" them, instead of "at" a spot of their own.
- Someone out of sight is "hidden": where they are, and "shown": the beat whose picture shows them going there.
- "contact" names the pairs that touch in this beat: a grab, a bite, a blow. Each is a person, a point of their pose
  ("giant.fist", from layout.json) or an effect of this beat ("the shield").
- "state" is whatever must not change by itself: a door, dust in the air, damage.

A shot says which beats it runs from and to, and through which camera: "beats": ["b1", "b2"], "camera": "main".
The first is its start still and the last its end still, so the end still of one shot and the start still of
the next show the same moment. A close-up may use another drawing of someone: "poses": {"hero": "closer"}, or
{"hero": ["closer", "closest"]} for its start and its end. Checked:

- every shot starts on the beat the one before ended on, unless something covers the change: a transition
  (a flash hides what no model can draw), or "gap", which says what happened in between;
- a prop or a state only changes inside a shot, where it can be seen, or under such a cover;
- contact happens on a picture: the beat is the first or last of a shot that shows both;
- nobody vanishes: whoever was there in the last beat is still there, or hidden, and was seen going there;
- a shot has an end still, unless "no_end" says why its ending doesn't matter;
- a move the models can't do (a somersault, a flip, a tumble, two who grapple) is filmed by a person first
  ("move"), or "split" says how a cut or a flash hides its middle.
"""

import re

COVERS = "transition", "gap"
HEARD = 0.35  # seconds: how far from a contact its sound may be
HARD = re.compile(r"\b(somersault\w*|cartwheel\w*|back-?flip\w*|flips?|flipping|tumbl\w+|grappl\w+|wrestl\w+)\b", re.I)


def seen(now):
    """Is someone in sight in a beat: at a spot of their own, or drawn with someone who is?"""
    return "at" in now or "with" in now


def ends(shot):
    """(first beat, last beat) of a shot, by id; the same one twice when it holds a single beat."""
    named = shot.get("beats") or [None]
    return named[0], named[-1]


def poses(shot, end):
    """The drawings a shot uses in place of the beat's own ({person: pose}), at its start (0) or its end (-1)."""
    return {who: pose if isinstance(pose, str) else pose[end] for who, pose in shot.get("poses", {}).items()}


def frames(plan):
    """Every picture the plan needs, in order: its shot, which end of it, its beat and camera, and the picture
    it repeats, if the shot goes straight on from the last one through the same camera."""
    out, last = [], None
    for shot in plan["shots"]:
        if not shot.get("beats"):
            last = None
            continue
        first, final = ends(shot)
        start = {"shot": shot["id"], "which": "start", "beat": first, "camera": shot.get("camera"), "same": None,
                 "poses": poses(shot, 0)}
        if last and not any(shot.get(k) for k in COVERS) and (last["beat"], last["camera"]) == (first, start["camera"]):
            start["same"] = last["same"] or (last["shot"], last["which"])
        out.append(start)
        last = None
        if not shot.get("no_end"):
            last = {**start, "which": "end", "beat": final, "same": None, "poses": poses(shot, -1)}
            out.append(last)
    return out


def changed(before, after):
    """What is different between two beats that ought to be the same moment: props and states, as text."""
    out = [f"{thing} goes from {before['state'][thing]} to {now}"
           for thing, now in after.get("state", {}).items() if before.get("state", {}).get(thing, now) != now]
    for who, now in after.get("who", {}).items():
        then = before.get("who", {}).get(who, {}).get("props", {})
        out += [f"{who}'s {prop} goes from {then[prop]} to {where}"
                for prop, where in now.get("props", {}).items() if then.get(prop, where) != where]
    return out


def each(beat, order, by_id, cast):
    """What is wrong with one beat by itself."""
    bid, out = beat.get("id"), []
    out += [f"{bid}: needs '{key}'" for key in ("what", "place", "light", "who") if not beat.get(key)]
    for who, now in (beat.get("who") or {}).items():
        if who not in cast:
            out.append(f"{bid}: '{who}' is not in the cast")
        if "hidden" not in now:
            out += [f"{bid}: {who} needs '{key}'" for key in (("face",) if "with" in now else ("at", "faces", "face"))
                    if not now.get(key)]
            continue
        shown = by_id.get(now.get("shown"))
        if not str(now["hidden"] or "").strip() or not shown:
            out.append(f"{bid}: {who} is hidden, so say where, and in 'shown' the beat that shows them going there")
        elif order.index(shown["id"]) >= order.index(bid):
            out.append(f"{bid}: {who} is hidden, but {shown['id']}, which should show them going there, isn't earlier")
        elif not seen(shown.get("who", {}).get(who, {})):
            out.append(f"{bid}: {who} is hidden, but {shown['id']} doesn't show them going there")
    for pair in beat.get("contact", []):
        out += [f"{bid}: {who} touches someone, but the beat doesn't say where {who} is"
                for who in pair if who not in {e.get("what") for e in beat.get("effects", [])}
                and not seen((beat.get("who") or {}).get(who.partition(".")[0], {}))]
    return out


def silent(plan):
    """The contacts at which no effect is heard: a check of the sound stage, as lines of text."""
    touch, heard, at, moments = {b["id"]: b["contact"][0] for b in plan["beats"] if b.get("contact")}, [], 0.0, {}
    for shot in plan["shots"]:
        heard += [at + s["at"] for s in shot.get("sounds", [])]
        for beat, when in zip(ends(shot), (at, at + shot["seconds"])):
            if beat in touch:
                moments.setdefault(beat, []).append(when)
        at += shot["seconds"]
    return [f"{beat}: {' and '.join(touch[beat])} touch at {when[0]:.1f} s, and no effect is heard there: put one in the shot's 'sounds'"
            for beat, when in moments.items() if not any(abs(h - w) <= HEARD for h in heard for w in when)]


def problems(plan):
    """Everything wrong with the beats and with how the shots use them, as lines of text."""
    if "beats" not in plan:
        return []
    out, order = [], [b.get("id") for b in plan["beats"]]
    by_id, cast = {b.get("id"): b for b in plan["beats"]}, {c.get("id") for c in plan["cast"]}
    out += [f"{b}: two beats have this id" for b in dict.fromkeys(order) if order.count(b) > 1]
    for beat in plan["beats"]:
        out += each(beat, order, by_id, cast)
    pictured, last = {f["beat"] for f in frames(plan)}, None
    for shot in plan["shots"]:
        sid, covered = shot.get("id"), any(shot.get(k) for k in COVERS)
        if shot.get("made_in", "video") != "video":
            last = None
            continue
        hard = HARD.search(f"{shot.get('picture') or ''} {shot.get('video_prompt') or ''}")
        if hard and "move" not in shot and not shot.get("split"):
            out.append(f"{sid}: asks for '{hard.group(0)}', which the model can't do convincingly: have a person film the "
                       "move, or split the shot and say in 'split' how a cut or a flash hides it")
        if shot.get("ambience"):
            out.append(f"{sid}: uses its take's own sound, but in an episode made in stages every sound is built in the sound "
                       "stage: take 'ambience' out, and use 'sounds' and 'beds'")
        first, final = ends(shot)
        unknown = [b for b in shot.get("beats") or ["(none named)"] if b not in by_id]
        if unknown or not shot.get("camera"):
            out.append(f"{sid}: needs its beats and a camera" + (f"; there is no beat {unknown[0]}" if unknown else ""))
            last = None
            continue
        if order.index(final) < order.index(first):
            out.append(f"{sid}: its last beat, {final}, comes before its first, {first}")
        if last and last != first and not covered:
            out.append(f"{sid}: starts on {first}, but the shot before ended on {last}: start on the same beat, or say "
                       "in 'gap' what happened in between")
        if last and not covered:
            out += [f"{sid}: {what} at the cut, where nobody sees it happen" for what in changed(by_id[last], by_id[first])]
        last = final
    used = {b for shot in plan["shots"] for b in shot.get("beats", [])}
    out += [f"{b}: no shot starts or ends on it" for b in by_id if b not in used]
    for before, beat in zip(plan["beats"], plan["beats"][1:]):
        if beat.get("place") == before.get("place"):
            out += [f"{beat['id']}: {who} was there in {before['id']} and is gone: say where they are, or that they are hidden"
                    for who, then in before.get("who", {}).items() if seen(then) and who not in beat.get("who", {})]
    for beat in plan["beats"]:
        if beat.get("contact") and beat["id"] in used - pictured:
            out.append(f"{beat['id']}: {' and '.join(beat['contact'][0])} touch here, so its shot needs an end still")
    return out
