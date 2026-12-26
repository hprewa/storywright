"""Keep an episode's stages in order: each one ends at a gate, and nothing moves on without the person's approval.

    python3 tools/stage.py show SHOW_DIR EPISODE_DIR                          # what is approved, and what comes next
    python3 tools/stage.py start SHOW_DIR EPISODE_DIR                         # from now on it is made in stages
    python3 tools/stage.py check SHOW_DIR EPISODE_DIR [FILE]                  # the automatic checks of the stage it is at
    python3 tools/stage.py approve SHOW_DIR EPISODE_DIR STAGE "Their words." [FILE]
    python3 tools/stage.py back SHOW_DIR EPISODE_DIR STAGE "Why."             # take a stage, and all after it, back

The stages, in order: beats, layout, keyframes, animatic, motion, edit, sound, final. SPEC.md ("Stages") says what
each one makes. The animatic, the edit, the sound and the final review are judged by watching a file, so those take
its path. production.json holds where each episode is, and every approval with its date and the person's own words:

    "stage": {"episodes/01-name": {"at": "layout", "approved": {
        "beats": {"on": "2026-01-05", "said": "The beats are fine.", "seal": "3f2a9c01d4e7"}}}}

A stage is approved only when its automatic checks pass, and only with the person's words: never write any they didn't
say. The seal is a short sum of what was approved. If that changes afterwards the approval no longer holds, and
images.py and shots.py refuse to make the next thing until it is given again. They also refuse anything that runs ahead
of its gate: a still before the layout is approved, a take before the animatic is. Sheets can always be made. An
episode made before there were stages has no entry, and works as it did.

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
from images import Refused  # noqa: E402

STAGES = "beats", "layout", "keyframes", "animatic", "motion", "edit", "sound", "final"
WATCHED = "animatic", "edit", "sound", "final"  # judged by watching a file
TIMING = "id", "seconds", "transition", "transition_seconds"
HEARD = "id", "sounds", "ambience", "voice_at", "voice_volume", "music_volume", "narration"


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


def content(show, ep, stage):
    """What an approval of a stage is an approval of."""
    show, ep = Path(show), Path(ep)
    plan, picks = episode.load(ep / "episode.json"), images.load_takes(ep).get("picks", {})
    shots = plan["shots"]
    own = [beats.poster(plan)] if beats.poster(plan) else []
    if stage == "beats":
        return [plan.get("beats"), [[s["id"], s.get("beats"), s.get("gap"), *([s["shows"]] if s.get("shows") else [])] for s in shots + own]]
    if stage == "layout":
        lay = {k: v for k, v in images.read(ep / "layout.json").items() if k not in ("ask", "answers")}
        faces = {who: c.get("expressions") for who, c in images.cast_of(show).items() if who in lay["people"]}
        return [lay, faces, [[s["id"], s.get("camera"), s.get("poses"), *([s["dark"]] if s.get("dark") else [])] for s in shots + own]]
    if stage == "keyframes":
        files = {f"{f['shot']} {f['which']}": images.keyframe({"picks": picks}, f) for f in beats.stills(plan)}
        return {name: [file, sum_of(show / file) if file else None] for name, file in files.items()}
    if stage == "animatic":
        return [[s.get(k) for k in TIMING] for s in shots]
    if stage == "motion":
        return {sid: [file, sum_of(show / file)] for sid, file in picks.get("shots", {}).items()}
    if stage == "edit":
        return [[[s.get(k) for k in TIMING] for s in shots], picks.get("trims", {})]
    heard = [[[s.get(k) for k in HEARD] for s in shots], plan.get("music_mix"), plan.get("beds"), picks.get("music"), picks.get("voices")]
    return heard if stage == "sound" else [content(show, ep, "edit"), heard]


def seal(show, ep, stage):
    text = json.dumps(content(show, ep, stage), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def changed(show, ep, entry):
    """The approved stages whose work is no longer what was approved."""
    return [s for s in STAGES if s in entry["approved"] and seal(show, ep, s) != entry["approved"][s]["seal"]]


def need(show, ep, stage):
    """Refused, unless every stage before this one is approved, and still is what was approved."""
    entry, plan = where(show, ep), episode.load(Path(ep) / "episode.json")
    if entry is None:
        if "beats" in plan:
            raise Refused("the plan has beats, so it is made in stages: begin with stage.py start")
        return
    before = STAGES[:STAGES.index(stage)]
    waiting = next((s for s in before if s not in entry["approved"]), None)
    if waiting:
        raise Refused(f"the {stage} stage comes after {waiting}, which isn't approved yet")
    moved = [s for s in changed(show, ep, entry) if s in before]
    if moved:
        raise Refused(f"the {moved[0]} changed after it was approved on {entry['approved'][moved[0]]['on']}: undo the "
                      f"change, or take it back (stage.py back) and have it approved again")


def checks(show, ep, stage, file=None):
    """{check: [what is wrong, as lines of text]} for a stage; a check that found nothing has an empty list."""
    import animatic  # here, because only this needs them, and some of them need this file
    import assemble
    import cuts
    import layout
    import scale
    import takes
    show, ep = Path(show), Path(ep)
    plan = episode.load(ep / "episode.json")
    if stage in WATCHED and not (file and Path(file).is_file()):
        raise Refused(f"the {stage} is judged by watching it: give the file" + (f"; there is no {file}" if file else ""))
    if stage == "beats":
        return {"plan": episode.problems(plan) + ([] if "beats" in plan else ["the plan has no beats yet"])}
    if stage == "layout":
        lay, plan, cast = layout.opened(show, ep)
        gone = [f"{f['shot']} {f['which']}: its rough frame isn't drawn yet (layout.py draw)" for f in beats.stills(plan, middle=True)
                if not layout.picture(ep, f).is_file()]
        return {"layout": layout.problems(show, lay, plan, cast) + gone}
    if stage == "keyframes":
        return {"scale": scale.stills(show, ep), "colour": takes.colours_of_stills(show, ep)}
    if stage == "animatic":
        return {"animatic": animatic.problems(show, ep, file)}
    if stage == "motion":
        return takes.picked(show, ep)
    found = cuts.checks(file, plan)
    if stage == "edit":
        return {k: found[k] for k in ("cuts", "settle")}
    like = next((show / f for f in images.load_takes(ep).get("picks", {}).get("shots", {}).values()), None)
    cut = assemble.cutting_list(show, plan, images.load_takes(ep), images.cast_of(show), episode.languages(plan)[0], review=True)
    whole = {"file": assemble.faults(file, cut, like)}
    contacts = {"contact": beats.silent(plan)}
    return {"jump": found["jump"], **contacts, **whole} if stage == "sound" else {**found, **contacts, **whole}


def check(show, ep, stage, file=None):
    """Run a stage's checks and log what failed. Returns the lines."""
    import fingerprints
    found = fingerprints.logged(ep, stage, checks(show, ep, stage, file), file)
    return [line for lines in found.values() for line in lines]


def begin(show, ep):
    if where(show, ep):
        raise Refused(f"{name_of(show, ep)} already has its stages")
    write(show, ep, {"at": STAGES[0], "approved": {}})


def approve(show, ep, stage, said, file=None, today=None):
    """Record the person's approval of the stage the episode is at, and move on to the next."""
    entry = where(show, ep)
    if entry is None:
        raise Refused("this episode has no stages yet: begin with stage.py start")
    if stage != entry["at"]:
        raise Refused(f"it is at '{entry['at']}', so '{stage}' can't be approved now")
    if not said.strip():
        raise Refused("an approval needs the person's own words")
    found = check(show, ep, stage, file)
    if found:
        raise Refused("the automatic checks come first: " + "; ".join(found))
    moved = changed(show, ep, entry)
    if moved:
        raise Refused(f"the {moved[0]} changed after it was approved: undo the change, or take it back first")
    entry["approved"][stage] = {"on": today or datetime.date.today().isoformat(), "said": said.strip(), "seal": seal(show, ep, stage),
                                **({"file": Path(file).name, "sum": sum_of(file)} if stage in WATCHED else {})}
    entry["at"] = (*STAGES, "done")[STAGES.index(stage) + 1]
    write(show, ep, entry)


def back(show, ep, stage, why, today=None):
    """Take back the approval of a stage and of all that came after it."""
    entry = where(show, ep)
    if entry is None or stage not in entry["approved"]:
        raise Refused(f"'{stage}' isn't approved, so there is nothing to take back")
    if not why.strip():
        raise Refused("say why")
    entry["approved"] = {s: entry["approved"][s] for s in STAGES[:STAGES.index(stage)]}
    entry["at"] = stage
    entry.setdefault("taken_back", []).append({"on": today or datetime.date.today().isoformat(), "stage": stage, "why": why.strip()})
    write(show, ep, entry)


def told(show, ep):
    """Where an episode is, as lines to print."""
    entry = where(show, ep)
    if entry is None:
        return [f"{name_of(show, ep)}: made without stages"]
    moved, out = changed(show, ep, entry), [name_of(show, ep)]
    for s in STAGES:
        done = entry["approved"].get(s)
        out.append(f"  {s:10}" + (f"approved {done['on']}: \"{done['said']}\"" + (f" ({done['file']})" if "file" in done else "")
                                  + (", but it has changed since" if s in moved else "") if done
                                  else "<- here" if s == entry["at"] else ""))
    return [line.rstrip() for line in out]


def main(argv):
    what, args = (argv[1:2] or [""])[0], argv[2:]
    if len(args) not in {"show": (2,), "start": (2,), "check": (2, 3), "approve": (4, 5), "back": (4,)}.get(what, ()) or (
            what in ("approve", "back") and args[2] not in STAGES):
        print("usage: stage.py show|start SHOW_DIR EPISODE_DIR\n       stage.py check SHOW_DIR EPISODE_DIR [FILE]\n"
              '       stage.py approve SHOW_DIR EPISODE_DIR STAGE "Their words." [FILE]\n'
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
        {"show": lambda *a: None, "start": begin, "approve": approve, "back": back}[what](*args)
        print("\n".join(told(*args[:2])))
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
