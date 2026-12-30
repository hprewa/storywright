"""Turn an episode plan into prompt cards for making its sheets and shots in Google Flow by hand.

    python3 tools/cards.py PATH/episode.json [OUT.md] [--only SHOT_ID]
    python3 tools/cards.py --sheets SHOW_DIR EPISODE_DIR [OUT.md]
    python3 tools/cards.py --moves PATH/episode.json [OUT.md]
    python3 tools/cards.py --keyframes|--motion SHOW_DIR EPISODE_DIR [OUT.md]

One card per shot made by a video model: what to attach, the still prompt and the video prompt
(each with the style line added), the settings, and the name to save the download as, so intake
can match takes to shots. Cards are Markdown, short enough to read on a phone beside Flow.
With --sheets, one card per sheet the episode's cast needs that isn't in the show yet, in the
plan's order: what to attach and the prompt, the same ones images.py sends. A card may attach the
picture an earlier card makes. With --moves, one card per shot whose action a person films on a phone
for the video model to copy (the shot's "move"). The plan must pass `episode.py check` first.

An episode made in stages has its cards made stage by stage, each set only once the stage before is approved
(tools/stage.py): --sheets once the rough cut is; --keyframes prints a card for every start and end still that isn't
picked yet, --motion one for every shot's clip, between its two approved stills. They are the requests the API route
would send.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
import budget  # noqa: E402
import episode  # noqa: E402
import images  # noqa: E402
import keyframes  # noqa: E402
import shots  # noqa: E402
import stage  # noqa: E402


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


def sheet_cards(show, ep, plan):
    """One card per sheet in the plan's cast that isn't in the show yet, in the plan's order."""
    show, cards_by_file, body = Path(show), {}, []
    cast = images.cast_of(show, ep)
    aspect = plan.get("settings", {}).get("aspect", "16:9")
    for c in plan["cast"]:
        if c["sheet"].startswith("none") or (show / c["sheet"]).is_file():
            continue
        prompt, refs = images.sheet(show, c["id"], ep)
        attach = []
        for ref in refs:
            name = ref.relative_to(show).as_posix()
            if name not in cards_by_file and not ref.is_file():
                raise images.Refused(f"{c['id']} attaches {name}, which isn't in the show and no earlier card makes")
            attach.append(f"{name} (the picture from card {cards_by_file[name]})" if name in cards_by_file else name)
        cards_by_file[c["sheet"]] = len(body) + 1
        body.append("\n".join([f"## {len(body) + 1}. {cast[c['id']]['name']}", "",
                               f"**Attach:** {', '.join(attach) or '(none)'}", "", f"> {prompt.strip()}", "",
                               f"Settings: image, {aspect}. Save as `{Path(c['sheet']).name}`."]))
    head = [f"# Sheet cards: {plan['show']} episode {plan['episode']}, {plan['title']}", "",
            "Hand route: make each picture with the image model on your own subscription, and send the best one",
            "back in chat with its card's number. Take the cards in order: a later one may attach the picture an",
            "earlier one made. No shot uses a sheet before it is approved.", ""]
    return "\n".join(head) + "\n" + ("\n\n".join(body) or "Every sheet this episode needs is in the show.") + "\n"


def saved(show, paths):
    return ", ".join(p.relative_to(show).as_posix() if p.is_relative_to(show) else str(p) for p in paths) or "(none)"


def keyframe_cards(show, ep, plan):
    """One card per start or end still that isn't picked yet. A card that needs a still from another waits for it, and so does a
    picture that was left open when the rest was approved."""
    show, takes = Path(show), images.load_takes(ep)
    stage.need(show, ep, "keyframes")
    body, later, still_open = [], [], stage.still_open(show, ep)
    for frame in beats.stills(plan):
        name = keyframes.name_of(frame)
        if frame["same"] or images.keyframe(takes, frame):
            continue
        if name in still_open:
            later.append(still_open[name])
            continue
        try:
            prompt, pictures = keyframes.request(show, ep, name)
        except images.Refused as e:
            later.append(str(e))
            continue
        body.append("\n".join([f"## {len(body) + 1}. {name}", "", f"**Attach, in this order:** {saved(show, pictures)}", "",
                               f"> {prompt}", "", f"Settings: image, {plan.get('settings', {}).get('aspect', '16:9')}. "
                               f"Save as `{name}_try1.png`."]))
    head = [f"# Keyframe cards: {plan['show']} episode {plan['episode']}, {plan['title']}", "",
            "Hand route: make each picture with the image model on your own subscription. The order of the attached pictures",
            "matters: the first one is the rough layout that the picture must keep to. Send them back with these names.", ""]
    tail = ["", "", "Not yet:", ""] + [f"- {line}" for line in later] if later else []
    return "\n".join(head) + "\n" + ("\n\n".join(body) or "Every keyframe is picked.") + "\n".join(tail) + "\n"


def motion_cards(show, ep, plan):
    """One card per clip of a staged episode, between its approved stills."""
    show, takes, body = Path(show), images.load_takes(ep), []
    stage.need(show, ep, "motion")
    prices, settings = images.read(budget.PRICES), plan.get("settings", {})
    for shot in plan["shots"]:
        if not shot.get("beats") or takes.get("picks", {}).get("shots", {}).get(shot["id"]):
            continue
        start, end, words = shots.between(show, ep, plan, shot, takes)
        body.append("\n".join([f"## {shot['id']} · {shot['picture']}", "", f"**First frame:** {start}", "",
                               *([f"**Last frame:** {end}", ""] if end else []),
                               f"> One continuous shot, no cuts. {words} {plan['style'].strip()}", "",
                               f"Settings: {settings.get('aspect', '16:9')}, {budget.filmed(shot, prices, beats.spare(plan, shot["id"]))} s. Two to four takes. Save them as "
                               f"`{shot['id']}_take1.mp4`, `{shot['id']}_take2.mp4`."]))
    head = [f"# Motion cards: {plan['show']} episode {plan['episode']}, {plan['title']}", "",
            "Hand route: Frames to Video, with the approved stills as the first and the last frame. Never from words alone.", ""]
    return "\n".join(head) + "\n" + ("\n\n".join(body) or "Every shot has its take.") + "\n"


def move_cards(plan):
    """One card per shot whose action a person films, with how to film it at the top."""
    body = [f"## {s['id']} · {s['picture']}\n\n{s['move']['do'].strip()}\n\nSave as `{s['id']}_move.mp4`."
            for s in plan["shots"] if "move" in s]
    head = [f"# Moves to film: {plan['show']} episode {plan['episode']}, {plan['title']}", "",
            "You act each move on a phone, and the character copies it. Only the movement is used: not you, your",
            "clothes or the room.", "",
            "- Phone sideways, held still (on a shelf, say), about as high as your waist.",
            "- Your whole body in the picture, with room to move, in front of a plain wall.",
            "- Light on your front, not behind you. Clothes that stand out from the wall. Nobody else in the picture.",
            "- 3 to 5 seconds for each move, two or three tries. Big, clear movements work best.",
            "- An adult has to do it: videos of children are refused.", ""]
    return "\n".join(head) + "\n" + ("\n\n".join(body) or "No shot in this plan has a move to film.") + "\n"


def main(argv):
    args, only = argv[1:], None
    kind = args[0] if args[:1] and args[0] in ("--sheets", "--moves", "--keyframes", "--motion") else None
    if kind:
        args = args[1:]
    elif "--only" in args[:-1]:
        i = args.index("--only")
        only, args = args[i + 1], args[:i] + args[i + 2:]
    folders = kind in ("--sheets", "--keyframes", "--motion")
    needs = 2 if folders else 1
    if len(args) not in (needs, needs + 1) or any(a.startswith("--") for a in args):
        print("usage: cards.py PATH/episode.json [OUT.md] [--only SHOT_ID]\n"
              "       cards.py --sheets SHOW_DIR EPISODE_DIR [OUT.md]\n"
              "       cards.py --moves PATH/episode.json [OUT.md]\n"
              "       cards.py --keyframes|--motion SHOW_DIR EPISODE_DIR [OUT.md]")
        return 2
    plan = episode.load(Path(args[1]) / "episode.json" if folders else args[0])
    found = episode.problems(plan)
    if found:
        print("the plan does not pass the check yet:")
        for line in found:
            print("  " + line)
        return 1
    if only and only not in [s["id"] for s in plan["shots"] if s.get("made_in", "video") == "video"]:
        print(f"'{only}' is not a shot that needs a card")
        return 1
    if "beats" in plan and not kind:
        print("this plan is made in stages: ask for --keyframes first, and for --motion once the animatic is approved")
        return 1
    try:
        if kind == "--sheets":
            stage.paid(*args[:2])
        text = {"--sheets": lambda: sheet_cards(*args[:2], plan), "--moves": lambda: move_cards(plan),
                "--keyframes": lambda: keyframe_cards(*args[:2], plan), "--motion": lambda: motion_cards(*args[:2], plan),
                None: lambda: cards(plan, only)}[kind]()
    except images.Refused as e:
        print(f"refused: {e}")
        return 1
    if len(args) > needs:
        Path(args[needs]).write_text(text, encoding="utf-8")
        print(f"wrote {args[needs]}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
