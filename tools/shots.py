"""Make one video take of a shot by API, starting from its approved still.

    python3 tools/shots.py SHOW_DIR EPISODE_DIR SHOT_ID [--final] [--go]

Without --go it only prints the prompt, the still and the cost. With --go it makes one take, at the
"try" resolution in production.json, or at the "final" one with --final. The budget, the cost log
and the refusals are those of images.py, and one more: it refuses a shot whose still has not been
approved. An approved still is named in takes.json, under picks, stills:

    {"picks": {"stills": {"s01": "episodes/01-name/stills/s01_try1.jpg"}}, "calls": [...]}

Takes are saved as EPISODE_DIR/takes/s01_take1.mp4 and recorded with their resolution and length.
"""

import base64
import json
import math
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import budget  # noqa: E402
import episode  # noqa: E402
import images  # noqa: E402
from images import Refused  # noqa: E402

HOST = "generativelanguage.googleapis.com"


def headers():
    key = os.environ.get("GEMINI_API_KEY")
    return {"Content-Type": "application/json", **({"x-goog-api-key": key} if key else {})}


def send(body):
    req = urllib.request.Request(f"https://{HOST}/v1beta/interactions", json.dumps(body).encode(), headers())
    with urllib.request.urlopen(req, timeout=560) as r:
        return json.load(r)


def fetch(uri):
    if urllib.parse.urlsplit(uri)[:2] != ("https", HOST):
        raise Refused(f"the video is at an unexpected address: {uri}")
    with urllib.request.urlopen(urllib.request.Request(uri, headers=headers()), timeout=300) as r:
        return r.read()


def video_in(reply):
    """(mime type, bytes) of the last video in the reply, or Refused with what it said instead."""
    said = []
    for step in reversed(reply.get("steps") or []):
        if step.get("type") != "model_output":
            continue
        for part in reversed(step.get("content") or []):
            if part.get("type") == "video":
                data = base64.b64decode(part["data"]) if part.get("data") else fetch(part.get("uri", ""))
                return part.get("mime_type", "video/mp4"), data
            said.append(part.get("text", ""))
    why = " ".join(filter(None, said)) or json.dumps(reply.get("error") or reply.get("status") or "no reason")
    raise Refused(f"the model sent no video ({why[:400]})")


def request_body(model, prompt, still, seconds, resolution, aspect):
    return {"model": model,
            "input": [{"type": "image", "mime_type": images.MIME[still.suffix.lower()],
                       "data": base64.b64encode(still.read_bytes()).decode()},
                      {"type": "text", "text": prompt}],
            "generation_config": {"video_config": {"task": "image_to_video"}},
            "response_format": {"type": "video", "duration": f"{seconds}s", "resolution": resolution,
                                "aspect_ratio": aspect}}


def make(show, ep, sid, final=False, go=False, prices=None, transport=send):
    show, ep = Path(show), Path(ep)
    prices = prices or images.read(budget.PRICES)
    prod = images.read(show / "production.json")
    plan = episode.load(ep / "episode.json")
    found = budget.problems(prod, prices) + episode.problems(plan)
    if found:
        raise Refused("; ".join(found))
    if prod["routes"]["shots"] != "api":
        raise Refused(f"the route for 'shots' is '{prod['routes']['shots']}', not 'api'")
    shot = next((s for s in plan["shots"] if s["id"] == sid), None)
    if not shot or shot.get("made_in", "video") != "video":
        raise Refused(f"'{sid}' is not a shot made by the video model")
    takes = images.load_takes(ep)
    pick = takes.get("picks", {}).get("stills", {}).get(sid)
    if not pick:
        raise Refused(f"{sid}: no approved still in takes.json (picks, stills)")
    still = show / pick
    if not still.is_file():
        raise Refused(f"{sid}: the approved still is missing: {still}")
    resolution = prod["resolution"]["final" if final else "try"]
    seconds = max(math.ceil(shot["seconds"]), prices["video"].get("min_seconds", 0))
    cost = round(seconds * prices["video"]["per_second"][resolution], 4)
    model, limit = prices["video"]["model"].split()[0], prod["budget_per_episode"]
    prompt = ("Use the attached picture as the exact first frame and animate it. Keep every face, costume, "
              f"colour and line as drawn. One continuous shot, no cuts. {shot['video_prompt'].strip()} "
              f"{plan['style'].strip()} Natural sound of the scene only: no speech, no singing, no music.")
    images.afford(takes, cost, limit)
    lines = [f"shots {sid}: {model}, {seconds} s at {resolution}, ${cost:.3f}; "
             f"${images.spent(takes):.2f} of ${limit:.2f} spent so far", f"still: {still}", f"prompt: {prompt}"]
    if not go:
        return lines + ["not made: add --go to make it"]
    body = request_body(model, prompt, still, seconds, resolution, plan.get("settings", {}).get("aspect", "16:9"))
    return lines + [images.paid_call(show, ep, "shots", sid, model, cost, limit, ep / "takes" / sid, "take",
                                     lambda: transport(body), video_in, resolution=resolution,
                                     seconds=seconds, still=pick)]


def main(argv):
    flags = {a for a in argv[1:] if a.startswith("--")}
    args = [a for a in argv[1:] if not a.startswith("--")]
    if len(args) != 3 or flags - {"--go", "--final"}:
        print("usage: shots.py SHOW_DIR EPISODE_DIR SHOT_ID [--final] [--go]")
        return 2
    try:
        print("\n".join(make(*args, final="--final" in flags, go="--go" in flags)))
    except (Refused, OSError, json.JSONDecodeError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
