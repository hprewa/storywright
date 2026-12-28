"""Make an episode's music track by API: one instrumental, shared by every language.

    python3 tools/music.py SHOW_DIR EPISODE_DIR [--go]

The description is "music" in episode.json: the instruments, the mood, the pace. Each part of it may name shots, as in {s03},
which becomes that shot's start time, so the music follows the plan even when lengths change. In an episode made in stages
the turns of the music come from its beats (tools/hear.py), each with its time. The length of the episode and "instrumental
only" are always added. Without --go it only prints the request and
the cost. Tracks are EPISODE_DIR/audio/music_take1.mp3; the budget, cost log and refusals are those
of images.py.
"""

import base64
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import budget  # noqa: E402
import episode  # noqa: E402
import hear  # noqa: E402
import images  # noqa: E402
import shots  # noqa: E402
from images import Refused  # noqa: E402


def clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def description(plan):
    words = plan.get("music", "").strip()
    if not words:
        raise Refused("the plan has no music description (episode.json, music)")
    starts, t = {}, 0
    for s in plan["shots"]:
        starts[s["id"]] = clock(t)
        t += s["seconds"]
    unknown = [n for n in re.findall(r"\{(\w+)\}", words) if n not in starts]
    if unknown:
        raise Refused(f"the music names shots that are not in the plan: {', '.join(unknown)}")
    words = re.sub(r"\{(\w+)\}", lambda m: starts[m[1]], words)
    turns = hear.turns(plan)
    turns = [f"{clock(at)} {turns[beat['id']]}" for at, _, beat in hear.heard(plan) if turns[beat["id"]]]
    words += f" Moment by moment: {'; '.join(turns)}." if turns else ""
    return (f"{words} The track is {t:g} seconds long and ends at {clock(t)}. "
            "Instrumental only: no singing, no humming, no voices.")


def audio_in(reply):
    for step in reversed(reply.get("steps") or []):
        for part in reversed(step.get("content") or []) if step.get("type") == "model_output" else []:
            if part.get("type") == "audio" and part.get("data"):
                return part.get("mime_type") or "audio/mpeg", base64.b64decode(part["data"])
    raise Refused(f"the model sent no music ({json.dumps(reply.get('error') or reply.get('status'))[:400]})")


def make(show, ep, go=False, prices=None, transport=shots.send):
    show, ep = Path(show), Path(ep)
    prices = prices or images.read(budget.PRICES)
    prod = images.read(show / "production.json")
    plan = episode.load(ep / "episode.json")
    found = budget.problems(prod, prices, show) + episode.problems(plan)
    if found:
        raise Refused("; ".join(found))
    if prod["routes"]["music"] != "api":
        raise Refused(f"the route for 'music' is '{prod['routes']['music']}', not 'api'")
    words = description(plan)
    model, cost, limit = prices["music"]["model"], prices["music"]["per_request"], budget.limit(prod, show, ep)
    takes = images.load_takes(ep)
    images.afford(takes, cost, limit)
    out = [f"music: {model}, ${cost:.2f}; ${images.spent(takes):.2f} of ${limit:.2f} spent so far", words]
    if not go:
        return out + ["not made: add --go to make it"]
    body = {"model": model, "input": words, "response_modalities": ["audio", "text"]}
    return out + [images.paid_call(show, ep, "music", "music", model, cost, limit, ep / "audio" / "music",
                                   "take", lambda: transport(body), audio_in)]


def main(argv):
    args = [a for a in argv[1:] if a != "--go"]
    if len(args) != 2 or any(a.startswith("--") for a in args):
        print("usage: music.py SHOW_DIR EPISODE_DIR [--go]")
        return 2
    try:
        print("\n".join(make(*args, go="--go" in argv)))
    except (Refused, OSError, json.JSONDecodeError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
