"""Keep an episode's stages in order: each one ends at a gate, and nothing moves on without the person's approval.

    python3 tools/stage.py show SHOW_DIR EPISODE_DIR                          # what is approved, and what comes next
    python3 tools/stage.py start SHOW_DIR EPISODE_DIR                         # from now on it is made in stages
    python3 tools/stage.py check SHOW_DIR EPISODE_DIR [FILE]                  # the automatic checks of the stage it is at
    python3 tools/stage.py approve SHOW_DIR EPISODE_DIR STAGE "Their words." [FILE] [--open=PICTURE,...]
    python3 tools/stage.py approve SHOW_DIR EPISODE_DIR PICTURE "Their words."  # one that was left open, now that it is right
    python3 tools/stage.py back SHOW_DIR EPISODE_DIR STAGE "Why."             # take a stage, and all after it, back

The stages, in order: beats, layout, roughcut, keyframes, animatic, motion, edit, sound, final. SPEC.md ("Stages") says what
each one makes. The rough cut, the animatic, the edit, the sound and the final review are judged by watching a file, so those take
its path. production.json holds where each episode is, and every approval with its date and the person's own words:

    "stage": {"episodes/01-name": {"at": "layout", "approved": {
        "beats": {"on": "2026-01-05", "said": "The beats are fine.", "seal": "3f2a9c01d4e7"}}}}

A stage is approved only when its automatic checks pass, and only with the person's words: never write any they didn't
say. The seal is a short sum of what was approved, with the lines and voices of the first language only: the others follow
once the episode is locked. Of the faces in cast.json it holds those that the episode's own beats show: the characters are in
other episodes too. If that changes afterwards the approval no longer holds, and images.py and shots.py refuse
to make the next thing until it is given again. They also refuse anything that runs ahead of its gate: a still before the
rough cut is approved, a take before the animatic is. An episode made before there were stages has no entry, and works
as it did.

Nothing is paid for before the rough cut is approved: no sheet, no still, no voice and no music, by API or by hand. Until then whoever has
no sheet is a stand-in (tools/standins.py). The layout is approved with those, and the approval lists them ("unpainted"). Once they are
painted, their cut-outs go into the layout without a new approval; before the first still its checks have to pass with them, and its rough
frames be drawn again. The rough cut's approval holds what the stills and the takes must follow: the order of the shots, their beats and
cameras, what everyone does, and what the camera reacts to. The lengths are locked later, with the animatic. An episode that was past this
point before there was a rough cut goes on without one, until it is taken back to the layout or further.

`show` also says how many paid tries each kept still took, whatever became of the others: a number that climbs means that
things are repainted which could be mended for nothing.

"Yes to everything but the end of s08" is an approval too: --open=s08_end (the name tools/keyframes.py gives a picture). The stills of
all the others can then be made. The open one can't, nor any other picture of the same moment, until it is approved by itself, in
their words. Until then only what no other picture uses may change: its beat, its poses, its spots and its camera. Only the beats,
the layout and the rough cut can be approved like that, because the stills are made picture by picture; the gate of the keyframes stays shut.
If the rough cut was approved without it, a new one goes with its approval: `approve SHOW_DIR EPISODE_DIR s08_end "Their words." FILE`.

Every failed check goes into the episode's log (tools/fingerprints.py).
"""

import datetime
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
import episode  # noqa: E402
import images  # noqa: E402
import standins  # noqa: E402
from images import Refused  # noqa: E402

ROUGH = "roughcut"  # the last stage that is free
STAGES = "beats", "layout", ROUGH, "keyframes", "animatic", "motion", "edit", "sound", "final"
WATCHED = ROUGH, "animatic", "edit", "sound", "final"  # judged by watching a file
TIMING = "id", "seconds", "transition", "transition_seconds"
INSIDE = "beat_times", "camera_times", "cuts"  # when things happen within a shot, and where the edit cuts it, if its plan says so
PIECEMEAL = "beats", "layout", ROUGH  # what comes after these is made picture by picture, so they can be approved with one left open
PLAYED = "id", "beats", "camera", "does", "reacts_to", "camera_move", "continuous"  # what the stills and the takes follow a rough cut in
HEARD = "id", "sounds", "ambience", "voice_at", "voice_volume", "music_volume"  # and the line itself


def name_of(show, ep):
    """The episode's name in production.json: its folder, as seen from the show's."""
    show, ep = Path(show).resolve(), Path(ep).resolve()
    return ep.relative_to(show).as_posix() if ep.is_relative_to(show) else ep.name


def where(show, ep):
    """{"at": stage, "approved": {...}} for an episode made in stages, or None."""
    return images.read(Path(show) / "production.json").get("stage", {}).get(name_of(show, ep))


def write(show, ep, entry):
    path = Path(show) / "production.json"
    prod = images.read(path)
    prod.setdefault("stage", {})[name_of(show, ep)] = entry
    path.write_text(json.dumps(prod, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sum_of(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12] if Path(path).is_file() else None


def timing(show, shot):
    """When a shot comes and goes, and how its light turns in the edit, if it does."""
    look = beats.look(shot)
    return [*(shot.get(k) for k in TIMING), *([shot["grade"], sum_of(Path(show) / look)] if look else []),
            *([{k: shot[k] for k in INSIDE if k in shot}] if any(k in shot for k in INSIDE) else [])]


def older(entry):
    """Was an episode past the rough cut before there was one? Then it does without."""
    return ROUGH not in entry["approved"] and (*STAGES, "done").index(entry["at"]) > STAGES.index(ROUGH)


def name_in(frame):
    import keyframes  # here, because it needs more than this file does
    return keyframes.name_of(frame)


def kept(plan, lay, frames):
    """The layout with only the poses, spots and cameras that these pictures use."""
    by_id, poses, spots, cameras = {b["id"]: b for b in plan["beats"]}, set(), set(), set()
    for f in frames:
        beat = by_id[f["beat"]]
        cameras.add((beat["place"], f["camera"]))
        for who, now in beat["who"].items():
            poses.add((who, f["poses"].get(who) or now.get("pose", "stand")))
            spots.add((beat["place"], now.get("at")))
    people = {who: {**man, "poses": {p: v for p, v in man["poses"].items() if (who, p) in poses}} for who, man in lay["people"].items()}
    places = {}
    for name, place in lay["places"].items():
        seen = {c for at, c in cameras if at == name}
        for _ in place["cameras"]:  # and those that they are a part of
            seen |= {place["cameras"][c].get("crop") for c in seen if c in place["cameras"]} - {None}
        places[name] = {**place, "spots": {s: v for s, v in place["spots"].items() if (name, s) in spots},
                        "cameras": {c: v for c, v in place["cameras"].items() if c in seen}}
    return {**lay, "people": people, "places": places}


def spoken(plan, voices):
    """Every shot's line, and the voices picked, in the first language only: the others follow once the episode is locked."""
    first = episode.languages(plan)[0]
    lines = {s["id"]: episode.narration(s, first, first) for s in plan["shots"]}
    return {sid: {first: text} for sid, text in lines.items() if text}, voices and {k: v for k, v in voices.items() if k == first}


def content(show, ep, stage, left=(), unpainted=None, every_face=False):
    """What an approval of a stage is an approval of, but for what belongs to the pictures `left` open alone, and for what was still
    `unpainted` then (standins.waiting). With `every_face` as layouts were sealed until 30 December 2026 (`holds`)."""
    show, ep = Path(show), Path(ep)
    plan, picks = episode.load(ep / "episode.json"), images.load_takes(ep).get("picks", {})
    shots = plan["shots"]
    own = [beats.poster(plan)] if beats.poster(plan) else []
    every = beats.stills(plan, middle=True) if left else []
    moments = {f["beat"] for f in every if name_in(f) in left}
    # what is heard is judged by ear, in the sound stage; and what is on people in the pictures that show it: neither moves anybody
    shown = [{**{k: v for k, v in b.items() if k not in ("hear", "state")}, **({"state": things} if things else {})}
             for b in plan.get("beats", []) for things in [beats.things(plan, b)]]
    if stage == "beats" and left:
        return [[b for b in shown if b["id"] not in moments], [[s["id"], s.get("beats"), s.get("gap")] for s in shots + own],
                [[name_in(f), beats.shot_of(plan, f["shot"]).get("shows", {}).get(f["which"])] for f in every if f["beat"] not in moments]]
    if stage == "beats":
        return [shown if "beats" in plan else None,
                [[s["id"], s.get("beats"), s.get("gap"), *([s["shows"]] if s.get("shows") else [])] for s in shots + own]]
    if stage == "layout":
        lay = {k: v for k, v in images.read(ep / "layout.json").items() if k not in ("ask", "answers")}
        faces = {who: c.get("expressions") for who, c in images.cast_of(show, ep).items() if who in lay["people"]}
        if not every_face:  # only those that its own beats show: the others are there for other episodes
            shown = [who_face for who_face, where in beats.faces(plan).items() if set(where) - moments]
            faces = {who: {face: (known or {}).get(face) for one, face in shown if one == who} for who, known in faces.items()}
        lay, faces = standins.without(lay, faces, unpainted)
        if left:
            rest = [f for f in every if f["beat"] not in moments]
            return [kept(plan, lay, rest), faces, [[name_in(f), f["camera"], f["poses"], f["dark"]] for f in rest]]
        return [lay, faces, [[s["id"], s.get("camera"), s.get("poses"), *([s["dark"]] if s.get("dark") else [])] for s in shots + own]]
    if stage == ROUGH:
        waits = {f["shot"] for f in every if name_in(f) in left}
        return [[s.get(k) for k in PLAYED] for s in shots if s["id"] not in waits]
    if stage == "keyframes":
        files = {f"{f['shot']} {f['which']}": (images.keyframe({"picks": picks}, f), f["look"]) for f in beats.stills(plan)}
        return {name: [file, sum_of(show / file) if file else None, *([sum_of(show / look)] if look else [])] for name, (file, look) in files.items()}
    if stage == "animatic":
        return [timing(show, s) for s in shots]
    if stage == "motion":
        return {sid: [file, sum_of(show / file)] for sid, file in picks.get("shots", {}).items()}
    if stage == "edit":
        import light  # here, because it needs this file
        stand_in = [one for run in picks.get("instead", []) for one in run.get("show", [])]  # for shots, if they are written right (assemble.misfits)
        earlier = {one["id"]: one["take"] for one in stand_in if one.get("id") and one.get("take")}
        used = [*picks.get("shots", {}).items(), *((f"{sid} instead", file) for sid, file in earlier.items())]
        drawn = {sid: images.read(spec) for sid, file in used for spec in [light.home(ep, file)[0]] if spec.is_file()}
        sums = {sid: sum_of(show / file) for sid, file in earlier.items()}
        return [[timing(show, s) for s in shots], picks.get("trims", {}), *([picks["cuts"]] if picks.get("cuts") else []),
                *([{"instead": picks["instead"], "sums": sums}] if picks.get("instead") else []), *([{"light": drawn}] if drawn else [])]
    said, voices = spoken(plan, picks.get("voices"))
    heard = [[[*(s.get(k) for k in HEARD), said.get(s["id"])] for s in shots], plan.get("music_mix"), plan.get("beds"), picks.get("music"), voices]
    return heard if stage == "sound" else [content(show, ep, "edit"), heard]


def seal(show, ep, stage, left=(), unpainted=None, every_face=False):
    text = json.dumps(content(show, ep, stage, left, unpainted, every_face), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def holds(show, ep, stage, done):
    """Is what was approved then still what is there? Until 30 December 2026 a layout was sealed with every face that its people had in the
    cast, those for other episodes too. Such an approval holds as long as none has come since, and the next one that is given seals it like
    the others (`ready`)."""
    rules = (False, True) if stage == "layout" else (False,)
    return done["seal"] in (seal(show, ep, stage, done.get("open", ()), done.get("unpainted"), rule) for rule in rules)


def changed(show, ep, entry):
    """The approved stages whose work is no longer what was approved."""
    return [s for s in STAGES if s in entry["approved"] and not holds(show, ep, s, entry["approved"][s])]


def still_open(show, ep):
    """{picture: why it can't be made yet}: those left open when the rest was approved, and every other one of the same moment."""
    approved = (where(show, ep) or {}).get("approved", {})
    names = list(dict.fromkeys(n for s in PIECEMEAL for n in approved.get(s, {}).get("open", [])))
    shown = {name_in(f): f["beat"] for f in beats.stills(episode.load(Path(ep) / "episode.json"))} if names else {}
    like = {name: name if name in names else next((n for n in names if shown.get(n) == beat), None) for name, beat in shown.items()}
    return {name: (f"{name} isn't approved yet" if name == n else f"{name} shows the same moment as {n}, which isn't approved yet")
            + ": the rest was approved without it" for name, n in like.items() if n}


def paid(show, ep):
    """Refused, as long as the rough cut isn't approved: until then nothing is paid for."""
    entry = where(show, ep)
    if entry is None:
        need(show, ep, STAGES[0])
    elif ROUGH not in entry["approved"] and not older(entry):
        raise Refused(f"nothing is paid for before the rough cut is approved, and this episode is at '{entry['at']}' (stage.py show)")


def painted(show, ep, waited):
    """Refused, unless the layout still holds with what has been painted since it was approved, and is drawn with it. `waited` is what wasn't
    painted then. The pictures that are still open may be anything yet."""
    import layout  # here, because it needs this file
    lay, plan, cast = layout.opened(show, ep)
    found, left = layout.outdated(show, ep, lay, plan), still_open(show, ep)
    if standins.waiting(show, images.read(Path(ep) / "layout.json"), plan, cast) != waited:
        found = layout.problems(show, lay, plan, cast) + found
    theirs = tuple(f"{f['shot']} {f['which']}:" for f in beats.stills(plan) if name_in(f) in left)
    found = [line for line in found if not line.startswith(theirs)]
    if found:
        raise Refused("the layout was approved with stand-ins, and its checks don't pass with what is painted since: " + "; ".join(found))


def need(show, ep, stage, picture=None):
    """Refused, unless every stage before this one is approved, and still is what was approved; and, for one `picture` of it, that one."""
    entry, plan = where(show, ep), episode.load(Path(ep) / "episode.json")
    if entry is None:
        if "beats" in plan:
            raise Refused("the plan has beats, so it is made in stages: begin with stage.py start")
        return
    before = [s for s in STAGES[:STAGES.index(stage)] if s != ROUGH or not older(entry)]
    waiting = next((s for s in before if s not in entry["approved"]), None)
    if waiting:
        raise Refused(f"the {stage} stage comes after {waiting}, which isn't approved yet")
    moved = [s for s in changed(show, ep, entry) if s in before]
    if moved:
        raise Refused(f"the {moved[0]} changed after it was approved on {entry['approved'][moved[0]]['on']}: undo the "
                      f"change, or take it back (stage.py back) and have it approved again")
    if picture in still_open(show, ep):
        raise Refused(still_open(show, ep)[picture])
    waited = entry["approved"].get("layout", {}).get("unpainted")
    if stage == "keyframes" and waited:
        painted(show, ep, waited)


def checks(show, ep, stage, file=None):
    """{check: [what is wrong, as lines of text]} for a stage; a check that found nothing has an empty list."""
    import animatic  # here, because only this needs them, and some of them need this file
    import assemble
    import cuts
    import hear
    import layout
    import light
    import moves
    import roughcut
    import scale
    import takes
    show, ep = Path(show), Path(ep)
    plan = episode.load(ep / "episode.json")
    if stage in WATCHED and not (file and Path(file).is_file()):
        raise Refused(f"the {stage} is judged by watching it: give the file" + (f"; there is no {file}" if file else ""))
    if stage == "beats":
        found = episode.problems(plan) + ([] if "beats" in plan else ["the plan has no beats yet"])
        return {"plan": found, **({} if found else episode.asked(plan))}
    if stage == "layout":
        lay, plan, cast = layout.opened(show, ep)
        gone = [f"{f['shot']} {f['which']}: its rough frame isn't drawn yet (layout.py draw)" for f in layout.drawn(plan)
                if not layout.picture(ep, f).is_file()]
        found = layout.problems(show, lay, plan, cast)
        return {"layout": found + list(dict.fromkeys(gone or ([] if found else layout.outdated(show, ep, lay, plan))))}
    if stage == ROUGH:
        lay, plan, _ = layout.opened(show, ep)
        return {**moves.checks(show, lay, plan), "rhythm": beats.rhythm(plan), "light": beats.stray(plan), "film": roughcut.problems(show, ep, file)}
    if stage == "keyframes":
        return {"scale": scale.stills(show, ep), "colour": takes.colours_of_stills(show, ep)}
    if stage == "animatic":
        return {"animatic": animatic.problems(show, ep, file)}
    if stage == "motion":
        return takes.picked(show, ep)
    assemble.shape(plan)
    earlier = {"instead": assemble.misfits(plan, images.load_takes(ep))}
    if any(earlier.values()):
        return earlier  # nobody can say where its cuts belong
    found = cuts.checks(file, assemble.as_cut(plan, images.load_takes(ep))[0])
    if stage == "edit":
        return {**earlier, **{k: found[k] for k in ("cuts", "settle")}, "light": light.problems(show, ep) if "beats" in plan else []}
    like = next((show / f for f in images.load_takes(ep).get("picks", {}).get("shots", {}).values()), None)
    cut = assemble.cutting_list(show, plan, images.load_takes(ep), images.cast_of(show, ep), episode.languages(plan)[0], True, ep)
    whole = {"file": assemble.faults(file, cut, like)}
    heard = {"contact": beats.silent(plan), "hear": hear.missing(plan)}
    return {"jump": found["jump"], **heard, **whole} if stage == "sound" else {**found, **heard, **whole}


def check(show, ep, stage, file=None):
    """Run a stage's checks and log what failed. Returns the lines."""
    import fingerprints
    found = fingerprints.logged(ep, stage, checks(show, ep, stage, file), file)
    return [line for lines in found.values() for line in lines]


def begin(show, ep):
    if where(show, ep):
        raise Refused(f"{name_of(show, ep)} already has its stages")
    write(show, ep, {"at": STAGES[0], "approved": {}})


def ready(show, ep, entry, stages, said, file=None):
    """Refused, unless there are the person's words, the checks of these stages pass, and what was approved before still holds. That is sealed again
    then, as it would be today."""
    if not said.strip():
        raise Refused("an approval needs the person's own words")
    found = [line for s in stages for line in check(show, ep, s, file if s in WATCHED else None)]
    if found:
        raise Refused("the automatic checks come first: " + "; ".join(found))
    moved = changed(show, ep, entry)
    if moved:
        raise Refused(f"the {moved[0]} changed after it was approved: undo the change, or take it back first")
    for s, done in entry["approved"].items():
        done["seal"] = seal(show, ep, s, done.get("open", ()), done.get("unpainted"))


def approve(show, ep, what, said, file=None, today=None, leave=()):
    """Record the person's approval of the stage the episode is at, but for the pictures they `leave` open, and move on to the next;
    or of a picture that was left open."""
    entry, today = where(show, ep), today or datetime.date.today().isoformat()
    if entry is None:
        raise Refused("this episode has no stages yet: begin with stage.py start")
    if what not in STAGES:
        waiting = [s for s in PIECEMEAL if what in entry["approved"].get(s, {}).get("open", [])]
        if not waiting:
            raise Refused(f"there is no open picture '{what}'")
        ready(show, ep, entry, waiting, said, file)
        for s in waiting:
            done = entry["approved"][s]
            rest = [n for n in done.pop("open") if n != what]
            done.update({"open": rest} if rest else {}, seal=seal(show, ep, s, rest, done.get("unpainted")),
                        **({"file": Path(file).name, "sum": sum_of(file)} if s in WATCHED else {}))
            done.setdefault("then", []).append({"on": today, "of": what, "said": said.strip()})
        write(show, ep, entry)
        return
    if what != entry["at"]:
        raise Refused(f"it is at '{entry['at']}', so '{what}' can't be approved now")
    if leave and what not in PIECEMEAL:
        raise Refused(f"only the {', the '.join(PIECEMEAL[:-1])} and the {PIECEMEAL[-1]} can be approved with a picture left open: what comes after "
                      f"the {what} needs them all")
    plan = episode.load(Path(ep) / "episode.json")
    unknown = [n for n in leave if n not in {name_in(f) for f in beats.stills(plan)}]
    if unknown:
        raise Refused(f"the plan has no picture '{unknown[0]}'")
    if what not in PIECEMEAL and still_open(show, ep):
        raise Refused(next(iter(still_open(show, ep).values())))
    ready(show, ep, entry, [what], said, file)
    waits = standins.waiting(show, images.read(Path(ep) / "layout.json"), plan, images.cast_of(show, ep)) if what == "layout" else {}
    entry["approved"][what] = {"on": today, "said": said.strip(), **({"open": list(leave)} if leave else {}),
                               **({"unpainted": waits} if waits else {}), "seal": seal(show, ep, what, leave, waits),
                               **({"file": Path(file).name, "sum": sum_of(file)} if what in WATCHED else {})}
    entry["at"] = (*STAGES, "done")[STAGES.index(what) + 1]
    write(show, ep, entry)


def back(show, ep, stage, why, today=None):
    """Take back the approval of a stage and of all that came after it."""
    entry = where(show, ep)
    if entry is None or stage not in entry["approved"]:
        raise Refused(f"'{stage}' isn't approved, so there is nothing to take back")
    if not why.strip():
        raise Refused("say why")
    entry["approved"] = {s: entry["approved"][s] for s in STAGES[:STAGES.index(stage)] if s in entry["approved"]}
    entry["at"] = stage
    entry.setdefault("taken_back", []).append({"on": today or datetime.date.today().isoformat(), "stage": stage, "why": why.strip()})
    write(show, ep, entry)


def tries(ep):
    """How many paid tries the stills took for each one that is picked, as a line to print; or none, if none was paid for."""
    takes = images.load_takes(ep)
    paid = sum(1 for c in takes["calls"] if c["step"] == "stills" and c.get("cost"))
    kept = len({f for ends in ("stills", "ends") for f in takes.get("picks", {}).get(ends, {}).values()})
    if not paid:
        return []
    return [f"  stills: {paid} paid tries" + (f" for {kept} kept, {paid / kept:.1f} each" if kept else ", none kept yet")]


def told(show, ep):
    """Where an episode is, as lines to print."""
    entry = where(show, ep)
    if entry is None:
        return [f"{name_of(show, ep)}: made without stages"]
    moved, out = changed(show, ep, entry), [name_of(show, ep)]
    for s in STAGES:
        done = entry["approved"].get(s)
        out.append(f"  {s:10}" + (f"approved {done['on']}: \"{done['said']}\"" + (f" ({done['file']})" if "file" in done else "")
                                  + "".join(f"; {t['of']} on {t['on']}: \"{t['said']}\"" for t in done.get("then", []))
                                  + (f", but for {', '.join(done['open'])}" if done.get("open") else "")
                                  + (", but it has changed since" if s in moved else "") if done
                                  else "<- here" if s == entry["at"] else "none: this episode was past it before there was one"
                                  if s == ROUGH and older(entry) else ""))
        if s == "edit":
            import assemble  # here, because it needs this file
            log = images.load_takes(ep)
            wrong = assemble.misfits(episode.load(Path(ep) / "episode.json"), log)
            out += [f"  {'':10}{line}" for line in wrong or [
                f"in the place of {', '.join(run['shots'])}: " + ", ".join(f"{one['id']} ({Path(one['take']).name})" for one in run["show"])
                + f": {run['why']}" for run in log.get("picks", {}).get("instead", [])]]
    return [line.rstrip() for line in out + tries(ep)]


def known(what, args):
    """Is this a stage, or a picture that waits for its approval?"""
    try:
        return args[2] in STAGES or what == "approve" and args[2] in still_open(*args[:2])
    except (OSError, ValueError, KeyError):
        return False


def main(argv):
    leave = [n for a in argv if a.startswith("--open=") for n in a[7:].split(",") if n]
    what, args = (argv[1:2] or [""])[0], [a for a in argv[2:] if not a.startswith("--open=")]
    if len(args) not in {"show": (2,), "start": (2,), "check": (2, 3), "approve": (4, 5), "back": (4,)}.get(what, ()) or (
            what in ("approve", "back") and not known(what, args)) or leave and what != "approve":
        print("usage: stage.py show|start SHOW_DIR EPISODE_DIR\n       stage.py check SHOW_DIR EPISODE_DIR [FILE]\n"
              '       stage.py approve SHOW_DIR EPISODE_DIR STAGE|PICTURE "Their words." [FILE] [--open=PICTURE,...]\n'
              '       stage.py back SHOW_DIR EPISODE_DIR STAGE "Why."\n       stages: ' + ", ".join(STAGES))
        return 2
    try:
        if what == "check":
            entry = where(*args[:2])
            if entry is None or entry["at"] not in STAGES:
                raise Refused("there is no stage to check: " + (told(*args[:2])[0] if entry is None else "all are approved"))
            found = check(*args[:2], entry["at"], *args[2:])
            print("\n".join(found) or f"ok: the checks of the {entry['at']} stage pass; it needs the person's approval")
            return 1 if found else 0
        {"show": lambda *a: None, "start": begin, "approve": approve, "back": back}[what](*args, **({"leave": leave} if leave else {}))
        print("\n".join(told(*args[:2])))
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
