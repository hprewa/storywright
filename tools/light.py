"""Draw a take's light over it: the beams, glows, flashes and impacts that the plan has, and that nobody asked the video model for.

    python3 tools/light.py SHOW_DIR EPISODE_DIR                          # which takes have their light, and what is missing
    python3 tools/light.py SHOW_DIR EPISODE_DIR SHOT_ID [--new]          # draw the light over the shot's picked take
    python3 tools/light.py SHOW_DIR EPISODE_DIR SHOT_ID --look OUT.jpg   # a sheet of what came out, with a grid over it
    python3 tools/light.py SHOW_DIR EPISODE_DIR thumbnail                # the thumbnail with its light on

Light costs nothing here and comes at the very frame that it should, and it looks the same in every shot. A video model draws another one in
every take. So a beat has its light as an effect (tools/layout.py) and says in "filmed" what the camera sees without it (tools/beats.py). The
rough cut shows the light, the stills and takes are made without it, and this puts it back, over the take that is picked.

The first run for a take writes a draft, EPISODE_DIR/light/s08_take3.json, and draws it over the take, as light/s08_take3.mp4. The draft has every
light where the plan has it, a point for each quarter of a second. Nobody in a take is quite where they were drawn, so look at the sheet and put
the points right: "giant.mouth" is one way under "points", and every light that comes from there goes along. Then run it again. The file stays as it
is until --new asks for another draft. tools/effects.py says what may stand in it, and draws it. A light burns from half-way between the beat
before and its first beat to half-way to the first one without it, or from and to just before that beat if a blow lands in it, as in the rough
cut: move its "from" to the moment when the mouth is open.

The edit takes the lit film in the place of the take, and stops if the plan has light that isn't drawn, or if a film was drawn before its take or
its light changed. Stills are lit in the same way for the boards and the animatic, from the plan alone.
"""

import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble  # noqa: E402
import beats  # noqa: E402
import effects  # noqa: E402
import grade  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import moves  # noqa: E402
import stage  # noqa: E402
import takes as filmed  # noqa: E402
import view  # noqa: E402
from images import Refused  # noqa: E402

STEP = 0.25  # seconds from one point of a way to the next
GROWS, FADES, EARLY = {"beam": 0.12, "glow": 0.3}, 0.15, 0.1  # how long a light takes to come and to go (tools/effects.py), and a little more
DIM = 0.3  # how much darker the rest gets while a light burns
CORE = {"beam": 0.6, "glow": 0.35}  # how wide its bright core is, as a share of what the rough frame draws: that one is soft to its edge
STILL, SAME = 0.004, 0.08  # a point that moves less than this, in pictures, stands still; a size that changes by a smaller share doesn't
ENDS = {"beam": {"start": "from", "end": "to"}, "glow": {"at": "at"}}  # what the places of a light are called there, and in the plan
SHEET = 12, 3  # pictures on the sheet, and how many of them side by side


def home(ep, file):
    """(what is drawn over a take, the take with it drawn), for a take or a still by its file."""
    name = Path(file).stem
    return Path(ep) / "light" / f"{name}.json", Path(ep) / "light" / f"{name}{Path(file).suffix}"


def record(film):
    return Path(f"{film}.json")


def made_of(show, ep, file):
    return [stage.sum_of(Path(show) / file), stage.sum_of(home(ep, file)[0])]


def put(effect, place, eye, people):
    """Where a beam or a glow is in a picture, and how large it is there: ({"start": [across, down], ...}, {"wide": ..., ...}). None if it begins
    or ends behind the camera."""
    ends = ENDS[effect["shape"]]
    if not all(view.in_front(effect[k], place, eye, people) for k in ends.values()):
        return None
    spots = {name: view.where(effect[k], place, eye, people) for name, k in ends.items()}
    sizes = {"wide": "start", "end_wide": "end"} if effect["shape"] == "beam" else {"size": "at"}
    return {name: [x, y] for name, (x, y, _) in spots.items()}, {
        key: min(effects.MOST[key], CORE[effect["shape"]] * effect["size"] * spots[at][2]) for key, at in sizes.items()}


def style(effect):
    """What the plan says of how a light looks, in the words of tools/effects.py."""
    return {k: effect[k] for k in effects.TAKES[effect["shape"]] if k in effect}


def burning(way):
    """[[a beam or a glow of a shot, when it comes, when it goes]], in moments of what happens in it, as the rough cut has it (moves.Way.effects)."""
    out, edges = [], [0, *way.turns, way.secs]
    for n, beat in enumerate(way.beats):
        for e in beats.lights(beat, beats.SHINES):
            goes_on = next((run for run in out if (run[0]["what"], run[0]["shape"], run[2]) == (e["what"], e["shape"], edges[n])), None)
            if goes_on:
                goes_on[2] = edges[n + 1]
            else:
                out.append([e, edges[n], edges[n + 1]])
    return out


def at_moment(show, way, light, since, until, m):
    """A light of a shot, as it is at a moment of the time in which it burns, and what the camera sees then: (the effect, place, camera, people)."""
    m = min(until - 1e-3, max(since, m))  # half-way to the next beat, that beat's light takes over
    now = next(e for e in way.effects(show, m) if (e["what"], e["shape"]) == (light["what"], light["shape"]))
    return now, way.places[way.nearest(m)], way.eye(m), way.people(show, m)


def shown(show, way):
    """The runs (`burning`) of a shot's light of which its film shows anything."""
    def visible(light, since, until):
        some = [max(since, p["from"]) + k * STEP for p in way.pieces for k in range(math.ceil((min(until, p["to"]) - max(since, p["from"])) / STEP) + 1)
                if max(since, p["from"]) + k * STEP <= min(until, p["to"])]
        return any(view.shows(*at_moment(show, way, light, since, until, m)) > view.SPECK for m in some)
    return [run for run in burning(way) if visible(*run)]


def wanted(show, lay, plan, shot):
    """What the light is called that the plan has in a shot, and that its film shows."""
    if not shot.get("beats") or shot.get("made_in", "video") != "video" or not any(
            beats.lights(b) for b in plan["beats"] if b["id"] in shot["beats"]):
        return []
    way = moves.Way(lay, plan, shot)
    return list(dict.fromkeys([light["what"] for light, *_ in shown(show, way)] + [e["what"] for e, _ in beats.strikes(plan, shot)]))


def tidy(course):
    """A way with no more in it than there is to say: one place, if it hardly moves."""
    course = [[round(t, 3), *(round(c, 4) for c in at)] for t, at in course]
    if all(max(p[i] for p in course) - min(p[i] for p in course) < STILL for i in (1, 2)):
        return [round(sum(p[i] for p in course) / len(course), 4) for i in (1, 2)]
    return course


def grown(sizes):
    """A size as one number, unless it changes for everyone to see."""
    least, most = (f(size for _, size in sizes) for f in (min, max))
    return round((least + most) / 2, 4) if most - least <= SAME * most else [[round(t, 3), round(size, 4)] for t, size in sizes]


def draft(show, ep, lay, plan, shots, takes, file):
    """What is drawn over a take, as the plan has it, for tools/effects.py: {"dim", "points", "effects"}. `shots` are those that use the take."""
    long, points, out = assemble.seconds_of(Path(show) / file), {}, []
    for shot in shots:
        way = moves.Way(lay, plan, shot)
        lie = filmed.pieces(shot, takes, file, long, beats.spare(plan, shot["id"]))
        every, (begins, ends) = [], (lie[0][0], lie[-1][1])  # [(moment, second of the take)] of all that the film shows
        for p, (a, b) in zip(way.pieces, lie):
            many = max(1, math.ceil((p["to"] - p["from"]) / STEP))
            every += [(p["from"] + k / many * (p["to"] - p["from"]), a + k / many * (b - a)) for k in range(many + 1)
                      if not every or a + k / many * (b - a) > every[-1][1] + 0.02]

        def second(moment):
            """Where a moment lies in the take. One that the film leaves out comes when the film goes on after it."""
            n = next((n for n, p in enumerate(way.pieces) if moment <= p["to"]), len(way.pieces) - 1)
            p, (a, b) = way.pieces[n], lie[n]
            return a + max(0, moment - p["from"]) * (b - a) / (p["to"] - p["from"])

        def theirs(at):
            """The name of a point of somebody, whose way goes through the whole shot, or None for a spot of the place."""
            if not isinstance(at, str) or any(at in place["spots"] for place in way.places):
                return None
            name = at if at not in points or points[at] in made else f"{at} in {shot['id']}"
            if name not in points:
                seen = [(t, (way.places[way.nearest(m)], way.eye(m), way.people(show, m))) for m, t in every]
                points[name] = tidy([(t, view.where(at, *now)[:2]) for t, now in seen if view.in_front(at, *now)] or [(0, (0.5, 0.5))])
                made.append(points[name])
            return name

        made = []
        for light, since, until in shown(show, way):
            mine = [(m, t) for m, t in every if since - 1e-6 <= m <= until + 1e-6]
            mine = mine or [((since + until) / 2, second((since + until) / 2))]
            there = [(t, put(*at_moment(show, way, light, since, until, m))) for m, t in mine]
            there = [(t, now) for t, now in there if now]
            comes, goes = second(since), second(until)
            entry = {"kind": light["shape"], "what": light["what"]}
            if since == 0:  # it burns already when the shot begins
                early = max(0, begins - GROWS[light["shape"]] - EARLY)
                entry.update({"from": early} | ({"grow": round(begins - early, 3)} if begins - early < GROWS[light["shape"]] else {}))
            else:
                entry["from"] = comes
            if until == way.secs:  # and it still does when that ends
                late = min(long, ends + FADES + EARLY)
                entry.update({"to": late} | ({"fade": round(max(0, late - ends), 3)} if late - ends < FADES else {}))
            else:
                entry["to"] = goes
            entry.update({k: round(entry[k], 3) for k in ("from", "to")})
            for name, key in ENDS[light["shape"]].items():
                known = theirs(light[key])
                if not known:
                    course = tidy([(t, spots[name]) for t, (spots, _) in there])
                    called = light["what"] if name == "at" else f"the {name} of {light['what']}"
                    known = next((k for k, v in points.items() if v == course), called if called not in points else f"{called} in {shot['id']}")
                    points[known] = course
                entry[name] = known
            entry["colour"] = light["colour"]
            entry.update({key: grown([(t, sizes[key]) for t, (_, sizes) in there]) for key in there[0][1][1]})
            if entry.get("end_wide") == entry.get("wide"):
                entry.pop("end_wide", None)
            out.append({**entry, **style(light)})
        for blow, moment in beats.strikes(plan, shot):
            m, when = max(0, moment), max(0, begins + moment) if moment < 0 else second(moment)
            now = way.places[way.nearest(m)], way.eye(m), way.people(show, m)
            centre = [round(min(1, max(0, c)), 4) for c in view.where(blow["at"], *now)[:2]] if view.in_front(blow["at"], *now) else [0.5, 0.5]
            out.append({"kind": blow["shape"], "what": blow["what"], "at": round(when, 3), "centre": theirs(blow["at"]) or centre, **style(blow)})
    return {"dim": DIM, "points": points, "effects": out}


def written(plan):
    """A draft as text that a person can read and change: a line for each point and for each light."""
    points = ",\n  ".join(f"{json.dumps(name, ensure_ascii=False)}: {json.dumps(where)}" for name, where in plan["points"].items())
    lights = ",\n  ".join(json.dumps(one, ensure_ascii=False) for one in plan["effects"])
    return f'{{"dim": {plan["dim"]},\n "points": {{\n  {points}}},\n "effects": [\n  {lights}]}}\n'


def outdated(show, ep, file):
    """Was the lit film of a take drawn before the take or its light changed, or never? In words, or None."""
    spec, film = home(ep, file)
    if not film.is_file() or not record(film).is_file():
        return f"the light in {spec.name} isn't drawn over it yet"
    was, now = images.read(record(film))["made_of"], made_of(show, ep, file)
    return None if was == now else f"{film.name} was drawn before {'the take' if was[0] != now[0] else 'its light'} changed"


def lit(show, ep, plan, shot, file, review=False):
    """The film in the show that the edit uses for a take: with its light drawn over it, if it has any. Refused if that is missing or old; in a
    `review`, which is a cut of what is there so far, the take itself stands in for it."""
    spec, film = home(ep, file)
    if spec.is_file():
        old = outdated(show, ep, file)
        if old and not review:
            raise Refused(f"{shot['id']}: {old}: run tools/light.py")
        return file if old else os.path.relpath(film, show)
    lacks = wanted(show, layout.load(ep), plan, shot) if any(map(beats.lights, plan.get("beats", []))) else []
    if lacks and not review:
        raise Refused(f"{shot['id']}: the plan has {' and '.join(lacks)}, and nothing is drawn over {Path(file).name} yet: run tools/light.py")
    return file


def problems(show, ep):
    """What is wrong with the light of the takes that the edit shows, for its approval, as lines of text."""
    lay, plan, _ = layout.opened(show, ep)
    plan, takes = assemble.as_cut(plan, images.load_takes(ep))
    out, picks = [], takes.get("picks", {}).get("shots", {})
    for shot in plan["shots"]:
        sid, file = shot["id"], picks.get(shot["id"])
        if not file or not (Path(show) / file).is_file():
            continue
        spec, lacks = home(ep, file)[0], wanted(show, lay, plan, shot)
        if not spec.is_file():
            out += [f"{sid}: the plan has {' and '.join(lacks)}, and nothing is drawn over {Path(file).name} yet (tools/light.py)"] if lacks else []
            continue
        there = {one.get("what") for one in images.read(spec)["effects"]}
        out += [f"{sid}: the plan has {what}, and {spec.name} doesn't: add it there, or take it out of the beat" for what in lacks if what not in there]
        if outdated(show, ep, file):
            out.append(f"{sid}: {outdated(show, ep, file)} (tools/light.py)")
    return out


def still(show, ep, lay, plan, frame, file):
    """A picked still as the film shows it: with the light on it that the edit draws, and then the look, if the edit turns its light."""
    if frame["lit"]:
        beat = next(b for b in plan["beats"] if b["id"] == frame["beat"])
        place = lay["places"][beat["place"]]
        eye, people, out = view.camera(place, frame["camera"]), view.figures(show, lay, plan, frame), []
        for light in beats.lights(beat, beats.SHINES):
            there = put(light, place, eye, people)
            if there and view.shows(light, place, eye, people) > view.SPECK:
                out.append({"kind": light["shape"], "from": 0, "to": 2, "colour": light["colour"], **there[0], **there[1], **style(light)})
        if out:  # its name has the beat in it: two shots that share a still may have different light on it
            lit_still = Path(ep) / "light" / f"{Path(file).stem}_{frame['beat']}{Path(file).suffix}"
            file = effects.still(Path(show) / file, {"dim": DIM, "effects": out}, lit_still).resolve()
    return grade.shown(show, frame, file)


def sheet(show, ep, sid, out):
    """Pictures of a shot's take as the film uses it, with its light on if it is drawn, and a grid of tenths over them, to read places off."""
    _, plan, _ = layout.opened(show, ep)
    takes = images.load_takes(ep)
    file, shot = takes.get("picks", {}).get("shots", {}).get(sid), beats.shot_of(plan, sid)
    if not file or not (Path(show) / file).is_file():
        raise Refused(f"{sid}: no picked take")
    source = home(ep, file)[1] if home(ep, file)[1].is_file() else Path(show) / file
    lie = filmed.pieces(shot, takes, file, assemble.seconds_of(Path(show) / file), beats.spare(plan, sid))
    (many, across), first, last = SHEET, round(lie[0][0] * assemble.FPS), round(lie[-1][1] * assemble.FPS) - 1
    on = sorted({round(first + k * (last - first) / (many - 1)) for k in range(many)})
    chain = (f"fps={assemble.FPS},select='{'+'.join(f'eq(n,{n})' for n in on)}',scale=640:360,drawgrid=w=iw/10:h=ih/10:c=white@0.35," + "".join(
        f"drawtext=text='{n / assemble.FPS:.2f} s':enable='eq(n,{k})':fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6:x=6:y=6,"
        for k, n in enumerate(on)) + f"tile={across}x{math.ceil(len(on) / across)}:padding=6")
    assemble.ffmpeg("-i", str(source), "-vf", chain, "-frames:v", "1", "-update", "1", "-q:v", "3", str(out))
    return [f"wrote {out}: {len(on)} moments of {source.name}, from {on[0] / assemble.FPS:.2f} to {on[-1] / assemble.FPS:.2f} s; a line for every tenth"]


def make(show, ep, sid, new=False):
    """Draw the light over a shot's picked take, from a draft if there is none yet, or over the thumbnail. Returns the lines to print."""
    lay, plan, _ = layout.opened(show, ep)
    takes = images.load_takes(ep)
    if sid == beats.THUMBNAIL:
        frame = next((f for f in beats.stills(plan) if f["shot"] == sid or beats.poster(plan) is None and plan.get("thumbnail") == (
            f["shot"] + ("_end" if f["which"] == "end" else ""))), None)
        file = frame and images.keyframe(takes, frame)
        if not file:
            raise Refused("no picked still for the thumbnail yet")
        return [f"the thumbnail as people will see it: {still(show, ep, lay, plan, frame, file)}"]
    picks = takes.get("picks", {}).get("shots", {})
    file = picks.get(sid)
    if not file or not (Path(show) / file).is_file():
        raise Refused(f"{sid}: no picked take in takes.json (picks, shots)")
    (spec, film), lines = home(ep, file), []
    if new or not spec.is_file():
        if not wanted(show, lay, plan, beats.shot_of(plan, sid)):
            raise Refused(f"{sid}: the plan has no light in it that the film shows")
        shots = [s for s in plan["shots"] if picks.get(s["id"]) == file and s.get("beats")]
        text = written(draft(show, ep, lay, plan, shots, takes, file))
        spec.parent.mkdir(exist_ok=True)
        spec.write_text(text, encoding="utf-8")
        lines.append(f"wrote {spec}: a draft from the plan. See with --look where each light really belongs, change its points, and run this again")
    effects.laid(Path(show) / file, images.read(spec), film)
    record(film).write_text(json.dumps({"made_of": made_of(show, ep, file)}) + "\n", encoding="utf-8")
    return [*lines, f"wrote {film}"]


def told(show, ep):
    """(the lines that say which takes have their light, is anything missing)."""
    lay, plan, _ = layout.opened(show, ep)
    plan, takes = assemble.as_cut(plan, images.load_takes(ep))
    picks, out = takes.get("picks", {}).get("shots", {}), []
    for shot in plan["shots"]:
        what, file = wanted(show, lay, plan, shot), picks.get(shot["id"])
        if what and file and home(ep, file)[0].is_file():
            out.append(f"{shot['id']}: {', '.join(what)}: {outdated(show, ep, file) or f'drawn over {Path(file).name}'}")
        elif what:
            out.append(f"{shot['id']}: {', '.join(what)}: {f'nothing is drawn over {Path(file).name} yet' if file else 'no picked take yet'}")
    wrong = problems(show, ep)
    return out + [line for line in wrong if "doesn't" in line] or ["the plan has no light that the edit draws"], bool(wrong)


def main(argv):
    new, args = "--new" in argv, [a for a in argv[1:] if a != "--new"]
    look = args[3:4] == ["--look"] and len(args) == 5
    if not look and (len(args) not in (2, 3) or new and len(args) == 2 or any(a.startswith("--") for a in args)):
        print("usage: light.py SHOW_DIR EPISODE_DIR [SHOT_ID [--new]]\n       light.py SHOW_DIR EPISODE_DIR SHOT_ID --look OUT.jpg\n"
              "       light.py SHOW_DIR EPISODE_DIR thumbnail")
        return 2
    try:
        lines, wrong = (sheet(*args[:3], args[4]), False) if look else (make(*args, new=new), False) if args[2:] else told(*args)
        print("\n".join(lines))
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    return int(wrong)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
