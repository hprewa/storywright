"""Make the timed narration script and captions for each language of an episode.

    python3 tools/narration.py PATH/episode.json OUT_DIR

For every language in the plan it writes:
  narration_<lang>.txt  one block per spoken shot: its id, start and end time, how long the
                        line may run, and the line, plus the show's pronunciation notes; this is
                        what goes to the text-to-speech model, or what a narrator reads from.
  captions_<lang>.srt   the same lines as captions, timed to the shots.

Times come from the shots' lengths in order, so a caption or a line always sits on its shot.
The plan must pass `episode.py check` first.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import episode  # noqa: E402


def stamp(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def timeline(plan):
    """(shot, start, end) for every shot, in order."""
    t, out = 0.0, []
    for shot in plan["shots"]:
        out.append((shot, t, t + shot["seconds"]))
        t += shot["seconds"]
    return out


def script(plan, lang):
    primary = episode.languages(plan)[0]
    voice = plan.get("narrator", {}).get("voices", {}).get(lang) or plan.get("narrator", {}).get("voice", "")
    lines = [f"{plan['show']} episode {plan['episode']}: {plan['title']} ({lang})"]
    if voice:
        lines.append(f"Voice: {voice}")
    cast = {c["id"]: c for c in plan["cast"]}
    for who in dict.fromkeys(s.get("speaker", "narrator") for s in plan["shots"]):
        if who != "narrator" and cast[who].get("voice"):
            lines.append(f"Voice of {who}: {cast[who]['voice']}")
    said = " ".join(episode.narration(s, lang, primary) for s in plan["shots"])
    notes = {k: v for k, v in plan.get("pronounce", {}).items() if k in said}  # only the names in this language
    if notes:
        lines.append("Say these names as: " + "; ".join(f"{k} = {v}" for k, v in notes.items()))
    lines.append("")
    for shot, start, end in timeline(plan):
        line = episode.narration(shot, lang, primary).strip()
        if line:
            who = shot.get("speaker", "narrator")
            tag = "" if who == "narrator" else f", spoken by {who}, off screen"
            lines += [f"[{shot['id']}] {start:.1f}-{end:.1f} s (at most {end - start:.1f} s){tag}", line, ""]
    return "\n".join(lines)


def captions(plan, lang, times=None):
    """The lines as captions, each shown for its whole shot, or for the (start, end) that `times` gives its shot."""
    primary = episode.languages(plan)[0]
    out, n = [], 0
    for shot, start, end in timeline(plan):
        line = episode.narration(shot, lang, primary).strip()
        if line:
            n += 1
            start, end = (times or {}).get(shot["id"], (start, end))
            out += [str(n), f"{stamp(start)} --> {stamp(end)}", line, ""]
    return "\n".join(out)


def main(argv):
    if len(argv) != 3:
        print("usage: narration.py PATH/episode.json OUT_DIR")
        return 2
    plan = episode.load(argv[1])
    found = episode.problems(plan)
    if found:
        print("the plan does not pass the check yet:")
        for line in found:
            print("  " + line)
        return 1
    out = Path(argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for lang in episode.languages(plan):
        (out / f"narration_{lang}.txt").write_text(script(plan, lang) + "\n", encoding="utf-8")
        (out / f"captions_{lang}.srt").write_text(captions(plan, lang), encoding="utf-8")
        print(f"wrote narration_{lang}.txt and captions_{lang}.srt")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
