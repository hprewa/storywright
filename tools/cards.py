"""Turn an episode plan into prompt cards for making the shots in Google Flow by hand.

    python3 tools/cards.py PATH/episode.json [OUT.md] [--only SHOT_ID]

One card per shot made by a video model: what to attach, the still prompt and the video prompt
(each with the style line added), the settings, and the name to save the download as, so intake
can match takes to shots. Cards are Markdown, short enough to read on a phone beside Flow.
The plan must pass `episode.py check` first.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import episode  # noqa: E402


def card(plan, shot):
    sheets = {c["id"]: c["sheet"] for c in plan["cast"]}
    attach = shot.get("attach_only") or ([sheets[w] for w in shot.get("cast", [])] +
                                         shot.get("still_refs", []) + plan.get("style_refs", []))
    attach = list(dict.fromkeys(attach)) or ["(none)"]
    style = plan["style"].strip()
    settings = plan.get("settings", {})
    aspect = settings.get("aspect", "16:9")
    res = settings.get("resolution", "720p while trying, 1080p for the final")
    primary = episode.languages(plan)[0]
    narration = episode.narration(shot, primary, primary) or "none"
    return "\n".join([
        f"## {shot['id']} · {shot['seconds']:g} s · {shot['picture']}",
        "",
        f"**Attach:** {', '.join(attach)}",
        "",
        "**1. Still (image model):**",
        "",
        f"> {shot['still_prompt'].strip()} {style}",
        "",
        f"Save as `{shot['id']}_still.png`.",
        "",
        "**2. Video (Frames to Video, the still as the start frame):**",
        "",
        f"> {shot['video_prompt'].strip()} {style}",
        "",
        f"Settings: {aspect}, {res}, {shot['seconds']:g} s or the shortest above it.",
        f"Save each take as `{shot['id']}_take1.mp4`, `{shot['id']}_take2.mp4`.",
        "",
        f"Narration over this shot (recorded separately): {narration}",
    ])


def cards(plan, only=None):
    head = [f"# Prompt cards: {plan['show']} episode {plan['episode']}, {plan['title']}", "",
            "Hand route: run these on your own subscription, save each file with the name its card",
            "gives, and send the files back in chat (or put them in the show's Drive folder).", "",
            "Make the still first and check the faces against the sheets; only then make the video.",
            "Two or three takes at most; if a shot fails twice, rewrite the shot.", ""]
    body = [card(plan, s) for s in plan["shots"]
            if s.get("made_in", "video") == "video" and only in (None, s["id"])]
    edit = [s["id"] for s in plan["shots"] if s.get("made_in") == "edit" and not only]
    tail = ["", f"Made in the edit, no cards: {', '.join(edit)}"] if edit else []
    return "\n".join(head) + "\n" + "\n\n".join(body) + "\n".join(tail) + "\n"


def main(argv):
    argv, only = list(argv), None
    if "--only" in argv[:-1]:
        i = argv.index("--only")
        only = argv[i + 1]
        del argv[i:i + 2]
    if len(argv) not in (2, 3) or any(a.startswith("--") for a in argv):
        print("usage: cards.py PATH/episode.json [OUT.md] [--only SHOT_ID]")
        return 2
    plan = episode.load(argv[1])
    found = episode.problems(plan)
    if found:
        print("the plan does not pass the check yet:")
        for line in found:
            print("  " + line)
        return 1
    if only and only not in [s["id"] for s in plan["shots"] if s.get("made_in", "video") == "video"]:
        print(f"'{only}' is not a shot that needs a card")
        return 1
    text = cards(plan, only)
    if len(argv) == 3:
        Path(argv[2]).write_text(text, encoding="utf-8")
        print(f"wrote {argv[2]}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
