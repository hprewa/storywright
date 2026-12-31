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
  on the character's sheet (cast.json), or "none": a thing that moves, such as a tree that falls, is in the cast and has no
  face. tools/layout.py checks those three. Whoever smiles while the threat of the plan's
  fight is there needs a "why" ("he dares it to come closer"). Someone drawn in one picture with another
  (three children huddled together) is "with" them, instead of "at" a spot of their own.
- Someone out of sight is "hidden": where they are, and "shown": the beat whose picture shows them going there.
- "contact" names the pairs that touch in this beat: a grab, a bite, a blow. Each is a person, a point of their pose
  ("giant.fist", from layout.json) or an effect of this beat ("the shield").
- "state" is whatever must not change by itself: a door, smoke, a broken wall. Under the id of someone in the cast it is what has happened to them:
  dust, damage, tiredness. That stays on them from this beat on, through every cut, until another beat says something else, or "none":
  {"door": "open", "hero": "dust on his back and in his hair, breathing hard"}. No picture has it by itself, so it goes into the requests for the stills
  and the takes (tools/keyframes.py, tools/shots.py), and the pages for both list it beside every picture (tools/board.py). Like what we
  hear, it can still be written when the beats are approved: it moves nobody, and the pictures that show it are approved themselves.
- "ahead", in a fight, is who has the upper hand from this beat on, until another beat says somebody else, or "nobody": {"ahead": "giant"}.
- "filmed" is the beat once more, as the camera films it, for a beat with light in it that isn't there when it is filmed. A beam or a glow in
  front of everyone, a flash and an impact are drawn over the take by the edit (tools/light.py), for nothing, so no still and no take is asked
  for them: "what": "Green fire pours out of its mouth.", "filmed": "Its mouth opens wide." Say in it what is seen, never what is missing: whatever
  is named gets painted. The light itself is an effect of the beat (tools/layout.py says how to write one). One that has to be in the picture,
  because it shines through a skin or somebody walks in front of it, says so: "painted": "it shines through his fingers".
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

A fight is filmed in exchanges: one take that runs from one blow to the next, because a take costs at least three seconds however short it
is, and that the edit cuts into short pieces. Such a shot says its "cuts":

    "seconds": 2.9, "cuts": [{"to": 1.2}, {"from": 1.4, "to": 2.1, "on": "giant"}, {"to": 3.1, "on": "hero", "zoom": 1.4}]

"from" and "to" are moments of what happens in it, in seconds from its start still. A piece begins where the last one ended, unless it says so,
and the last one ends on the end still. The times inside such a shot ("beat_times", "camera_times") are moments of the same kind, and what lies
between two pieces isn't seen. The shot is as long as its pieces together. "on" shows a piece closer, round someone's face: "zoom" times as
large (1.5, if it doesn't say), or round a point of the picture ("centre": [0.4, 0.3]). Where the real take has its blow sooner or later than the
plan, takes.json says where its pieces lie (tools/assemble.py).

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
- the cuts don't come at an even beat: with eight shots or more, one of them is at least twice as long as most. Shots with a join that nobody
  sees count as one long shot, and every piece of a shot that is cut as one of its own;
- the fight is cut fast (`rhythm`, for the approval of the beats and of the rough cut): most of what is seen between two cuts lasts two seconds
  at the most; within a second after a blow lands there is a cut, to whoever reacts to it; a fight of more than a few cuts has a calm
  moment that is held for three seconds or longer; and no three in a row are nearly as long as each other. A fight that is meant to be slow
  says why, in "slow" beside its "threat";
- the fight goes to and fro, as a real one does (`tussle`, for the approval of the beats): in a fight of more than twenty seconds both sides
  have the upper hand ("ahead") twice at least. Whoever helps against the threat is on one side with the hero. A fight that goes one way,
  such as an ambush, says why, in "one_way" beside its "threat".
"""

import re
import statistics

COVERS = "transition", "gap"
STRIKES, SHINES = ("flash", "impact"), ("beam", "glow")  # the shapes of light that the edit draws: what is over in a moment, and what burns for a while
INK = 2  # frames that an impact lasts, if it doesn't say
# words that ask a painter or a video model for light, whatever the plan calls it
LIGHTS = re.compile(r"\b(beams?|lasers?|lightning|flash(?:es)?|sparks?|bolts? of light|bursts? of light|rays? of light)\b", re.I)
HEARD = 0.35  # seconds: how far from a contact its sound may be
MANY, LONG = 8, 2  # from so many shots on, one of them lasts so many times as long as the middle one
THUMBNAIL = "thumbnail"  # what its picture is called, among those of the shots
FACELESS = "none"  # the "face" of a thing that hasn't got one
SHORT = 10  # words, for what someone does in a shot: it goes on the screen
CLOSER, CLOSEST = 1.5, 2  # how much larger a piece shows someone, if it doesn't say, and at the most: past that a take has too few points
BLINK, TWICE = 0.25, 0.25  # seconds: the shortest piece that anyone can see, and how much of a take two pieces may both show, over a blow
FAST, REACT, CALM, FEW = 2.0, 1.0, 3.0, 5  # seconds in a fight: most pieces, from a blow to a cut, a calm moment; and so few pieces need none
BRIEF, EACH, NOBODY = 20, 2, "nobody"  # a fight of so many seconds may go one way; in a longer one each side is ahead so often, at the least
ALIKE = 1.2  # three pieces in a row are an even beat, if the longest isn't this many times as long as the shortest
SHORTEST = 3.0  # seconds: no take is shorter, and none costs less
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


def pieces(shot):
    """What the edit makes of a shot's take, in order: [{"from", "to": moments of what happens in it, "at", "until": when it comes and goes, in
    seconds from the cut, and "on", "zoom" or "centre", where it is seen closer}]. A shot that isn't cut is one piece."""
    out, at, last = [], 0.0, 0.0
    for cut in shot.get("cuts") or [{"to": shot["seconds"]}]:
        start = cut.get("from", last)
        out.append({**cut, "from": start, "at": at, "until": at + cut["to"] - start})
        at, last = out[-1]["until"], cut["to"]
    return out


def close(piece):
    """Is a piece of a shot seen closer than the shot was filmed?"""
    return any(key in piece for key in ("on", "zoom", "centre"))


def action(shot):
    """How long what happens in a shot takes, in seconds: longer than the shot, if the edit cuts some of it out."""
    return shot["cuts"][-1]["to"] if shot.get("cuts") else shot["seconds"]


def taken(shot, t):
    """The moment of what happens in a shot that is seen `t` seconds after the cut to it."""
    piece = next((p for p in reversed(pieces(shot)) if p["at"] <= t + 1e-9), pieces(shot)[0])
    return min(piece["to"], piece["from"] + t - piece["at"])


def shown(shot, moment):
    """When a moment of what happens in a shot is seen, in seconds from the cut to it. If it is cut out: when the film goes on after it."""
    return next((p["at"] + max(0, moment - p["from"]) for p in pieces(shot) if moment <= p["to"]), shot["seconds"])


def times(shot):
    """When each of its beats comes in what happens in a shot, in seconds. In a shot that isn't cut, that is in seconds from the cut."""
    named = shot["beats"]
    return shot.get("beat_times") or [action(shot) * n / max(1, len(named) - 1) for n in range(len(named))]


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


def says(shot, which, beat, filmed=False):
    """One picture of a shot in words: the beat's own, or the shot's, if it "shows" only a part of that beat. As people see it in the film, or as
    it is `filmed`, without the light that the edit draws."""
    return (shot.get("shows", {}).get(which) or filmed and beat.get("filmed") or beat["what"]).strip()


def lights(beat, only=(*STRIKES, *SHINES)):
    """The effects of a beat that the edit draws over the take: every flash and impact, and the beams and glows in front of everyone, if the beat
    says in "filmed" what the camera sees without them. Where it doesn't, as in an episode made before there was this rule, they are painted."""
    return [e for e in beat.get("effects", []) if e.get("shape") in only and (
        e["shape"] in STRIKES or beat.get("filmed") and not e.get("behind") and not e.get("painted"))]


def look(shot):
    """The look that the edit puts on a shot, so that its light turns ("grade"), or None."""
    grade = shot.get("grade")
    return grade.get("look") if isinstance(grade, dict) else None


def picture(shot, which, beat, end, lit=()):
    """One picture of a shot, at its start (0) or its end (-1). `lit` are the beats over which the edit draws light."""
    put_on = look(shot) if end else None
    return {"shot": shot["id"], "which": which, "beat": beat, "camera": camera(shot, end), "same": None, "poses": poses(shot, end),
            "dark": list(shot.get("dark", [])), "look": put_on, "filmed": camera(shot, 0) if put_on else None, "lit": beat in lit, "bare": False}


def lit(plan):
    """The beats whose pictures the edit draws light over, by id."""
    return {b["id"] for b in plan.get("beats", []) if lights(b, SHINES)}


def as_filmed(frame):
    """A picture as it is painted and filmed: in the light that its shot starts in, if the edit turns that light, and `bare` of the light that the
    edit draws."""
    out = {**frame, "camera": frame["filmed"], "look": None} if frame["look"] else frame
    return {**out, "lit": False, "bare": True} if frame["lit"] else out


def frames(plan, middle=False, filmed=False):
    """Every picture the plan needs, in order: its shot, which end of it, its beat and camera, and the picture
    it repeats, if the shot goes straight on from the last one through the same camera. With `middle`, the moments on the
    way too, seen as at the nearer end: a layout draws them for nothing, and nobody pays for a still of them. They are as the
    film shows them, or as they are `filmed`."""
    out, last, shining = [], None, lit(plan)
    for shot in plan["shots"]:
        named = shot.get("beats")
        if not named:
            last = None
            continue
        start = picture(shot, "start", named[0], 0, shining)
        alike = ("beat", "camera") if shot.get("continuous") else ("beat", "camera", "poses", "dark", "look")
        if last and not any(shot.get(k) for k in COVERS) and all(last[k] == start[k] for k in alike):
            start["same"] = last["same"] or (last["shot"], last["which"])
        out.append(start)
        last = None
        if not shot.get("no_end"):
            for n, beat in enumerate(named[1:-1] if middle else [], 1):
                out.append(picture(shot, on_the_way(n), beat, 0 if 2 * n < len(named) - 1 else -1, shining))
            last = picture(shot, "end", named[-1], -1, shining)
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
    if not own:
        return frames(plan, middle, filmed)
    mine = picture(own, "start", own["beats"][0], 0, lit(plan))
    return [*frames(plan, middle, filmed), as_filmed(mine) if filmed else mine]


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
    out += [f"{bid}: its state says what is on {who}, who isn't there" for who in beat.get("state") or {} if who in cast and who not in (beat.get("who") or {})]
    if beat.get("ahead", NOBODY) not in {NOBODY, *(beat.get("who") or {})}:
        out.append(f"{bid}: 'ahead' names {beat['ahead']}, who isn't there")
    for pair in beat.get("contact", []):
        out += [f"{bid}: {who} touches someone, but the beat doesn't say where {who} is"
                for who in pair if who not in {e.get("what") for e in beat.get("effects", [])}
                and not seen((beat.get("who") or {}).get(who.partition(".")[0], {}))]
    return out


def touching(beat, drawn_as_one=True):
    """The pairs of people who touch in a beat, as sets: in a contact, one in the other's hand or jaws, or, if asked, the two drawn as one."""
    out = [{name.partition(".")[0] for name in pair} for pair in beat.get("contact", [])]
    out += [{who, now[key].partition(".")[0]} for who, now in beat["who"].items() for key in ("held", "with")[:1 + drawn_as_one] if key in now]
    return [pair for pair in out if len(pair) == 2 and pair <= set(beat["who"])]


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
    steps, secs = max(1, len(shot["beats"]) - 1), action(shot) if "seconds" in shot else None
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


def badly_cut(shot):
    """What is wrong with how a shot writes down its "cuts", as lines of text."""
    sid, cuts, out = shot.get("id"), shot.get("cuts"), []
    if cuts is None:
        return []
    if not isinstance(cuts, list) or len(cuts) < 2 or not all(isinstance(c, dict) and isinstance(c.get("to"), (int, float)) for c in cuts):
        return [f"{sid}: 'cuts' must be two pieces of its take or more, each with the moment it goes on \"to\""]
    out += [f"{sid}: a piece in 'cuts' has '{key}'; it takes from, to, on, zoom and centre" for c in cuts for key in c
            if key not in ("from", "to", "on", "zoom", "centre")]
    out += [f"{sid}: can't be cut and have '{key}' too" for key in ("continues", "grade", "film_seconds") if key in shot]
    if shot.get("made_in", "video") != "video" or not shot.get("beats"):
        out.append(f"{sid}: only a shot that is filmed between two beats can be cut")
    if out:
        return out
    parts = pieces(shot)
    if parts[0]["from"] != 0:
        out.append(f"{sid}: its first piece must start at 0, on its start still")
    for n, (before, p) in enumerate(zip([{"from": 0, "to": 0}, *parts], parts), 1):
        if p["to"] - p["from"] < BLINK - 1e-9:
            out.append(f"{sid}: its piece {n} lasts {p['to'] - p['from']:.2g} s, and nobody can see that: give it {BLINK:g} s or more")
        elif n > 1 and p["from"] < max(before["from"], before["to"] - TWICE) - 1e-9:
            out.append(f"{sid}: its piece {n} goes back to {p['from']:g} s, and the one before ran to {before['to']:g}: a blow may be seen twice "
                       f"for {TWICE:g} s, not more")
        if not isinstance(p.get("zoom", 1), (int, float)) or not 1 < p.get("zoom", CLOSER) <= CLOSEST:
            out.append(f"{sid}: the 'zoom' of its piece {n} must be more than 1, and {CLOSEST:g} at the most")
        if "on" in p and "centre" in p or "zoom" in p and "on" not in p and "centre" not in p:
            out.append(f"{sid}: its piece {n} must be closer on someone (\"on\") or on a point (\"centre\"), one of the two")
        if "on" in p and p["on"] not in shot.get("cast", []):
            out.append(f"{sid}: its piece {n} is on '{p['on']}', who is not in the shot")
        centre = p.get("centre", (0.5, 0.5))
        if not isinstance(centre, (list, tuple)) or len(centre) != 2 or not all(isinstance(c, (int, float)) and 0 <= c <= 1 for c in centre):
            out.append(f"{sid}: the 'centre' of its piece {n} must be a point of the picture, such as [0.4, 0.3]")
    long = sum(p["to"] - p["from"] for p in parts)
    if isinstance(shot.get("seconds"), (int, float)) and abs(long - shot["seconds"]) > 0.02:
        out.append(f"{sid}: its pieces last {round(long, 2):g} s together, and the shot {shot['seconds']:g}: make the two the same")
    return out


def cut_up(plan):
    """The film as it is cut: [(shot, when it comes, does the same picture go on, so that nobody sees a cut?)]. Every piece of a shot is a shot
    of its own here, called "s08 piece 2". Only the first one comes in as the shot does, and only the last one ends as it does."""
    out, at, before, on = [], 0.0, None, {f["shot"] for f in frames(plan) if f["same"] and f["which"] == "start"}
    for shot in plan["shots"]:
        parts = pieces(shot)
        for n, p in enumerate(parts, 1):
            one = {**shot, "seconds": p["to"] - p["from"]} if parts[1:] else shot
            goes_on = n == 1 and bool(not out or shot.get("continuous") or shot.get("continues")
                                      or shot["id"] in on and not close(before) and not close(p))
            if parts[1:]:
                one["id"] = f"{shot['id']} piece {n}"
            for key in (*COVERS, "transition_seconds", "continuous") if n > 1 else ():
                one.pop(key, None)
            if n > 1:
                one["jump"] = "a cut inside a take"
            if n < len(parts):
                one.pop("holds", None)
            out.append((one, at + p["at"], goes_on))
        at, before = at + shot["seconds"], parts[-1]
    return out


def runs(plan):
    """What is seen between one cut and the next: [[the piece that it starts with, when it starts, how long it lasts]], in seconds."""
    import episode  # here, because it needs this file first
    out = []
    for shot, at, goes_on in cut_up(plan):
        if out and goes_on and not episode.transition(shot)[0]:
            out[-1][2] += shot["seconds"]
        else:
            out.append([shot["id"], at, shot["seconds"]])
    return out


def even(plan):
    """Do the cuts come at an even beat? One line of text, or none."""
    if not all(isinstance(s.get("seconds"), (int, float)) for s in plan["shots"]):
        return []
    lengths = [long for _, _, long in runs(plan)]
    if len(lengths) < MANY or max(lengths) >= LONG * statistics.median(lengths):
        return []
    return [f"the {len(lengths)} {'pieces' if any(s.get('cuts') for s in plan['shots']) else 'shots'} last {min(lengths):.3g} to {max(lengths):.3g} s, "
            f"so the cuts come at an even beat, like a machine's: let one of them run {LONG * statistics.median(lengths):.3g} s or more"]


def blows(plan):
    """[(beat, the two who touch, when it is first seen)] for every blow of the fight: a contact with the threat that wasn't there a beat before."""
    import episode
    def pairs(beat):
        return [{name.partition(".")[0] for name in pair} for pair in beat.get("contact", [])]
    threat, fight, out, at = plan["fight"]["threat"], episode.fought(plan), {}, 0.0
    new = {b["id"]: next((sorted(pair) for pair in pairs(b) if threat in pair and pair not in pairs(before)), None)
           for before, b in zip([{}, *plan["beats"]], plan["beats"])}
    for shot in plan["shots"]:
        for bid, when in zip(shot.get("beats", []), times(shot) if shot.get("beats") else []):
            if new[bid] and shot["id"] in fight:
                out.setdefault(bid, (bid, new[bid], at + shown(shot, when)))
        at += shot["seconds"]
    return list(out.values())


def rhythm(plan):
    """What is wrong with the rhythm of the fight, as lines of text: for the approval of the beats and of the rough cut."""
    import episode
    fight = episode.fought(plan)
    if not fight or str(plan["fight"].get("slow") or "").strip():
        return []
    seen, out, shots = runs(plan), [], [shot_of(plan, sid) for sid in fight]
    mine = [run for run in seen if run[0].partition(" ")[0] in fight]
    lengths = [long for _, _, long in mine]
    if not mine or statistics.median(lengths) > FAST:  # without any, the whole fight is part of one look that began before it
        out.append(f"the fight is slow: {f'half of what is seen between two cuts lasts {statistics.median(lengths):.2g} s or more' if mine else 'no cut is seen in it'}. "
                   f"Film it in exchanges, from one blow to the next, and cut each into pieces of {FAST:g} s at the most (\"cuts\"), or say in the "
                   'fight\'s "slow" why it is')
    for a, b in zip(shots, shots[1:]):
        if a.get("beats") and b.get("beats") and max(action(a), action(b)) < SHORTEST and a["beats"][-1] == b["beats"][0] and camera(a, -1) == camera(b, 0):
            out.append(f"{b['id']}: goes on from {a['id']} in the same view, and both are shorter than a take can be, {SHORTEST:g} s: film the two as one "
                       'and cut it ("cuts")')
    if len(lengths) > FEW and max(lengths) < CALM:
        out.append(f"the fight never rests: the longest of its {len(lengths)} pieces lasts {max(lengths):.2g} s. Hold a calm moment for {CALM:g} s or "
                   "longer, such as the two of them circling, or the breath before the last blow")
    starts = [at for _, at, _ in seen] + [sum(s["seconds"] for s in plan["shots"])]
    for bid, pair, at in blows(plan):
        after = next((start for start in starts if start >= at - 0.05), starts[-1])
        if after > at + REACT + 1e-6:
            out.append(f"{bid}: {' and '.join(pair)} touch, and the next cut comes {after - at:.2g} s later: cut to whoever reacts to it within "
                       f"{REACT:g} s")
    flat = [max(lengths[n:n + 3]) < ALIKE * min(lengths[n:n + 3]) for n in range(len(lengths) - 2)]
    for n, same in enumerate(flat):
        if same and not any(flat[max(0, n - 2):n]):  # one line for a long row of them
            out.append(f"{mine[n][0]}: three pieces in a row last {', '.join(f'{round(long, 2):g}' for long in lengths[n:n + 3])} s, from "
                       f"{mine[n][1]:.1f} s on: an even beat. Make one of them much shorter or longer")
    return out


def on_them(plan):
    """{beat: {who: what has happened to them}}: the dust, the damage and the tiredness on everyone in sight. It stays from the beat that says it on, until
    another one says something else, or "none"."""
    cast, now, out = {c["id"] for c in plan["cast"]}, {}, {}
    for beat in plan["beats"]:
        now.update({who: how for who, how in beat.get("state", {}).items() if who in cast})
        out[beat["id"]] = {who: now[who] for who, there in beat["who"].items() if seen(there) and now.get(who, "none") != "none"}
    return out


def things(plan, beat):
    """The state of the things in a beat, a door or the smoke, without what is on people (`on_them`)."""
    cast = {c["id"] for c in plan["cast"]}
    return {thing: how for thing, how in beat.get("state", {}).items() if thing not in cast}


def through(plan, shot, sight=None):
    """{who: what a shot has to show on them, from its start to its end}, for everyone something has happened to, or for those in `sight` alone:
    {"hero": "nothing yet, then dust on his back"}."""
    now, by_id, said = on_them(plan), {b["id"]: b for b in plan["beats"]}, {}
    for bid in shot.get("beats", []):
        for who, there in by_id[bid]["who"].items():
            if seen(there) and (sight is None or who in sight):
                how = now[bid].get(who) or ("nothing any more" if any(one != "nothing yet" for one in said.get(who, [])) else "nothing yet")
                if said.setdefault(who, [how])[-1] != how:
                    said[who].append(how)
    return {who: ", then ".join(hows) for who, hows in said.items() if hows != ["nothing yet"]}


def ahead(plan):
    """{beat: who has the upper hand in it} for the beats of the fight, once one of them says so ("ahead"): it stays with them until another beat
    says somebody else."""
    import episode
    mine, now, out = {b for sid in episode.fought(plan) for b in shot_of(plan, sid).get("beats", [])}, None, {}
    for beat in plan["beats"]:
        now = beat.get("ahead", now) if beat["id"] in mine else None
        if now:
            out[beat["id"]] = now
    return out


def tussle(plan):
    """Does the fight go to and fro, or is one side ahead all the way? What is wrong, as lines of text: for the approval of the beats."""
    import episode
    fight = episode.fought(plan)
    if not fight or str(plan["fight"].get("one_way") or "").strip() or sum(shot_of(plan, sid)["seconds"] for sid in fight) <= BRIEF:
        return []
    threat, turns = plan["fight"]["threat"], []
    for bid, who in ahead(plan).items():
        if who != NOBODY and (not turns or (who == threat) != (turns[-1][0] == threat)):
            turns.append((who, bid))
    if not turns:
        return ['the fight doesn\'t say who is winning: give each beat in which that changes its "ahead", the one who has the upper hand from there on']
    theirs = sum(who == threat for who, _ in turns)
    if min(theirs, len(turns) - theirs) >= EACH:
        return []
    return [f"the fight goes one way ({', '.join(f'{who} is ahead from {bid}' for who, bid in turns)}): a real one goes to and fro, so let each side "
            'have the upper hand twice at least, or say in the fight\'s "one_way" why it doesn\'t']


def faces(plan):
    """{(who, face): [the beats that show it]}: every face that has to be on a sheet."""
    out = {}
    for beat in plan.get("beats", []):
        for who, now in beat["who"].items():
            if "hidden" not in now and now.get("face", FACELESS) != FACELESS:
                out.setdefault((who, now["face"]), []).append(beat["id"])
    return out


def strikes(plan, shot):
    """[(effect, moment)]: the flashes and impacts that are seen in a shot, and at which moment of what happens in it. Each belongs to the first shot
    that gets to its beat, and an impact is over when that shot is: if its beat is the last one, it takes the last frames. A flash comes after
    the impact, if the beat has both, and goes on in the next shot, which it reaches from before its start: there its moment is below 0."""
    by_id, out, first = {b["id"]: b for b in plan["beats"]}, [], {}
    order = plan["shots"]
    for one in order:
        for n, bid in enumerate(one.get("beats", [])):
            first.setdefault(bid, (one, n))
    at = next(n for n, one in enumerate(order) if one["id"] == shot["id"])
    for n, bid in enumerate(shot["beats"]):
        found, (one, k) = lights(by_id[bid], STRIKES), first[bid]
        ink = max([e.get("frames", INK) / 24 for e in found if e["shape"] == "impact"], default=0)
        hit = max(0, min(times(one)[k] if k else 0, action(one) - ink))
        after = hit + ink
        for e in found:
            when = after if e["shape"] == "flash" else hit
            if one["id"] == shot["id"] and k == n and when < action(shot) - 1e-6:
                out.append((e, when))
            elif at and n == 0 and one is order[at - 1] and k == len(one["beats"]) - 1 and e["shape"] == "flash" and not any(map(shot.get, COVERS)):
                out.append((e, when - action(one)))
    return out


def noun(what):
    """The word that an effect goes by: "beam" for "the green beam from its mouth"."""
    words = re.split(r"\b(?:where|that|which|who|of|in|on|round|around|from|at|with|over|under|behind|between|inside|to|as)\b", what.lower())[0]
    return (re.findall(r"[\w-]+", words) or [what.lower()])[-1]


def sent(plan, shot):
    """[(where it stands, the text)] for every text of a shot that a painter or a video model gets to read."""
    by_id, out, named, own = {b["id"]: b for b in plan["beats"]}, [], shot["beats"], shot.get("shows", {})
    for n, bid in enumerate(named):
        beat, which = by_id[bid], "start" if n == 0 else "end" if n == len(named) - 1 else on_the_way(n)
        where = f'{shot["id"]}\'s "shows"' if own.get(which) else f'{bid}\'s "{"filmed" if beat.get("filmed") else "what"}"'
        out += [(where, says(shot, which, beat, filmed=True)), (f'{bid}\'s "light"', beat.get("light", ""))]
        out += [(f'{bid}\'s "state"', f"{thing} {how}") for thing, how in beat.get("state", {}).items() if how != "none"]
    out += [(f'{shot["id"]}\'s "{key}"', shot[key]) for key in ("still_prompt", "end_prompt", "video_prompt", "camera_move", "reacts_to")
            if isinstance(shot.get(key), str)]
    return out + [(f'what {who} does in {shot["id"]}', does(shot, who)) for who in shot.get("does", {})]


def stray(plan, only=None):
    """Light that would be painted or filmed although the edit draws it (tools/light.py), as lines of text: for the approval of the beats and of the
    rough cut; or, for one shot, right before something of it is asked for. Whatever a text names gets into the picture."""
    out, by_id = [], {b["id"]: b for b in plan["beats"]}
    for beat in [] if only else plan["beats"]:
        shine = [e["what"] for e in beat.get("effects", []) if e.get("shape") in SHINES and not e.get("behind") and not e.get("painted")]
        if shine and not beat.get("filmed"):
            out.append(f'{beat["id"]}: the edit draws {" and ".join(shine)} over the take, for nothing (tools/light.py), so say in "filmed" what the camera '
                       'sees there without it; or say in its "painted" why it has to be in the picture')
    for shot in filter(None, [*plan["shots"], poster(plan)]):
        if not shot.get("beats") or only not in (None, shot["id"]):
            continue
        there = [by_id[b] for b in shot["beats"]]
        drawn = {noun(e["what"]) for beat in there for e in lights(beat, SHINES)}
        if only and not any(map(lights, there)):
            continue  # an episode made before there was this rule, or a shot without any light
        painted = {noun(e["what"]) for beat in there for e in beat.get("effects", []) if e not in lights(beat)}
        for where, text in sent(plan, shot):
            mine = drawn - {"light", "glow"} if where.endswith('"light"') else drawn  # that says how the place is lit
            found = [m[0] for m in LIGHTS.finditer(text)] + re.findall(rf"\b(?:{'|'.join(map(re.escape, mine))})s?\b", text, re.I) * bool(mine)
            found = list(dict.fromkeys(word for word in map(str.lower, found) if not {word, word.rstrip("s"), word.split()[-1]} & painted))
            found = [word for word in found if not any(word != other and word in other for other in found)]
            if found:
                words = " and ".join(f"'{word}'" for word in found)
                out.append(f"{where} says {words}, and whatever is named gets painted or filmed: " + (
                    "the edit draws it, so say there only what is seen without it" if any({w, w.rstrip("s"), w.split()[-1]} & drawn for w in found) else
                    "make it an effect of its beat, which the edit draws for nothing (tools/light.py), and say what is seen without it"))
    return list(dict.fromkeys(out))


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
            elif before and (close(pieces(before)[-1]) or close(pieces(shot)[0])):
                out.append(f"{sid}: is continuous, so the piece before the join and the one after it can't be seen closer (\"on\", \"zoom\")")
        before = shot
    return out


def problems(plan):
    """Everything wrong with the beats and with how the shots use them, as lines of text."""
    import episode
    if "beats" not in plan:
        return [f"{s.get('id')}: only a shot that is filmed between two beats can be cut" for s in plan["shots"] if "cuts" in s]
    out, most = [line for shot in plan["shots"] for line in badly_cut(shot)], {**episode.DEFAULTS, **plan.get("rules", {})}["max_shot_seconds"]
    out = out or [f"{s['id']}: what happens in it takes {action(s):g} s, and a take has room for {most:g}: make two exchanges of it"
                  for s in plan["shots"] if s.get("cuts") and action(s) > most]
    if out:
        return out  # until they can be read, nothing else about them can be said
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
