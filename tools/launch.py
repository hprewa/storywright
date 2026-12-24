"""Check a show's phased launch plan (launch.json), and whether an episode is ready for it.

    python3 tools/launch.py check PATH/launch.json [PATH/episode.json]   # exit 0 if ready
    python3 tools/launch.py uploads PATH/launch.json PATH/episode.json   # what goes where

A show launches in phases: each phase adds languages, and sometimes a platform (SPEC.md,
Part 5b). Every phase up to the active one is live, so an episode must carry all their
languages: narration (checked by episode.py) and a title and description in each.

Platforms differ in how they take languages:
  "tracks"        one video, with an audio track, captions and title per language (YouTube);
  "per_language"  one upload per language, each with its own mix (Bilibili).
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import episode  # noqa: E402

LANG = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$")
AUDIO = {"tracks", "per_language"}
MAX_TITLE = 100  # YouTube's limit; keep titles far shorter (the publish skill says under 60)


def problems(launch, plan=None):
    """Every reason the launch plan, or `plan` (an episode) under it, is not ready."""
    out = []
    for key in ("show", "primary", "active_phase", "platforms", "phases"):
        if key not in launch:
            out.append(f"launch: missing '{key}'")
    if out:
        return out
    platforms, phases = launch["platforms"], launch["phases"]
    for name, p in platforms.items():
        if p.get("audio") not in AUDIO:
            out.append(f"platform {name}: audio must be one of {sorted(AUDIO)}")
    seen = {}
    for i, phase in enumerate(phases, 1):
        tag = f"phase {phase.get('id', i)}"
        if phase.get("id") != i:
            out.append(f"{tag}: phases must be numbered 1, 2, 3... in order")
        if not phase.get("languages"):
            out.append(f"{tag}: needs at least one language")
        for lang in phase.get("languages", []):
            if not LANG.match(lang):
                out.append(f"{tag}: '{lang}' is not a language code like en, hi or zh-Hans")
            if lang in seen:
                out.append(f"{tag}: '{lang}' is already in phase {seen[lang]}")
            seen.setdefault(lang, i)
        if not phase.get("platforms"):
            out.append(f"{tag}: needs at least one platform")
        for name in phase.get("platforms", []):
            if name not in platforms:
                out.append(f"{tag}: platform '{name}' is not described under 'platforms'")
    if phases and launch["primary"] not in phases[0].get("languages", []):
        out.append(f"the primary language '{launch['primary']}' must be in phase 1")
    active = launch["active_phase"]
    if not isinstance(active, int) or not 1 <= active <= len(phases):
        out.append(f"active_phase must be between 1 and {len(phases)}")
        return out
    if plan is None or out:
        return out

    langs = episode.languages(plan)
    if langs[0] != launch["primary"]:
        out.append(f"episode: its first language is '{langs[0]}'; the show's primary is '{launch['primary']}'")
    publish = plan.get("publish", {})
    for phase in phases[:active]:
        for lang in phase["languages"]:
            if lang not in langs:
                out.append(f"episode: no '{lang}', which phase {phase['id']} ({phase['name']}) is live in")
                continue
            meta = publish.get(lang, {})
            title = (meta.get("title") or "").strip()
            if not title:
                out.append(f"episode: no title in '{lang}'")
            elif len(title) > MAX_TITLE:
                out.append(f"episode: the '{lang}' title is {len(title)} characters; at most {MAX_TITLE}")
            if not (meta.get("description") or "").strip():
                out.append(f"episode: no description in '{lang}'")
    out += [f"episode: {line}" for line in episode.problems(plan)]
    return out


def uploads(launch, plan):
    """What to upload where for this episode, as lines of text."""
    live = launch["phases"][:launch["active_phase"]]
    by_platform = {}
    for phase in live:
        for name in phase["platforms"]:
            by_platform.setdefault(name, []).extend(phase["languages"])
    lines = [f"{plan['show']} episode {plan['episode']}: {plan['title']}, "
             f"phases 1-{launch['active_phase']} live"]
    for name, langs in by_platform.items():
        langs = list(dict.fromkeys(langs))
        if launch["platforms"][name]["audio"] == "tracks":
            lines.append(f"  {name}: one video, audio tracks and captions in {', '.join(langs)}")
        else:
            lines.append(f"  {name}: {len(langs)} upload(s), one per language: {', '.join(langs)}")
        if launch["platforms"][name].get("ai_label"):
            lines.append(f"    {name} needs the AI-generated content label on every upload")
    return lines


def main(argv):
    if len(argv) < 3 or argv[1] not in ("check", "uploads") or (argv[1] == "uploads" and len(argv) != 4):
        print("usage: launch.py check launch.json [episode.json] | uploads launch.json episode.json")
        return 2
    try:
        launch = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
        plan = episode.load(argv[3]) if len(argv) == 4 else None
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read: {e}")
        return 1
    found = problems(launch, plan)
    if argv[1] == "uploads" and not found:
        print("\n".join(uploads(launch, plan)))
        return 0
    for line in found:
        print(line)
    if not found:
        print(f"ok: phase {launch['active_phase']} of {len(launch['phases'])}"
              + (", the episode is ready for it" if plan else ""))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
