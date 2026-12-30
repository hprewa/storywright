"""Where everyone and the camera are at every moment of a shot, and whether the plan says enough about it to be shown moving.

    python3 tools/moves.py SHOW_DIR EPISODE_DIR     # exit 0 if every shot's moves are planned

The beats and the layout say where everyone is at a beat. This works out what lies between two of them: everyone goes over the map from
the one spot to the other, in metres, and changes their pose half-way, and the camera goes from its first view to its second. A blow is
quick: whoever is in a beat with an impact, or a flash, changes their pose only just before it.
tools/roughcut.py draws that, moment by moment. What a shot says of its moves is explained in tools/beats.py ("does", "reacts_to", ...).

Checked, before the rough cut can be approved:

- twice: nobody is in one picture twice. The layout may have one of them under two ids with the same "name". Or somebody stands there
  on their own and is in someone else's cut-out too, or in the picture of the place. A pose, or a camera with a picture, that has
  somebody else in it says so: "has": ["child"]. So does the pose of whoever the beats draw someone "with";
- again: no action is shown twice: no two shots run through the same step of the story, nobody does the same thing in the same words,
  and in a fight nobody goes from one pose to the same other one twice. If a second time is meant, the shot's "again" says why;
- sizes: at a cut that stays in the same moment, two drawings of someone put their face at the same height above the ground, so nobody
  grows or shrinks at a join. Where time passes ("gap"), whoever has another size after it is named there;
- does: everyone who is seen in a shot does something in it ("does"), and more than stand there and watch;
- camera: a camera that moves says what it reacts to ("reacts_to"), and moves between two views, so that the rough cut can show it;
- voice: nobody says a line while we can see their mouth, because no lips move in a take. It comes from the narrator, or from somebody who
  is out of the picture, far off, or seen from behind;
- pieces: where the edit cuts inside a take ("cuts", tools/beats.py), whoever a piece is closer "on" is in the picture then, and two pieces
  in a row don't show nearly the same, or the cut looks like a stutter.
"""

import bisect
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble  # noqa: E402
import beats  # noqa: E402
import episode  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import view  # noqa: E402

LOOKS, APART = 9, 0.5  # moments of a shot at which its picture is looked at; of a piece of one, a moment every so many seconds
WHOLE, HEADROOM = (0, 0, 1), 0.1  # all of the picture that is filmed; in a closer piece, how far above its middle a face is, a share of its height
ALIKE = 0.6  # two pieces show nearly the same, if they have more than this of what they show in common
QUICK = 0.2  # seconds before a blow lands, or light flashes, at which the pose of its beat is there: later than half-way, if there is time
LIPS = 0.2  # of the picture's height: we can see the mouth of whoever is at least as tall as this in it
SAME = 1.2  # so many times as high, at the most, may one drawing of someone have their face as another of the same moment
IDLE = re.compile(r"\W*(just |only )?(stand|wait|watch|look|sit|stay|listen)(e?s|ing)?"
                  r"( still| there| on| by| and (wait|watch|look|listen)(e?s)?)*\W*", re.I)
STILL = re.compile(r"\W*(the camera )?((stays|stands|holds)( where it is| still)?|(doesn't|does not) move|locked( off)?)\W*", re.I)
SHAKES = re.compile(r"shak|trembl|jolt|judder|wobbl|hand-?held", re.I)  # no two views can show it, so it is a caption


def course(values, times, t, rests=(False, False)):
    """Where something is at a moment, if it is at each of these values at these times: straight on through them, slower where it turns
    round or stops, and never past them. `rests` is whether it comes from rest at the start, and to rest at the end."""
    if t <= times[0] or len(values) == 1:
        return values[0]
    if t >= times[-1]:
        return values[-1]
    slopes = [(b - a) / (q - p) for a, b, p, q in zip(values, values[1:], times, times[1:])]
    tilts = [0 if rests[0] else slopes[0], *(0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(slopes, slopes[1:])),
             0 if rests[1] else slopes[-1]]
    n = bisect.bisect_right(times, t) - 1
    long = times[n + 1] - times[n]
    u = (t - times[n]) / long
    return ((1 + 2 * u) * (1 - u) ** 2 * values[n] + u * (1 - u) ** 2 * long * tilts[n]
            + u * u * (3 - 2 * u) * values[n + 1] + u * u * (u - 1) * long * tilts[n + 1])


def mix(a, b, share):
    return a + (b - a) * share


def on_the_way(first, last, share):
    """The view of a camera that has gone this share of its way from one view to another."""
    turn = (last["heading"] - first["heading"] + 180) % 360 - 180
    return {**(first if share < 0.5 else last), "at": [mix(a, b, share) for a, b in zip(first["at"], last["at"])],
            "heading": first["heading"] + turn * share, "lens": first["lens"] * (last["lens"] / first["lens"]) ** share,
            **{key: mix(first[key], last[key], share) for key in ("horizon", "middle")}}


def nearer(eye, part):
    """What a camera sees, if only a part of its picture is shown: (left, top, how much of its width and height)."""
    left, top, share = part
    return eye if part == WHOLE else {**eye, "lens": eye["lens"] / share, "horizon": (eye["horizon"] - top) / share,
                                      "middle": (eye["middle"] - left) / share}


class Way:
    """The way through one shot, from its start still (0 seconds) to its end still. A moment is one of what happens in it: where the edit cuts
    some of that out, the film goes through it faster (beats.taken)."""

    def __init__(self, lay, plan, shot):
        by_id = {b["id"]: b for b in plan["beats"]}
        self.lay, self.plan, self.shot, self.secs = lay, plan, shot, beats.action(shot)
        self.pieces, self.parts = beats.pieces(shot), {}
        self.beats, self.times = [by_id[b] for b in shot["beats"]], beats.times(shot)
        # the moment at which each beat but the first takes over from the one before
        self.turns = [max((a + b) / 2, b - QUICK if beats.lights(beat, beats.STRIKES) else a)
                      for a, b, beat in zip(self.times, self.times[1:], self.beats[1:])]
        self.places = [lay["places"][b["place"]] for b in self.beats]
        self.views = [view.camera(self.places[end], beats.camera(shot, end)) for end in (0, -1)]
        frames = beats.frames(plan, middle=True)
        mine = [f for f in frames if f["shot"] == shot["id"]]
        if mine[0]["same"]:  # it goes on from that very picture
            mine[0] = next(f for f in frames if (f["shot"], f["which"]) == mine[0]["same"])
        self.poses = [f["poses"] for f in mine][:len(self.beats)] if self.beats[1:] else [mine[0]["poses"]]
        self.poses += [beats.poses(shot, -1)] * (max(2, len(self.beats)) - len(self.poses))

    def step(self, t):
        """(which step of the shot, from 0, how far into it, from 0 to 1) at a moment."""
        if not self.beats[1:]:
            return 0, 0.0
        n = min(max(0, bisect.bisect_right(self.times, t) - 1), len(self.beats) - 2)
        return n, min(1.0, max(0.0, (t - self.times[n]) / (self.times[n + 1] - self.times[n])))

    def nearest(self, t):
        """Which of its beats the shot is nearest to at a moment. A blow is near only just before it lands."""
        return bisect.bisect_right(self.turns, t)

    def drawing(self, t):
        """The drawings it uses in place of the beat's own at a moment ({person: pose}). A shot that holds one beat changes them half-way."""
        return self.poses[self.nearest(t) if self.beats[1:] else int(t >= self.secs / 2)]

    def moving(self):
        """Does its camera go from one view to another?"""
        return view.travel(self.places[0], *(beats.camera(self.shot, end) for end in (0, -1)), into=self.places[-1]).startswith("moves")

    def gone(self, t):
        """How far the camera has gone on its way at a moment, from 0 to 1. Going to another place, it is there when the people are."""
        if self.places[0] is not self.places[-1]:
            return float(self.places[self.nearest(t)] is self.places[-1])
        start, end = self.shot.get("camera_times", (0, self.secs))
        return course((0, 1), (start, end), t, (start > 0, end < self.secs))

    def eye(self, t, part=WHOLE):
        """What the camera sees at a moment, as view.camera gives it; or what a part of its picture shows."""
        share = self.gone(t)
        return nearer(self.views[share > 0] if share in (0, 1) else on_the_way(*self.views, share), part)

    def part(self, show, n):
        """The part of the filmed picture that its piece n shows, from 0: (left, top, how much of its width and height). None if whoever it is
        on isn't in the picture then. It stays where it is for the whole piece, with their face where it is half-way through."""
        piece = self.pieces[n]
        if not beats.close(piece):
            return WHOLE
        if n not in self.parts:
            share, middle, found = 1 / piece.get("zoom", beats.CLOSER), (piece["from"] + piece["to"]) / 2, piece.get("centre")
            if not found:
                there = self.people(show, middle)
                f = next((f for f in there if f["who"] == piece["on"] and f["who"] in view.present(show, there)), None)
                left, top, wide, tall = f["box"] if f else (0, 0, 0, 0)
                x, y, *_ = f["points"].get("face", (left + wide / 2, top + 0.15 * tall)) if f else (None, 0)
                found = f and (x, y + HEADROOM * share)
            self.parts[n] = found and (*(max(0, min(1 - share, at - share / 2)) for at in found), share)
        return self.parts[n]

    def spot(self, who, n, t):
        """Where someone stands at a moment that is nearest to beat n: on the way through every beat before and after it that has them."""
        def there(k):
            return 0 <= k < len(self.beats) and self.places[k] is self.places[n] and "at" in self.beats[k]["who"].get(who, {})
        first, last = n, n
        while there(first - 1):
            first -= 1
        while there(last + 1):
            last += 1
        points = [[*view.spot(self.places[k], self.beats[k]["who"][who]["at"]), 0][:3] for k in range(first, last + 1)]
        rests = first == 0 and self.times[0] > 0, last == len(self.beats) - 1 and self.times[-1] < self.secs
        return [course(axis, self.times[first:last + 1], t, rests) for axis in zip(*points)]

    def beat(self, t):
        """The beat nearest to a moment, with everyone where they are just then."""
        n, (step, share) = self.nearest(t), self.step(t)
        who = {}
        for name, now in self.beats[n]["who"].items():
            if "at" in now:
                now = {**now, "at": self.spot(name, n, t)}
                sizes = [b["who"].get(name, {}).get("grown", 1) for b in self.beats[step:step + 2]]
                if max(sizes) != 1 or min(sizes) != 1:
                    now["grown"] = mix(sizes[0], sizes[-1], share)
            who[name] = now
        return {**self.beats[n], "who": who}

    def people(self, show, t, part=WHOLE):
        """Everyone as the camera sees them at a moment, or a part of its picture, the furthest first (see view.figures)."""
        beat, eye, place, poses = self.beat(t), self.eye(t, part), self.places[self.nearest(t)], self.drawing(t)
        found = (view.figure(show, self.lay, place, eye, beat, who, poses) for who in beat["who"])
        return sorted(({**f, "dark": bool(eye.get("against")) or f["who"] in self.shot.get("dark", []), "dim": False}
                       for f in found if f), key=lambda f: -f["away"])

    def effects(self, show, t):
        """The effects at a moment: those of the nearest beat, on their way to where the other beat of the step has them, if it does."""
        n, (step, share) = self.nearest(t), self.step(t)
        pair = [view.effects(show, self.lay, b) for b in self.beats[step:step + 2]]
        out = []
        for effect in view.effects(show, self.lay, self.beats[n]):
            ends = [next((e for e in some if (e["what"], e["shape"]) == (effect["what"], effect["shape"])), None) for some in pair]
            if all(ends) and ends[1:] and self.places[step] is self.places[step + 1]:
                effect = {**effect, "size": mix(ends[0]["size"], ends[1]["size"], share)}
                for key in ("at", "from", "to"):  # a spot goes to a spot; what is somebody's goes where they go
                    if key in effect and all(isinstance(e[key], list) or e[key] in self.places[n]["spots"] for e in ends):
                        a, b = ([*view.spot(self.places[n], e[key]), 0][:3] for e in ends)
                        effect[key] = [mix(p, q, share) for p, q in zip(a, b)]
            out.append(effect)
        return out

    def pose(self, who, t):
        """(what it is called, what the layout says of it) for the drawing of someone at a moment."""
        name = self.drawing(t).get(who) or self.beats[self.nearest(t)]["who"][who].get("pose", "stand")
        return name, self.lay["people"][who]["poses"][name]


def ways(lay, plan):
    return [Way(lay, plan, shot) for shot in plan["shots"] if shot.get("beats")]


def looks(show, way):
    """The moments at which a shot is looked at, the first and the last of every piece among them: [(the moment, the part of the picture that is
    seen, the stretch of the film that it stands for, from and to, in seconds from the cut to the shot)]."""
    out = []
    for n, piece in enumerate(way.pieces):
        long, part = piece["until"] - piece["at"], way.part(show, n) or WHOLE
        steps = max(2, math.ceil(long / APART)) if way.pieces[1:] else LOOKS - 1
        for k in range(steps + 1):
            since, until = (piece["at"] + long * max(0, min(steps, k + half)) / steps for half in (-0.5, 0.5))
            out.append((piece["from"] + long * k / steps, part, since, until))
    return out


def called(lay, who):
    return lay["people"][who]["name"]


def listed(names):
    names = list(names)
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def twice(show, lay, plan):
    """Whoever is in one picture twice, as lines of text."""
    out, unsaid = [], {}
    for beat in plan["beats"]:
        for who, now in beat["who"].items():
            if "with" in now:
                pose = now["with"], beat["who"][now["with"]].get("pose", "stand")
                if who not in lay["people"][pose[0]]["poses"][pose[1]].get("has", []):
                    unsaid.setdefault(pose, {}).setdefault(who, beat["id"])
    for (who, pose), others in unsaid.items():
        out.append(f"{next(iter(others.values()))}: {listed(called(lay, other) for other in others)} {'is' if len(others) == 1 else 'are'} in "
                   f"{called(lay, who)}'s pose '{pose}', and the layout doesn't say so: \"has\": {json.dumps(list(others))}")
    for way in ways(lay, plan):
        sid = way.shot["id"]
        for t, part, *_ in looks(show, way):
            people, eye, same = way.people(show, t, part), way.eye(t, part), {}
            there = view.present(show, people)
            alone = [f["who"] for f in people if f["file"] and f["who"] in there]
            for who in sorted(there):
                same.setdefault(called(lay, who).lower(), []).append(who)
            out += [f"{sid}: {name} is in the picture twice, as {' and as '.join(them)}" for name, them in same.items() if them[1:]]
            for who in alone:
                double = f"{sid}: {called(lay, who)} is in the picture twice: on their own, and in"
                out += [f"{double} {called(lay, other)}'s pose '{way.pose(other, t)[0]}'"
                        for other in alone if other != who and who in way.pose(other, t)[1].get("has", [])]
                out += [f"{double} the picture of the place that the camera '{eye['from']}' has"] if who in eye.get("has", []) else []
    return list(dict.fromkeys(out))


def again(lay, plan):
    """The actions that are shown twice, as lines of text."""
    out, order = [], {b["id"]: n for n, b in enumerate(plan["beats"])}
    shown, said, drawn, fight = {}, {}, {}, episode.fought(plan)
    for way in ways(lay, plan):
        shot, sid, named, found = way.shot, way.shot["id"], way.shot["beats"], []
        for n, (a, b) in enumerate(zip(named, named[1:])):
            steps = range(order[a], order[b])
            before = next((shown[s] for s in steps if s in shown), None)
            if before:
                found.append(f"{sid}: shows what happens from {a} to {b} again, after {before}: start it on {b}")
            shown.update({s: sid for s in steps if s not in shown})
            for who in (way.beats[n]["who"] if sid in fight else ()):
                if all("at" in beat["who"].get(who, {}) for beat in way.beats[n:n + 2]):
                    change = who, *(way.pose(who, way.times[k])[0] for k in (n, n + 1))
                    if change[1] != change[2] and drawn.setdefault(change, sid) != sid:
                        found.append(f"{sid}: {called(lay, who)} goes from '{change[1]}' to '{change[2]}' again, as in {drawn[change]}: "
                                     "give this one other poses")
        for who, what in shot.get("does", {}).items():
            for text in what if isinstance(what, list) else [what]:
                key = who, " ".join(re.findall(r"\w+", text.lower()))
                if said.setdefault(key, sid) != sid:
                    found.append(f"{sid}: {called(lay, who)} does the same again as in {said[key]}: \"{text}\"")
        out += [] if shot.get("again") else [f"{line}, or say in 'again' why it is seen twice" for line in found]
    return out


def height(man, pose, face):
    """How high above the ground someone's face stands in a pose, in metres; or the top of them, where not both drawings show a `face`."""
    foot = pose.get("foot", [0.5, 1])[1]
    return (foot - (pose["points"]["face"][1] if face else 0)) * man["tall"] * pose.get("tall", 1)


def sizes(show, lay, plan):
    """Whoever has another size after a join, as lines of text."""
    out, before, by_id = [], None, {b["id"]: b for b in plan["beats"]}
    for frame in beats.frames(plan):
        if frame["which"] == "start" and before and not frame["same"]:
            sid, shot, then, now = frame["shot"], beats.shot_of(plan, frame["shot"]), by_id[before["beat"]], by_id[frame["beat"]]
            drawn = [{f["who"] for f in view.figures(show, lay, plan, one) if f["file"]} for one in (before, frame)]
            for who in sorted(drawn[0] & drawn[1]):
                man = lay["people"][who]
                names = [one["poses"].get(who) or beat["who"][who].get("pose", "stand") for one, beat in ((before, then), (frame, now))]
                poses = [man["poses"][name] for name in names]
                if then is now and names[0] != names[1]:
                    face = all(all(0 <= at <= 1 for at in pose.get("points", {}).get("face", (-1,))) for pose in poses)
                    a, b = (height(man, pose, face) for pose in poses)
                    if max(a, b) > SAME * min(a, b):
                        out.append(f"{sid}: {man['name']}'s {'face' if face else 'head'} is {a:.1f} m up as '{names[0]}' before the cut, and "
                                   f"{b:.1f} m as '{names[1]}' after it, at the same moment: give one of the two poses its true 'tall' or 'foot'")
                was, is_now = (beat["who"][who].get("grown", 1) for beat in (then, now))
                if then is not now and was != is_now and shot.get("gap") and not shot.get("transition") and not re.search(
                        rf"\b{re.escape(re.sub(r'^(the|a|an) ', '', man['name'], flags=re.I))}\b", shot["gap"], re.I):
                    out.append(f"{sid}: {man['name']} is {is_now / was:.1f} times as big after the join: say in its 'gap' how that came about")
        before = frame
    return out


def idle(show, lay, plan):
    """Whoever is seen in a shot and does nothing in it, as lines of text."""
    out = []
    for way in ways(lay, plan):
        shot, seen, leads, unsaid = way.shot, set(), {}, []
        for t, part, *_ in looks(show, way):
            seen |= view.present(show, way.people(show, t, part))
            leads.update({who: now["with"] for who, now in way.beats[way.nearest(t)]["who"].items() if "with" in now})
        for who in sorted(seen):
            texts = [beats.does(shot, who, n) for n in range(max(1, len(way.beats) - 1))]
            if not any(texts):
                unsaid += [] if beats.does(shot, leads.get(who, who)) else [who]  # whoever is drawn with someone does what that one does
            elif all(IDLE.fullmatch(text) for text in texts):
                out.append(f"{shot['id']}: {called(lay, who)} only \"{texts[0]}\", and would stand there like a statue: say what moves in them, "
                           "such as a step back, a turn of the head or their hands")
        if unsaid:
            out.append(f"{shot['id']}: {listed(called(lay, who) for who in unsaid)} {'is' if len(unsaid) == 1 else 'are'} in the picture with "
                       "nothing to do: say what they do in 'does'")
    return out


def reasons(lay, plan):
    """What is missing about the cameras that move, as lines of text."""
    out = []
    for way in ways(lay, plan):
        shot, words = way.shot, way.shot.get("camera_move", "").strip()
        words = "" if STILL.fullmatch(words) else words
        if (words or way.moving()) and not shot.get("reacts_to"):
            out.append(f"{shot['id']}: its camera moves, but nothing says what it reacts to: say so in 'reacts_to'")
        if words and not way.moving() and not SHAKES.search(words):
            out.append(f"{shot['id']}: its camera moves only in words (\"{words}\"), so nobody can see it yet: give it the two cameras that it "
                       "moves between")
    return out


def voices(show, lay, plan):
    """Whoever says a line while we can see their mouth, as lines of text."""
    out, first = [], episode.languages(plan)[0]
    rate = episode.rate({**episode.DEFAULTS, **plan.get("rules", {})}, first)
    for way in ways(lay, plan):
        shot, who, words = way.shot, way.shot.get("speaker", "narrator"), episode.words(episode.narration(way.shot, first, first))
        since = shot.get("voice_at", assemble.LEAD)
        for at in [min(shot["seconds"], since + words / rate * k / 4) for k in range(5)] if words and who != "narrator" else ():
            n = max(k for k, piece in enumerate(way.pieces) if piece["at"] <= at + 1e-9)
            if any(f["who"] == who and f["box"][3] >= LIPS and view.face_shows(f) and not f["dark"]
                   for f in view.glimpsed(show, way.people(show, beats.taken(shot, at), way.part(show, n) or WHOLE)).values()):
                out.append(f"{shot['id']}: we see {called(lay, who)}'s face while they say the line, and no lips move in a take: let the voice come "
                           "from out of the picture, turn them away, or give the line to the narrator")
                break
    return out


def shared(one, other):
    """How much two parts of a picture have in common, as a share of all that the two show."""
    both = 1
    for k in (0, 1):
        both *= max(0, min(one[k] + one[2], other[k] + other[2]) - max(one[k], other[k]))
    return both / (one[2] ** 2 + other[2] ** 2 - both)


def pieces(show, lay, plan):
    """What is wrong with the pieces that the edit cuts out of the takes, as lines of text."""
    out = []
    for way in ways(lay, plan):
        parts, sid = [way.part(show, n) for n in range(len(way.pieces))], way.shot["id"]
        out += [f"{sid}: its piece {n} is closer on {called(lay, piece['on'])}, who isn't in the picture then: show somebody who is, or cut it "
                "from another moment" for n, (piece, part) in enumerate(zip(way.pieces, parts), 1) if part is None]
        out += [f"{sid}: its pieces {n} and {n + 1} show nearly the same, so the cut between them looks like a stutter: show one of them closer, "
                f"{(1 / ALIKE) ** 0.5:.1f} times or more, or somebody else" for n, (a, b) in enumerate(zip(parts, parts[1:]), 1)
                if a and b and shared(a, b) > ALIKE]
    return out


def checks(show, lay, plan):
    """{check: [what is wrong, as lines of text]} for all of the above."""
    return {"twice": twice(show, lay, plan), "again": again(lay, plan), "sizes": sizes(show, lay, plan), "does": idle(show, lay, plan),
            "camera": reasons(lay, plan), "voice": voices(show, lay, plan), "pieces": pieces(show, lay, plan)}


def main(argv):
    if len(argv) != 3:
        print("usage: moves.py SHOW_DIR EPISODE_DIR")
        return 2
    try:
        lay, plan, cast = layout.opened(argv[1], argv[2])
        found = layout.misplaced(argv[1], lay, plan, cast) or [line for lines in checks(argv[1], lay, plan).values() for line in lines]
    except (images.Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    print("\n".join(found) or f"ok: every move of {len(ways(lay, plan))} shots is planned")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
