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
- "hear" is what we hear from this beat on: a line, the music, the key sounds. tools/hear.py says how, and checks it.

A shot says which beats it runs from and to, and through which camera: "beats": ["b1", "b2"], "camera": "main".
The first is its start still and the last its end still, so the end still of one shot and the start still of
the next show the same moment. A long shot may name the moments on the way too: ["b1", "b2", "b3"]. A camera that moves
is two of them, "camera": ["wide", "closer"]: where it starts and where it ends. A close-up may use another drawing of
someone: "poses": {"hero": "closer"}, or {"hero": ["closer", "closest"]} for its start and its end. Whoever is only a dark
shape against the light in a shot is named in "dark": ["giant"]. A picture that has only a part of its beat in it says so in words of
its own, or whatever the beat names is painted into it: "shows": {"start": "A shadow falls over the hero."}, or "end", or "middle"
for a moment on the way (then "middle 2"). A picture is about the first in the shot's "cast". A camera that goes from one person to
another says so: "about": {"end": "hero"}. If the light turns while it stands still, two cameras with one view say from what to what, and
the edit turns it, with a "grade" (tools/grade.py): the shot is painted and filmed in the light of the first.

A join that nobody should see is marked on the shot it leads into, with what hides it: "continuous": "dust rolls across the lens". That
shot goes on from the end still of the one before, so the two share one still, one beat and one camera, and the film must show no cut there.

What happens between its beats a shot says itself, for the rough cut, the take and whoever looks at the plan (tools/moves.py):

    "does": {"hero": "ducks under the hand", "giant": "swings down and misses"}, "reacts_to": "the hand coming down"

"does" is what everyone in it does, in ten words at most, because the rough cut puts them on the screen; a shot with more than two beats
can give a list, one text for each step from beat to beat. "reacts_to" is what a camera that moves answers. "beat_times": [0, 1.2, 4] says
when each beat is reached, in seconds from the cut (evenly spread, if it isn't said): the first one holds until its time, and the last from
its time on. "camera_times": [3, 6] says from when to when the camera moves; without it, it moves all through the shot.

The picture that people will choose the film by may be a still of its own, which is in no shot: "thumbnail": {"beat": "b3",
"camera": "poster", "cast": ["hero", "giant"], "poses": {"hero": "turned"}, "shows": "The hero stands up to the giant."}. It is drawn,
checked, asked for and approved like the stills of a shot. Checked:

- every shot starts on the beat the one before ended on, unless something covers the change: a transition
  (a flash hides what no model can draw), or "gap", which says what happened in between;
- a prop or a state only changes inside a shot, where it can be seen, or under such a cover;
- contact happens on a picture: the beat is the first or last of a shot that shows both;
- nobody vanishes: whoever was there in the last beat is still there, or hidden, and was seen going there;
- a shot has an end still, unless "no_end" says why its ending doesn't matter;
- a move the models can't do (a somersault, a flip, a tumble, two who grapple) is filmed by a person first
  ("move"), or "split" says how a cut or a flash hides its middle;
- a continuous join goes on from the end still before it, through the same camera, with no transition and no gap;
- the cuts don't come at an even beat: with eight shots or more, one of them is at least twice as long as most. Shots joined
  by continuous joins count as one long shot.
"""

import re
import statistics

COVERS = "transition", "gap"
HEARD = 0.35  # seconds: how far from a contact its sound may be
MANY, LONG = 8, 2  # from so many shots on, one of them lasts so many times as long as the middle one
THUMBNAIL = "thumbnail"  # what its picture is called, among those of the shots
SHORT = 10  # words, for what someone does in a shot: it goes on the screen
HARD = re.compile(r"\b(somersault\w*|cartwheel\w*|back-?flip\w*|flips?|flipping|tumbl\w+|grappl\w+|wrestl\w+)\b", re.I)


def seen(now):
    """Is someone in sight in a beat: at a spot of their own, or drawn with someone who is?"""
    return "at" in now or "with" in now


def ends(shot):
    """(first beat, last beat) of a shot, by id; the same one twice when it holds a single beat."""
    named = shot.get("beats") or [None]
    return named[0], named[-1]


def camera(shot, end):
    """The name of the camera a shot is seen through at its start (0) or its end (-1)."""
    named = shot.get("camera")
    return (named or [None])[end] if isinstance(named, list) else named


def seen_through(shot):
    """Does a shot name its camera, or the two that it moves between?"""
    named = shot.get("camera")
    both = named if isinstance(named, list) else [named, named]
    return len(both) == 2 and all(isinstance(name, str) and name for name in both)


def poses(shot, end):
    """The drawings a shot uses in place of the beat's own ({person: pose}), at its start (0) or its end (-1)."""
    return {who: pose if isinstance(pose, str) else pose[end] for who, pose in shot.get("poses", {}).items()}


def times(shot):
    """When a shot reaches each of its beats, in seconds from the cut."""
    named = shot["beats"]
    return shot.get("beat_times") or [shot["seconds"] * n / max(1, len(named) - 1) for n in range(len(named))]


def does(shot, who, step=None):
    """What someone does in a shot, in words, or in one step of it, from beat to beat; "" if the plan doesn't say."""
    says = shot.get("does", {}).get(who, "")
    if isinstance(says, list):
        return ", then ".join(says) if step is None else says[step] if step < len(says) else ""
    return says


def on_the_way(n):
    """What the nth picture between the start and the end of a shot is called."""
    return "middle" if n == 1 else f"middle {n}"


def about(shot, which):
    """Whom one picture of a shot is about: the first in its cast, unless it says someone else."""
    return shot.get("about", {}).get(which) or next(iter(shot.get("cast", [])), None)


def says(shot, which, beat):
    """One picture of a shot in words: the beat's own, or the shot's, if it "shows" only a part of that beat."""
    return (shot.get("shows", {}).get(which) or beat["what"]).strip()


def look(shot):
    """The look that the edit puts on a shot, so that its light turns ("grade"), or None."""
    grade = shot.get("grade")
    return grade.get("look") if isinstance(grade, dict) else None


def picture(shot, which, beat, end):
    """One picture of a shot, at its start (0) or its end (-1)."""
    put_on = look(shot) if end else None
    return {"shot": shot["id"], "which": which, "beat": beat, "camera": camera(shot, end), "same": None,
            "poses": poses(shot, end), "dark": list(shot.get("dark", [])), "look": put_on, "filmed": camera(shot, 0) if put_on else None}


def as_filmed(frame):
    """A picture as it is painted and filmed: in the light that its shot starts in, if the edit turns that light."""
    return {**frame, "camera": frame["filmed"], "look": None} if frame["look"] else frame


def frames(plan, middle=False, filmed=False):
    """Every picture the plan needs, in order: its shot, which end of it, its beat and camera, and the picture
    it repeats, if the shot goes straight on from the last one through the same camera. With `middle`, the moments on the
    way too, seen as at the nearer end: a layout draws them for nothing, and nobody pays for a still of them. They are as the
    film shows them, or as they are `filmed`."""
    out, last = [], None
    for shot in plan["shots"]:
        named = shot.get("beats")
        if not named:
            last = None
            continue
        start = picture(shot, "start", named[0], 0)
        alike = ("beat", "camera") if shot.get("continuous") else ("beat", "camera", "poses", "dark", "look")
        if last and not any(shot.get(k) for k in COVERS) and all(last[k] == start[k] for k in alike):
            start["same"] = last["same"] or (last["shot"], last["which"])
        out.append(start)
        last = None
        if not shot.get("no_end"):
            for n, beat in enumerate(named[1:-1] if middle else [], 1):
                out.append(picture(shot, on_the_way(n), beat, 0 if 2 * n < len(named) - 1 else -1))
            last = picture(shot, "end", named[-1], -1)
            out.append(last)
    return [as_filmed(f) for f in out] if filmed else out


def spare(plan, sid):
    """Seconds filmed before a shot and after it, which the film doesn't use. None at a continuous join: there the one clip has to
    run on to the picture that the next one starts from, or the film would skip what lies between."""
    ids = [s["id"] for s in plan["shots"]]
    at = ids.index(sid)
    return (0 if plan["shots"][at].get("continuous") else 1,
            0 if at + 1 < len(ids) and plan["shots"][at + 1].get("continuous") else 1)


def poster(plan):
    """The thumbnail, if it is a still of its own, written like a shot that is one picture long; or None."""
    own = plan.get("thumbnail")
    return {**own, "id": THUMBNAIL, "beats": [own.get("beat")], "shows": {"start": own.get("shows")}} if isinstance(own, dict) else None


def stills(plan, middle=False, filmed=False):
    """Every picture that is made: those of the film, and the thumbnail, if it is a still of its own."""
    own = poster(plan)
    return frames(plan, middle, filmed) + ([picture(own, "start", own["beats"][0], 0)] if own else [])


def shot_of(plan, sid):
    """A shot by its id, or the thumbnail."""
    return next(s for s in [*plan["shots"], poster(plan)] if s and s["id"] == sid)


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


def written(shot):
    """What is wrong with how a shot writes down what happens in it, as lines of text. Whether all of it is there is for tools/moves.py."""
    sid, says, out = shot.get("id"), shot.get("does", {}), []
    steps, secs = max(1, len(shot["beats"]) - 1), shot.get("seconds")
    if not isinstance(says, dict):
        return [f"{sid}: 'does' must say who does what: {{\"hero\": \"ducks under the hand\"}}"]
    for who, what in says.items():
        texts = what if isinstance(what, list) else [what]
        if who not in shot.get("cast", []):
            out.append(f"{sid}: 'does' names {who}, who is not in the shot")
        if isinstance(what, list) and len(what) != steps:
            out.append(f"{sid}: 'does' has {len(what)} texts for {who}, and the shot has {steps} step{'s' if steps > 1 else ''} from beat to beat")
        if not all(isinstance(text, str) and text.strip() for text in texts) or not texts:
            out.append(f"{sid}: 'does' must say what {who} does")
        else:
            out += [f"{sid}: 'does' has {len(text.split())} words for {who}; at most {SHORT}, because they go on the screen"
                    for text in texts if len(text.split()) > SHORT]
    out += [f"{sid}: '{key}' must say something, or not be there" for key in ("reacts_to", "again") if key in shot
            and not (isinstance(shot[key], str) and shot[key].strip())]
    for key, many, of in (("beat_times", len(shot["beats"]), "beats"), ("camera_times", 2, "moments")):
        at = shot.get(key)
        if at is not None and (not isinstance(at, list) or len(at) != many or not all(isinstance(t, (int, float)) for t in at)
                               or any(b <= a for a, b in zip(at, at[1:])) or not 0 <= at[0] <= at[-1] <= (secs or 0)):
            out.append(f"{sid}: '{key}' must be {many} {of if many > 1 else of[:-1]}, one after the other, within its {secs:g} s")
    if "camera_times" in shot and camera(shot, 0) == camera(shot, -1):
        out.append(f"{sid}: has 'camera_times', but its camera stays where it is: give it the two cameras it moves between")
    return out


def even(plan):
    """Do the cuts come at an even beat? One line of text, or none."""
    lengths = []
    for s in plan["shots"]:
        if isinstance(s.get("seconds"), (int, float)):
            if s.get("continuous") and lengths:
                lengths[-1] += s["seconds"]
            else:
                lengths.append(s["seconds"])
    if len(lengths) < MANY or max(lengths) >= LONG * statistics.median(lengths):
        return []
    return [f"the {len(lengths)} shots last {min(lengths):g} to {max(lengths):g} s, so the cuts come at an even beat, like a machine's: let one "
            f"of them run {LONG * statistics.median(lengths):g} s or more"]


def joins(plan):
    """What is wrong with the joins that nobody should see, as lines of text."""
    out, before = [], None
    for shot in plan["shots"]:
        sid, hides = shot.get("id"), shot.get("continuous")
        if hides:
            if not isinstance(hides, str) or not hides.strip():
                out.append(f"{sid}: 'continuous' must say what hides the join")
            out += [f"{sid}: is continuous, so it can't have a {key}" for key in COVERS if shot.get(key)]
            if not before or before.get("no_end") or not before.get("beats"):
                out.append(f"{sid}: is continuous, but no shot before it has an end still to go on from")
            elif seen_through(before) and seen_through(shot) and camera(before, -1) != camera(shot, 0):
                out.append(f"{sid}: is continuous, but its camera starts at '{camera(shot, 0)}' and the shot before ends at "
                           f"'{camera(before, -1)}'")
        before = shot
    return out


def problems(plan):
    """Everything wrong with the beats and with how the shots use them, as lines of text."""
    if "beats" not in plan:
        return []
    out, order = even(plan) + joins(plan), [b.get("id") for b in plan["beats"]]
    by_id, cast = {b.get("id"): b for b in plan["beats"]}, {c.get("id") for c in plan["cast"]}
    out += [f"{b}: two beats have this id" for b in dict.fromkeys(order) if order.count(b) > 1]
    for beat in plan["beats"]:
        out += each(beat, order, by_id, cast)
    own = poster(plan)
    if own:
        if own["beats"][0] not in by_id or not isinstance(own.get("camera"), str) or not own["camera"] or not own.get("cast"):
            out.append("the thumbnail needs its 'beat', its 'camera' and its 'cast', the one whose face it shows first")
        out += [f"the thumbnail: '{who}' is not in the cast" for who in own.get("cast") or [] if who not in cast]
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
        out += [f"{sid}: 'dark' names {who}, who is not in the shot" for who in shot.get("dark", []) if who not in shot.get("cast", [])]
        pictures = "start", "end", *map(on_the_way, range(1, len(shot.get("beats") or []) - 1))
        out += [f"{sid}: 'shows' has words for '{which}', which is no picture of it" for which in shot.get("shows", {}) if which not in pictures]
        out += [f"{sid}: 'about' says whom '{which}' is about, which is no picture of it" for which in shot.get("about", {}) if which not in pictures]
        out += [f"{sid}: 'about' names {who}, who is not in the shot" for who in shot.get("about", {}).values() if who not in shot.get("cast", [])]
        first, final = ends(shot)
        unknown = [b for b in shot.get("beats") or ["(none named)"] if b not in by_id]
        if unknown or not seen_through(shot):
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
        out += written(shot)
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
