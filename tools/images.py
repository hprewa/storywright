"""Make a character sheet or a start still by API, within the episode's budget.

    python3 tools/images.py sheet SHOW_DIR EPISODE_DIR CAST_ID [--go]
    python3 tools/images.py still SHOW_DIR EPISODE_DIR SHOT_ID [--go]

Without --go it only prints the prompt, the attachments and the cost. With --go it makes one
image, and never retries by itself. It refuses to start when:
- the step's route in production.json is not "api";
- this call would take the episode's recorded spend over budget_per_episode;
- an attachment is missing.

Every call is written to EPISODE_DIR/takes.json: step, id, file, model, version, cost. The file
is named by try (cast/dadi_try1.png, EPISODE_DIR/stills/s01_try1.png), so nothing is overwritten.
A call that breaks off after it was sent is recorded at full price, since it may have been billed.

The key: a session whose network adds it to requests needs nothing; otherwise set GEMINI_API_KEY.
"""

import base64
import datetime
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import budget  # noqa: E402
import episode  # noqa: E402

URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}


class Refused(Exception):
    """The call was not made, or gave no image; the message says why."""


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_takes(ep):
    path = Path(ep) / "takes.json"
    return read(path) if path.exists() else {"calls": []}


def spent(takes):
    return sum(c["cost"] for c in takes["calls"])


def job(kind, show, ep, who):
    """(step, prompt, attachments, file stem) for one image."""
    show, ep = Path(show), Path(ep)
    plan = episode.load(ep / "episode.json")
    found = episode.problems(plan)
    if found:
        raise Refused("the plan does not pass the check yet: " + "; ".join(found))
    cast = {c["id"]: c for c in read(show / "cast.json")["cast"]}
    if kind == "sheet":
        if who not in cast:
            raise Refused(f"'{who}' is not in cast.json")
        c = cast[who]
        refs = read(show / "production.json").get("sheet_refs", [])
        prompt = (f"Character reference sheet for {c['name']}: {c['look']}. Draw this new character in "
                  "exactly the same art style as the attached sheet; do not draw the attached character. "
                  "Exactly four full-body views in a row: front, three-quarter, side and back, the same "
                  "character, clothes and size in each, standing, on a plain light grey background. "
                  "Flat cel-shaded cartoon, clean dark outline, one darker shade per colour, not a photo, "
                  "not realistic, no text, no labels.")
        return "cast", prompt, [show / r for r in refs], show / "cast" / who
    shot = next((s for s in plan["shots"] if s["id"] == who), None)
    if not shot or shot.get("made_in", "video") != "video":
        raise Refused(f"'{who}' is not a shot that needs a still")
    refs = [cast[w]["sheet"] for w in shot.get("cast", [])] + plan.get("style_refs", [])
    prompt = f"{shot['still_prompt'].strip()} {plan['style'].strip()}"
    return "stills", prompt, [show / r for r in dict.fromkeys(refs)], ep / "stills" / who


def request_body(prompt, attachments, aspect, size):
    parts = [{"inlineData": {"mimeType": MIME[p.suffix.lower()],
                             "data": base64.b64encode(p.read_bytes()).decode()}} for p in attachments]
    return {"contents": [{"role": "user", "parts": parts + [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"],
                                 "imageConfig": {"aspectRatio": aspect, "imageSize": size.upper()}}}


def send(model, body):
    headers = {"Content-Type": "application/json"}
    if os.environ.get("GEMINI_API_KEY"):
        headers["x-goog-api-key"] = os.environ["GEMINI_API_KEY"]
    req = urllib.request.Request(URL.format(model), json.dumps(body).encode(), headers)
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def image_in(reply):
    """(mime type, bytes) of the finished image, or Refused with the model's reason."""
    why = reply.get("promptFeedback", {}).get("blockReason", "")
    for cand in reply.get("candidates", []):
        why = cand.get("finishMessage") or cand.get("finishReason") or why
        for part in cand.get("content", {}).get("parts", []):
            data = part.get("inlineData")
            if data and not part.get("thought"):
                return data["mimeType"], base64.b64decode(data["data"])
    raise Refused(f"the model sent no image ({why or 'no reason given'})")


def make(kind, show, ep, who, go=False, prices=None, transport=send):
    """Make one image. Returns the lines to print."""
    show, ep = Path(show), Path(ep)
    prices = prices or read(budget.PRICES)
    prod = read(show / "production.json")
    found = budget.problems(prod, prices)
    if found:
        raise Refused("; ".join(found))
    step, prompt, attachments, stem = job(kind, show, ep, who)
    if prod["routes"][step] != "api":
        raise Refused(f"the route for '{step}' is '{prod['routes'][step]}', not 'api'")
    missing = [str(p) for p in attachments if not p.is_file()]
    if missing:
        raise Refused("missing attachment: " + ", ".join(missing))
    size = prod.get("image_size", "2k")
    cost = prices["image"]["per_image"][size]
    model = prices["image"]["model"].split()[0]
    takes, limit = load_takes(ep), prod["budget_per_episode"]
    if spent(takes) + cost > limit + 1e-9:
        raise Refused(f"over budget: ${spent(takes):.2f} spent, this costs ${cost:.2f}, the budget is ${limit:.2f}")
    lines = [f"{step} {who}: {model}, {size}, ${cost:.3f}; ${spent(takes):.2f} of ${limit:.2f} spent so far",
             "attach: " + (", ".join(str(p) for p in attachments) or "(none)"), "prompt: " + prompt]
    if not go:
        return lines + ["not made: add --go to make it"]

    n = 1 + sum(1 for c in takes["calls"] if c["step"] == step and c["id"] == who)
    call = {"at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "step": step, "id": who, "try": n, "file": None, "model": model, "version": None,
            "cost": cost, "status": "sent"}

    def record():
        ep.joinpath("takes.json").write_text(json.dumps(takes, indent=2, ensure_ascii=False) + "\n",
                                             encoding="utf-8")

    body = request_body(prompt, attachments, plan_aspect(ep), size)
    takes["calls"].append(call)
    record()  # before sending, so a crash can't hide a paid call
    try:
        reply = transport(model, body)
    except urllib.error.HTTPError as e:
        call.update(status=f"refused by the API: HTTP {e.code}", cost=0)
        record()
        raise Refused(f"HTTP {e.code}: {e.read().decode(errors='replace')[:600]}") from None
    except (OSError, ValueError) as e:
        call["status"] = f"broke off, counted at full price: {e}"
        record()
        raise Refused(call["status"]) from None
    call.update(version=reply.get("modelVersion"), usage=reply.get("usageMetadata"))
    try:
        mime, data = image_in(reply)
    except Refused as e:
        call["status"] = str(e)
        record()
        raise
    out = stem.with_name(f"{stem.name}_try{n}{EXT.get(mime, '.png')}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    call.update(status="ok", file=str(out.relative_to(show)) if out.is_relative_to(show) else str(out))
    record()
    return lines + [f"wrote {out} ({len(data) // 1024} KB); ${spent(takes):.2f} of ${limit:.2f} spent"]


def plan_aspect(ep):
    return episode.load(Path(ep) / "episode.json").get("settings", {}).get("aspect", "16:9")


def main(argv):
    go = "--go" in argv
    args = [a for a in argv[1:] if a != "--go"]
    if len(args) != 4 or args[0] not in ("sheet", "still"):
        print("usage: images.py sheet|still SHOW_DIR EPISODE_DIR ID [--go]")
        return 2
    try:
        print("\n".join(make(*args, go=go)))
    except (Refused, OSError, json.JSONDecodeError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
