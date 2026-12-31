"""Make a character sheet or a still by API, within the episode's budget.

    python3 tools/images.py sheet SHOW_DIR EPISODE_DIR CAST_ID [--go]
    python3 tools/images.py still SHOW_DIR EPISODE_DIR SHOT_ID [--go]
    python3 tools/images.py fix SHOW_DIR EPISODE_DIR SHOT_ID "What to change." [CAST_ID ...] [--from=PICTURE] [--go]

In an episode made in stages every shot has a start still and an end still: s08 and s08_end. What is sent for them is
written by tools/keyframes.py, from the layout and the beats, and never from words alone.

A fix takes the shot's picked still, or its newest, changes that one thing and keeps the rest. It is
saved as the next try, and the log says what it was made from and what was asked. Name only the cast
whose sheets the change needs: a sheet of the place pulls the whole picture towards its own framing.
With --from it starts from another picture in SHOW_DIR instead, such as a frame saved from a take.

Without --go it only prints the prompt, the attachments and the cost. With --go it makes one
image, and never retries by itself. It refuses to start when:
- the step's route in production.json is not "api";
- the episode is made in stages, and its rough cut isn't approved yet: until then nothing at all is paid for (tools/stage.py);
- it is a still of an episode made in stages, and the stage before, or this one picture, isn't approved (tools/stage.py);
- this call would take the episode's recorded spend over its limit (tools/budget.py);
- an attachment is missing.

Every call is written to EPISODE_DIR/takes.json: step, id, file, model, version, cost. The file
is named by try (cast/grandma_try1.png, EPISODE_DIR/stills/s01_try1.png), so nothing is overwritten.
Several can run at once: the check of the budget and each write to takes.json are done under a lock.
A cast entry may set "pose" (default "standing") and "sheet_note", which replaces the line that
tells the model the attached character is someone else (for a younger version of them, say). It may
also set "sheet_prompt" and "sheet_refs", its own words and pictures in place of the show's usual
ones: for a second look beside the first, a place, or a second picture of the same character. A sheet is wide, 16:9, whatever shape the
episode has, because several views stand beside each other on it; "sheet_aspect" makes it another.
A shot may list "still_refs": earlier stills its picture must match, such as the same room.
A call that breaks off after it was sent is recorded at full price, since it may have been billed.
A finished one is recorded at what its own token counts come to: the model's thinking is billed too.

The key: a session whose network adds it to requests needs nothing; otherwise set GEMINI_API_KEY.
"""

import base64
import contextlib
import datetime
import fcntl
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
EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp",
       "video/mp4": ".mp4", "audio/wav": ".wav",
       "audio/mpeg": ".mp3", "audio/mp3": ".mp3"}


class Refused(Exception):
    """The call was not made, or gave no image; the message says why."""


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_takes(ep):
    path = Path(ep) / "takes.json"
    return read(path) if path.exists() else {"calls": []}


@contextlib.contextmanager
def locked(ep):
    """takes.json, read fresh and written back on leaving, with no other run in between."""
    path = Path(ep) / "takes.json"
    with open(Path(ep) / ".takes.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        takes = load_takes(ep)
        yield takes
        text = json.dumps(takes, indent=2, ensure_ascii=False) + "\n"
        part = path.with_suffix(".part")
        part.write_text(text, encoding="utf-8")
        part.replace(path)


def spent(takes):
    return sum(c["cost"] for c in takes["calls"])


def cast_of(show, ep=None):
    """The show's cast by id; for an episode, with what its own cast.json says of somebody in the place of what the show's does. That is for what
    is so in it alone, such as a face drawn for it. Faces are put in one by one, and null takes something away."""
    cast = {c["id"]: c for c in read(Path(show) / "cast.json")["cast"]}
    own = Path(ep) / "cast.json" if ep else None
    for c in read(own)["cast"] if own and own.is_file() else []:
        was = cast.get(c["id"], {})
        if not was and "sheet" not in c:
            raise Refused(f"{own}: the show's cast.json has no '{c['id']}'")
        faces = {"expressions": {**was.get("expressions", {}), **c["expressions"]}} if c.get("expressions") else {}
        cast[c["id"]] = {k: v for k, v in {**was, **c, **faces}.items() if v is not None}
    return cast


def sheet(show, who, ep=None):
    """(prompt, attachments) for the sheet of one cast entry: its own, or the show's usual ones."""
    show, cast = Path(show), cast_of(show, ep)
    if who not in cast:
        raise Refused(f"'{who}' is not in cast.json")
    c = cast[who]
    refs = c.get("sheet_refs", read(show / "production.json").get("sheet_refs", []))
    note = c.get("sheet_note", "do not draw the attached character.")
    prompt = c.get("sheet_prompt") or (
        f"Character reference sheet for {c['name']}: {c['look']}. Draw this new character in "
        f"exactly the same art style as the attached sheet; {note} "
        "Exactly four full-body views in a row: front, three-quarter, side and back, the same "
        f"character, clothes and size in each, {c.get('pose', 'standing')}, on a plain light grey background. "
        "Flat cel-shaded cartoon, clean dark outline, one darker shade per colour, not a photo, "
        "not realistic, no text, no labels.")
    return prompt, [show / r for r in refs]


def job(kind, show, ep, who):
    """(step, prompt, attachments, file stem) for one image."""
    show, ep = Path(show), Path(ep)
    plan = episode.load(ep / "episode.json")
    found = episode.problems(plan)
    if found:
        raise Refused("the plan does not pass the check yet: " + "; ".join(found))
    if kind == "sheet":
        return "cast", *sheet(show, who, ep), show / "cast" / who
    if "beats" in plan:
        import keyframes  # here, because it needs this file first
        return "stills", *keyframes.request(show, ep, who), ep / "stills" / who
    cast = cast_of(show, ep)
    shot = next((s for s in plan["shots"] if s["id"] == who), None)
    if not shot or shot.get("made_in", "video") != "video":
        raise Refused(f"'{who}' is not a shot that needs a still")
    refs = shot.get("attach_only") or ([cast[w]["sheet"] for w in shot.get("cast", [])] +
                                       shot.get("still_refs", []) + plan.get("style_refs", []))
    prompt = (f"One single full-frame picture, not a reference sheet. {shot['still_prompt'].strip()} "
              f"{plan['style'].strip()}")
    return "stills", prompt, [show / r for r in dict.fromkeys(refs)], ep / "stills" / who


def newest_still(takes, sid, show):
    """The picked still for a shot, or the newest one made."""
    made = [c["file"] for c in takes["calls"] if c["step"] == "stills" and c["id"] == sid and c["status"] == "ok"]
    kind, shot = ("ends", sid[:-4]) if sid.endswith("_end") else ("stills", sid)
    found = takes.get("picks", {}).get(kind, {}).get(shot) or (made[-1] if made else None)
    return found if found and (show / found).is_file() else None


def keyframe(takes, frame):
    """The picked still for one of a staged plan's pictures (tools/beats.py), or None. A picture that repeats the one
    before it has the same still."""
    shot, which = frame["same"] or (frame["shot"], frame["which"])
    return takes.get("picks", {}).get("stills" if which == "start" else "ends", {}).get(shot)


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


def used(price, reply):
    """What the tokens in a reply come to, or None if it doesn't count them or the list has no token prices."""
    counts, per = reply.get("usageMetadata") or {}, price.get("per_million")
    if not counts or not per:
        return None
    out = {d["modality"]: d["tokenCount"] for d in counts.get("candidatesTokensDetails", [])}
    words = counts.get("thoughtsTokenCount", 0) + out.get("TEXT", 0)
    return round((counts.get("promptTokenCount", 0) * per["input"] + words * per["text"]
                  + out.get("IMAGE", 0) * per["image"]) / 1e6, 6)


def fix(show, ep, sid, change, using=(), **more):
    """Change one thing in a shot's still and keep the rest. Returns the lines to print."""
    cast = cast_of(show, ep)
    unknown = [w for w in using if w not in cast]
    if not change.strip() or unknown:
        raise Refused(f"not in cast.json: {', '.join(unknown)}" if unknown else "say what to change")
    return make("still", show, ep, sid, change=change.strip(), using=[cast[w]["sheet"] for w in using], **more)


def make(kind, show, ep, who, go=False, prices=None, transport=send, change=None, using=(), start=None):
    """Make one image. Returns the lines to print."""
    show, ep, notes = Path(show), Path(ep), {}
    prices = prices or read(budget.PRICES)
    prod = read(show / "production.json")
    found = budget.problems(prod, prices, show)
    if found:
        raise Refused("; ".join(found))
    step, prompt, attachments, stem = job(kind, show, ep, who)
    if prod["routes"][step] != "api":
        raise Refused(f"the route for '{step}' is '{prod['routes'][step]}', not 'api'")
    if step == "stills":
        import stage  # here, because it needs this file first
        stage.need(show, ep, "keyframes", who)
    if change:
        start = start or newest_still(load_takes(ep), who, show)
        if not start:
            raise Refused(f"{who}: no still to change yet")
        notes = {"from": start, "change": change}
        attachments = [show / start] + [show / sheet for sheet in using]
        prompt = (f"Change only this in the first attached picture: {change} Keep everything else in it exactly as it "
                  "is: the framing, the poses, the faces, the colours and the light. "
                  + ("Any other picture only shows how someone looks. " if using else "")
                  + "Give back one single full-frame picture, not a reference sheet. "
                  + episode.load(ep / "episode.json")["style"].strip())
    missing = [str(p) for p in attachments if not p.is_file()]
    if missing:
        raise Refused("missing attachment: " + ", ".join(missing))
    size = prod.get("image_size", "2k")
    cost = prices["image"]["per_image"][size]
    model = prices["image"]["model"].split()[0]
    limit = budget.limit(prod, show, ep)
    takes = load_takes(ep)
    afford(takes, cost, limit)
    lines = [f"{step} {who}: {model}, {size}, ${cost:.3f}; ${spent(takes):.2f} of ${limit:.2f} spent so far",
             "attach: " + (", ".join(str(p) for p in attachments) or "(none)"), "prompt: " + prompt]
    if not go:
        return lines + ["not made: add --go to make it"]
    aspect = cast_of(show, ep)[who].get("sheet_aspect", "16:9") if step == "cast" else plan_aspect(ep)
    body = request_body(prompt, attachments, aspect, size)
    return lines + [paid_call(show, ep, step, who, model, cost, limit, stem, "try",
                              lambda: transport(model, body), image_in,
                              price=lambda reply: used(prices["image"], reply), **notes)]


def afford(takes, cost, limit):
    if spent(takes) + cost > limit + 1e-9:
        raise Refused(f"over budget: ${spent(takes):.2f} spent, this costs ${cost:.2f}, "
                      f"the budget is ${limit:.2f}")


def paid_call(show, ep, step, who, model, cost, limit, stem, word, ask, find, price=None, **notes):
    """Record one paid call, make it with `ask`, and save the file `find` takes from the reply.

    `price`, if given, works out the real cost from the reply, in place of the estimate."""
    import stage  # here, because it needs this file first
    stage.paid(show, ep)
    with locked(ep) as takes:  # recorded before sending, so a crash can't hide a paid call
        afford(takes, cost, limit)
        n = 1 + sum(1 for c in takes["calls"] if c["step"] == step and c["id"] == who)
        takes["calls"].append({
            "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "step": step, "id": who, "try": n, "file": None, "model": model, "version": None,
            "cost": cost, "status": "sent", **notes})

    def record(**changes):
        with locked(ep) as takes:
            next(c for c in takes["calls"]
                 if (c["step"], c["id"], c["try"]) == (step, who, n)).update(changes)
            return spent(takes)

    try:
        reply = ask()
    except urllib.error.HTTPError as e:
        record(status=f"refused by the API: HTTP {e.code}", cost=0)
        raise Refused(f"HTTP {e.code}: {e.read().decode(errors='replace')[:600]}") from None
    except (OSError, ValueError) as e:
        why = f"broke off, counted at full price: {e}"
        record(status=why)
        raise Refused(why) from None
    record(version=reply.get("modelVersion") or reply.get("model"),
           usage=reply.get("usageMetadata") or reply.get("usage"),
           cost=(price(reply) if price else None) or cost)
    try:
        mime, data = find(reply)
    except (Refused, OSError) as e:
        record(status=str(e), reply_id=reply.get("id"))
        raise
    out = stem.with_name(f"{stem.name}_{word}{n}{EXT.get(mime, '.bin')}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    total = record(status="ok", file=str(out.relative_to(show)) if out.is_relative_to(show) else str(out))
    return f"wrote {out} ({len(data) // 1024} KB); ${total:.2f} of ${limit:.2f} spent"


def plan_aspect(ep):
    return episode.load(Path(ep) / "episode.json").get("settings", {}).get("aspect", "16:9")


def main(argv):
    go = "--go" in argv
    start = next((a[7:] for a in argv if a.startswith("--from=")), None)
    args = [a for a in argv[1:] if a != "--go" and not a.startswith("--from=")]
    if args[:1] == ["fix"] and len(args) > 5:
        args, using = args[:5], args[5:]
    else:
        using = []
    if len(args) != (5 if args[:1] == ["fix"] else 4) or args[0] not in ("sheet", "still", "fix"):
        print("usage: images.py sheet|still SHOW_DIR EPISODE_DIR ID [--go]\n"
              '       images.py fix SHOW_DIR EPISODE_DIR SHOT_ID "What to change." [CAST_ID ...] '
              "[--from=PICTURE] [--go]")
        return 2
    try:
        print("\n".join(fix(*args[1:], using=using, start=start, go=go) if args[0] == "fix" else make(*args, go=go)))
    except (Refused, OSError, json.JSONDecodeError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    import images  # the copy the other tools use, so that a refusal of theirs is one here
    sys.exit(images.main(sys.argv))
