"""Make one video take of a shot by API, starting from its approved still.

    python3 tools/shots.py SHOW_DIR EPISODE_DIR SHOT_ID [--final] [--go]
    python3 tools/shots.py fix SHOW_DIR EPISODE_DIR SHOT_ID "What to change." [--final] [--go]

Without --go it only prints the prompt, the still and the cost. With --go it makes one take, at the
"try" resolution in production.json, or at the "final" one with --final. The budget, the cost log
and the refusals are those of images.py, and one more: it refuses a shot whose still has not been
approved. An approved still is named in takes.json, under picks, stills:

    {"picks": {"stills": {"s01": "episodes/01-name/stills/s01_try1.jpg"}}, "calls": [...]}

A shot may ask for more than its still. "video_refs" sends the sheets of the cast it names, so someone
who turns round or starts far away keeps their look; with sheets along, a take may leave its first and last picture. "film_seconds" films longer than the shot needs.
A picture under picks, ends in takes.json is the shot's exact last frame: with a clean picture at
both ends, a costume has less room to drift. And once a person has filmed the shot's "move", and the
file is under picks, moves in takes.json, the take copies that movement:

    {"picks": {"stills": {...}, "ends": {"s01": "episodes/01-name/stills/s01_try2.jpg"},
               "moves": {"s01": "episodes/01-name/moves/s01_move.mp4"}}, "calls": [...]}

In an episode made in stages (tools/stage.py) a clip is only ever made between its approved start still and its
approved end still; a shot whose ending doesn't matter says why in "no_end". The words come from the two beats and the
motion rules (skills/shots). What happens on the way goes between them: the beats in the middle of a long shot, then its own
"video_prompt". The moves of the approved rough cut go in too: what each one does, what the camera reacts to, and when (tools/beats.py:
"does", "reacts_to", "beat_times", "camera_times"). A camera that moves is told so from the shot's two cameras, or in the words of
"camera_move". What has happened to somebody, such as dust or a torn sleeve (a beat's "state": tools/beats.py), is told to stay on them, for a take
adds none by itself and lets it wear off on the way. The clip runs a second longer than the shot at each end, because the last second, in which a
take slows down, is never used. At a "continuous" join (tools/beats.py) there is no such second: one clip ends on the picture that the next one starts from.
If the clip before it is better cut short, the picture it is cut at goes under picks, joins ({"s03": "episodes/01-name/joins/s03.png"}):
the next clip then starts from that one instead of the still. Light is drawn over the picked take afterwards, for nothing (tools/light.py):
the clip is told what the beats have "filmed", and one whose words ask for a beam or for sparks isn't made.

Takes are saved as EPISODE_DIR/takes/s01_take1.mp4 and recorded with their resolution and length.

"fix" changes one thing in a take that is good otherwise: the shot's picked take (takes.json, under
picks, shots), or its newest. It costs as much as the take did, and is saved as the next one. The pick may also be a
take that was mended in code after it was filmed: two takes joined at a cut, a hand painted out, dust put on somebody. It
is in no log, so its length and its resolution come from the file.
"""

import base64
import json
import math
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
import budget  # noqa: E402
import episode  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import stage  # noqa: E402
import view  # noqa: E402
from images import Refused  # noqa: E402

HOST = "generativelanguage.googleapis.com"
MOVES = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}
# words after which a foot has to slide
SLIDES = re.compile(r"\b(?:slid\w*|slip\w*|skid\w*|shov\w+|push\w*|drag\w*|fling\w*|flung|throw\w*|roll\w*|fall\w*|fell|stumbl\w+)\b", re.I)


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


def used(prices):
    """A function that says what a reply comes to by the tokens it counts, or None if it counts none or the list has no token prices."""
    per = prices["video"].get("per_million") or {}

    def price(reply):
        counts = reply.get("usage") or {}
        return round(sum((counts.get(kind) or 0) * each for kind, each in per.items()) / 1e6, 6) or None
    return price


def request_body(model, prompt, files, resolution, aspect, seconds=None):
    """The files in the order the prompt speaks of them: the first frame, the last, sheets, a filmed move.
    Without `seconds` the video is as long as the one that is sent."""
    parts = [{"type": "video" if f.suffix.lower() in MOVES else "image",
              "mime_type": MOVES.get(f.suffix.lower()) or images.MIME[f.suffix.lower()],
              "data": base64.b64encode(f.read_bytes()).decode()} for f in files]
    only_a_still = [p["type"] for p in parts] == ["image"]
    return {"model": model, "input": parts + [{"type": "text", "text": prompt}],
            **({"generation_config": {"video_config": {"task": "image_to_video"}}} if only_a_still else {}),
            "response_format": {"type": "video", **({"duration": f"{seconds}s"} if seconds else {}),
                                "resolution": resolution, "aspect_ratio": aspect}}


def ready(show, ep, sid, prices):
    """(production, plan, shot, takes) once the plan, the route and the shot are all in order."""
    prod = images.read(show / "production.json")
    plan = episode.load(ep / "episode.json")
    found = budget.problems(prod, prices, show) + episode.problems(plan)
    if found:
        raise Refused("; ".join(found))
    if prod["routes"]["shots"] != "api":
        raise Refused(f"the route for 'shots' is '{prod['routes']['shots']}', not 'api'")
    stage.need(show, ep, "motion")
    shot = next((s for s in plan["shots"] if s["id"] == sid), None)
    if not shot or shot.get("made_in", "video") != "video":
        raise Refused(f"'{sid}' is not a shot made by the video model")
    return prod, plan, shot, images.load_takes(ep)


def stays(show, lay, plan, shot, unnamed=()):
    """What has happened to everyone in a staged shot, as a video model is told of it: what is on them all the way through, and what is there by the end."""
    import keyframes
    frames, by_id, on = [f for f in beats.frames(plan, filmed=True) if f["shot"] == shot["id"]], {b["id"]: b for b in plan["beats"]}, beats.on_them(plan)
    ends = [by_id[b] for b in beats.ends(shot)]
    first, last = (keyframes.on_them(plan, lay, beat, keyframes.in_sight(show, lay, plan, f), unnamed) for beat, f in zip(ends, (frames[0], frames[-1])))
    kept = {who for who in first if on[ends[1]["id"]].get(who) == on[ends[0]["id"]][who] or not beats.seen(ends[1]["who"].get(who, {}))}
    said = [[f"{keyframes.called(lay, who)}: {how}" for who, how in some.items()] for some in (
        {who: how for who, how in first.items() if who in kept},  # and not whoever has been washed clean by the end
        {who: how for who, how in last.items() if first.get(who) != how})]
    return " ".join(words + "; ".join(some) + "." for words, some in zip((
        "What has happened to them shows on them all the way through, and doesn't wear off: ", "By the end this shows too, and stays: "), said) if some)


def mended(show, file, prices, resolution):
    """What the log would say of a take that was mended in code after it was filmed: its file, whole seconds and resolution, or the one that takes are
    tried at if nothing is made at its own."""
    import assemble  # here, because only this needs all that it reads
    own = f"{view.picture_size(show / file)[1]}p"
    return {"file": file, "seconds": math.ceil(round(assemble.seconds_of(show / file), 2)),
            "resolution": own if own in prices["video"]["per_second"] else resolution}


def fix(show, ep, sid, change, go=False, prices=None, transport=send, final=False):
    """Change one thing in a shot's take and keep the rest, at the take's resolution or at the final one. Returns the lines to print."""
    show, ep = Path(show), Path(ep)
    prices = prices or images.read(budget.PRICES)
    prod, plan, shot, takes = ready(show, ep, sid, prices)
    made = [c for c in takes["calls"] if c["step"] == "shots" and c["id"] == sid and c.get("status") == "ok"]
    pick = takes.get("picks", {}).get("shots", {}).get(sid)
    source = next((c for c in reversed(made) if c["file"] == (pick or c["file"])), None)
    if made and pick and not source and (show / pick).is_file():
        source = mended(show, pick, prices, prod["resolution"]["try"])
    if not source or not (show / source["file"]).is_file():
        raise Refused(f"there is no take of {sid} in the log to change" + (f" (its pick is {pick})" if pick else ""))
    resolution, seconds = prod["resolution"]["final"] if final else source["resolution"], source["seconds"]
    cost = round(seconds * prices["video"]["per_second"][resolution], 4)
    model, limit = prices["video"]["model"].split()[0], budget.limit(prod, show, ep)
    kept = stays(show, called_in(show, ep)[0], plan, shot) if shot.get("beats") else ""
    prompt = f"{change.strip()} Keep everything else the same. {kept}".strip()
    images.afford(takes, cost, limit)
    lines = [f"shots {sid}: {model}, {seconds} s at {resolution}, ${cost:.3f}; "
             f"${images.spent(takes):.2f} of ${limit:.2f} spent so far", f"take: {source['file']}",
             f"prompt: {prompt}"]
    if not go:
        return lines + ["not made: add --go to make it"]
    body = request_body(model, prompt, [show / source["file"]], resolution,
                        plan.get("settings", {}).get("aspect", "16:9"))
    return lines + [images.paid_call(show, ep, "shots", sid, model, cost, limit, ep / "takes" / sid, "take",
                                     lambda: transport(body), video_in, used(prices), resolution=resolution, seconds=seconds,
                                     change=change.strip(), **{"from": source["file"]})]


def called_in(show, ep):
    """(the layout, the cast by id), with what a video model hears instead of a name that makes it draw somebody else ("called" in cast.json, or in the
    layout)."""
    lay, cast = layout.load(ep), images.cast_of(show, ep)
    return {**lay, "people": {who: {**man, **({"called": cast[who]["called"]} if cast.get(who, {}).get("called") else {})}
                              for who, man in lay["people"].items()}}, cast


def between(show, ep, plan, shot, takes):
    """(start still, end still, words) of a staged shot. Refused if one is missing: nothing is made from words alone."""
    import keyframes  # here, because only a staged episode has a layout
    lay, cast = called_in(show, ep)
    if beats.stray(plan, shot["id"]):
        raise Refused("; ".join(beats.stray(plan, shot["id"])))
    frames = [f for f in beats.frames(plan, filmed=True) if f["shot"] == shot["id"]]
    stills = [images.keyframe(takes, f) for f in frames]
    missing = [keyframes.name_of(f) for f, still in zip(frames, stills) if not still]
    if missing:
        raise Refused(f"{shot['id']}: no approved still for {' and '.join(missing)}")
    goes_on = takes.get("picks", {}).get("joins", {}).get(shot["id"])
    if goes_on and shot.get("continuous"):
        stills[0] = goes_on
    by_id = {b["id"]: b for b in plan["beats"]}
    (first, last), middle = (by_id[e] for e in beats.ends(shot)), [by_id[b] for b in shot["beats"][1:-1]]
    start, end = (keyframes.in_sight(show, lay, plan, f) for f in (frames[0], frames[-1]))
    turns = [f"{keyframes.called(lay, who)} goes from {now['face']} to {last['who'][who]['face']}" for who, now in first["who"].items()
             if who in start and who in end and view.face_shows(start[who]) and view.face_shows(end[who])
             and now["face"] != last["who"][who]["face"]]
    # someone nobody may recognise yet, such as a demon that looks like a hill, is never named
    veiled = {w for f, beat in ((frames[0], first), (frames[-1], last)) for w, now in beat["who"].items()
              if (f["poses"].get(w) or now.get("pose")) in cast.get(w, {}).get("disguise", {})}
    ways = {}
    for who in [w for w in {**first["who"], **last["who"]} if w in {*start, *end} and w not in veiled]:
        if who not in end:
            gone = last["who"].get(who, {}).get("hidden")
            ways.setdefault(f"out of sight: {gone}" if gone else "out of the picture", []).append(who)
        elif who not in start:
            ways.setdefault("in the picture too", []).append(who)
    moved = [f"{keyframes.listed(keyframes.called(lay, w) for w in them)} {'is' if len(them) == 1 else 'are'} {way}" for way, them in ways.items()]
    before, after = beats.spare(plan, shot["id"])
    timed = [f"{f'After about {before + t:g} seconds: ' if 'beat_times' in shot else ''}" for t in beats.times(shot)[1:-1]]
    way = " ".join(filter(None, [when + beats.says(shot, beats.on_the_way(n), b, filmed=True) for n, (when, b) in enumerate(zip(timed, middle), 1)]
                          + [shot.get("video_prompt", "").strip()]))
    unnamed = [who for who in lay["people"] if who in veiled or who not in {*start, *end}]  # to name somebody is to ask for them

    def told(text):
        return "" if any(keyframes.names(lay, who, text) for who in unnamed) else text.strip().rstrip(".")
    acts = [f"{keyframes.called(lay, who)} {told(beats.does(shot, who))}" for who in shot.get("does", {})
            if who not in unnamed and told(beats.does(shot, who))]
    moves = shot.get("camera_move", "").strip() or view.travel(lay["places"][first["place"]], frames[0]["camera"],
                                                                         frames[-1]["camera"] if len(frames) > 1 else beats.camera(shot, -1),
                                                                         into=lay["places"][last["place"]])
    if moves.startswith("moves slowly") and not shot.get("camera_move"):
        since, until = shot.get("camera_times", (0, beats.action(shot)))
        moves = (f"stands still for the first {before + since:g} seconds, then " if since else "") + moves + (
            " all the way through, from what the first picture shows to what the last one shows" if "camera_times" not in shot else
            ", from what the first picture shows to what the last one shows" + (
                f", and is there after {before + until:g} seconds" if until < beats.action(shot) else ""))
    why = told(shot.get("reacts_to", ""))
    happens = f"It starts: {beats.says(shot, 'start', first, filmed=True)} " + (f"Then: {way} " if way else "") + (
        f"It ends: {beats.says(shot, 'end', last, filmed=True)}")
    feet = "slide only where somebody is pushed, slips or falls" if SLIDES.search(" ".join([happens, *acts])) else "never slide"
    words = " ".join(filter(None, [
        "For about the first second they only go on with what they are doing in the first picture." if before else "",
        keyframes.renamed(happens, lay),
        f"What each one does: {'; '.join(keyframes.renamed(line, lay) for line in acts)}." if acts else "",
        f"The faces change only as in the two pictures: {'; '.join(turns)}." if turns else "Every face keeps the expression it has.",
        stays(show, lay, plan, shot, unnamed),
        "They are already moving in the first moment. " + (
            "Nobody stops, poses or waits before the end." if len(stills) == 1 else
            "The action is over about a second before the end, and in that last second everything goes on moving, as in the last picture: "
            "nobody stops, poses or waits." if after else
            "It moves on at the same speed right up to the last picture, and is still moving there: nobody stops, poses or waits, and the "
            "camera doesn't slow down."),
        f"Fast movements have natural motion blur. Weight is real: feet step and grip the ground and {feet}, and hands, claws "
        "and wings keep their shape. Everyone keeps their size.",
        f"By the end {', and '.join(moved)}. Nobody else appears or disappears." if moved else "Nobody appears or disappears.",
        keyframes.renamed(f"The camera {moves[:1].lower() + moves[1:]}." + (f" It reacts to {why}." if why else ""), lay) if moves
        else "The camera doesn't move.",
        "Nothing passes in front of the camera."]))
    return stills[0], (stills[1] if len(stills) > 1 else None), words


def make(show, ep, sid, final=False, go=False, prices=None, transport=send):
    show, ep = Path(show), Path(ep)
    prices = prices or images.read(budget.PRICES)
    prod, plan, shot, takes = ready(show, ep, sid, prices)
    picks, words = takes.get("picks", {}), shot.get("video_prompt", "")
    pick, end = (picks.get(kind, {}).get(sid) for kind in ("stills", "ends"))
    if shot.get("beats"):
        pick, end, words = between(show, ep, plan, shot, takes)
    if not pick:
        raise Refused(f"{sid}: no approved still in takes.json (picks, stills)")
    still = show / pick
    if not still.is_file():
        raise Refused(f"{sid}: the approved still is missing: {still}")
    sheets = [show / images.cast_of(show, ep)[who]["sheet"] for who in shot.get("video_refs", [])]
    gone = [f"missing sheet: {p}" for p in sheets if not p.is_file()]
    move = takes.get("picks", {}).get("moves", {}).get(sid) if "move" in shot else None
    gone += [f"the {what} is missing: {f}" for what, f in (("filmed move", move), ("last frame", end))
             if f and not (show / f).is_file()]
    if gone:
        raise Refused(f"{sid}: {'; '.join(gone)}")
    resolution = prod["resolution"]["final" if final else "try"]
    seconds = budget.filmed(shot, prices, beats.spare(plan, sid))
    cost = round(seconds * prices["video"]["per_second"][resolution], 4)
    model, limit = prices["video"]["model"].split()[0], budget.limit(prod, show, ep)
    prompt = (f"Use the {'first ' if sheets or move or end else ''}attached picture as the exact first frame"
              + (" and the second as the exact last frame, and film what happens between them. " if end
                 else " and animate it. ")
              + "Keep every face, costume, colour and line as drawn. "
              + ("The other pictures are the characters' sheets: they only show how each one looks from every side, so "
                 "keep to them, and never show a sheet. " if sheets else "")
              + (f"{shot['move']['who'][0].upper() + shot['move']['who'][1:]} moves exactly like the person in the "
                 "attached video: the same action, weight and timing. Take only the movement from it, never the "
                 "person, the clothes or the room. " if move else "")
              + f"One continuous shot, no cuts. {words.strip()} "
              f"{plan['style'].strip()} Natural sound of the scene only: no speech, no singing, no music.")
    images.afford(takes, cost, limit)
    lines = [f"shots {sid}: {model}, {seconds} s at {resolution}, ${cost:.3f}; "
             f"${images.spent(takes):.2f} of ${limit:.2f} spent so far", f"still: {still}",
             *([f"last frame: {show / end}"] if end else []), *(f"sheet: {p}" for p in sheets),
             *([f"move: {show / move}"] if move else []), f"prompt: {prompt}"]
    if not go:
        return lines + ["not made: add --go to make it"]
    files = [still, *([show / end] if end else []), *sheets, *([show / move] if move else [])]
    body = request_body(model, prompt, files, resolution, plan.get("settings", {}).get("aspect", "16:9"), seconds)
    return lines + [images.paid_call(show, ep, "shots", sid, model, cost, limit, ep / "takes" / sid, "take",
                                     lambda: transport(body), video_in, used(prices), resolution=resolution,
                                     seconds=seconds, still=pick, **({"end": end} if end else {}),
                                     **({"move": move} if move else {}))]


def main(argv):
    flags = {a for a in argv[1:] if a.startswith("--")}
    args = [a for a in argv[1:] if not a.startswith("--")]
    change = args[:1] == ["fix"] and len(args) == 5 and not flags - {"--go", "--final"}
    if not change and (len(args) != 3 or flags - {"--go", "--final"}):
        print("usage: shots.py SHOW_DIR EPISODE_DIR SHOT_ID [--final] [--go]\n"
              "       shots.py fix SHOW_DIR EPISODE_DIR SHOT_ID \"What to change.\" [--final] [--go]")
        return 2
    try:
        print("\n".join(fix(*args[1:], final="--final" in flags, go="--go" in flags) if change else
                        make(*args, final="--final" in flags, go="--go" in flags)))
    except (Refused, OSError, json.JSONDecodeError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
