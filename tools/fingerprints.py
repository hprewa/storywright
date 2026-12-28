"""Log every check that failed, so that what keeps going wrong becomes a lesson, and then a check that catches it sooner.

    python3 tools/fingerprints.py SHOW_DIR     # what keeps coming back, over all of the show's episodes

EPISODE_DIR/fingerprints.jsonl has one line per failure: the day, the stage, the check, the shot and what failed.

    {"on": "2026-01-05", "stage": "motion", "check": "settle", "shot": "s09", "what": "s09_take1.mp4: it slows down ..."}

Nobody has to remember to write it: every gate does (tools/stage.py), and so does each check of the keyframes, the takes
and the film when it is run on its own (tools/scale.py stills, tools/takes.py, tools/cuts.py). A take that failed and was
thrown away counts too. The same failure found again is not a new one, so a check can be run as often as you like; in the
next version of a film, its name in "file", it is. A line that says something isn't there yet is work still to do, not a
failure, and isn't logged. The log stays in the show's own repo and is sent nowhere.

A failure seen three times is one that keeps coming back: write what to do about it into LESSONS.md, change the prompt
or the skill that lets it through, and, if a script could see it a stage earlier, give it a check there, shown failing
first on the case that was logged.
"""

import collections
import datetime
import json
import re
import sys
from pathlib import Path

OFTEN = 3
SHOT = re.compile(r"\b(s\d{2,3}[a-z]?|b\d+)(?=[\s:_])")
TO_DO = re.compile(r"\byet\b")


def read(ep):
    path = Path(ep) / "fingerprints.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.is_file() else []


def log(ep, stage, check, lines, file=None, today=None):
    """Write the failures of one check that aren't in the log yet. Returns how many were new."""
    named = {"file": Path(file).name} if file else {}
    known = {(f["stage"], f["check"], f["what"], f.get("file")) for f in read(ep)}
    new = [line for line in dict.fromkeys(lines) if (stage, check, line, named.get("file")) not in known and not TO_DO.search(line)]
    if new:
        with open(Path(ep) / "fingerprints.jsonl", "a", encoding="utf-8") as out:
            for line in new:
                shot = SHOT.search(line)
                out.write(json.dumps({"on": today or datetime.date.today().isoformat(), "stage": stage, "check": check,
                                      "shot": shot.group(1) if shot else None, "what": line, **named}, ensure_ascii=False) + "\n")
    return len(new)


def logged(ep, stage, found, file=None):
    """What the checks found, {check: [what is wrong, as lines of text]}, once it is in the log."""
    for check, lines in found.items():
        log(ep, stage, check, lines, file)
    return found


def report(show):
    """What failed over all the episodes, the most frequent first, as lines to print."""
    found = collections.defaultdict(list)
    for path in sorted(Path(show).glob("episodes/*/fingerprints.jsonl")):
        for f in read(path.parent):
            found[f["stage"], f["check"]].append({**f, "episode": path.parent.name})
    out = []
    for (stage, check), all_of in sorted(found.items(), key=lambda kv: -len(kv[1])):
        shots = len({(f["episode"], f["shot"]) for f in all_of})
        out.append(f"{len(all_of):3} x {stage}, {check}: in {shots} place{'s' if shots > 1 else ''}, last on {max(f['on'] for f in all_of)}"
                   + ("  <- keeps coming back: make it a lesson, and a check a stage earlier" if len(all_of) >= OFTEN else ""))
        out.append(f"      such as {all_of[-1]['what']}")
    return out or ["no failed checks logged"]


def main(argv):
    if len(argv) != 2:
        print("usage: fingerprints.py SHOW_DIR")
        return 2
    print("\n".join(report(argv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
