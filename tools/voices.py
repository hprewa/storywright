"""Speak an episode's lines by API, each in its character's voice, and check they fit.

    python3 tools/voices.py SHOW_DIR EPISODE_DIR SHOTS LANG [--voice NAME] [--go]

SHOTS is one shot (s01) or several joined (s01+s02), which must have the same speaker. Without --go
it only prints the words, the voice and the cost. With --go it makes one recording and measures it:
a line that runs past its shot is reported as too long.

A shot may set "delivery" (how to say this one line, or {"en": ..., "hi": ...} where the languages need
different directions) and "wordless" (a sound with no words, such as "<chuckle>", for a shot with no
narration; it is left out of the captions).

The voice comes from the speaker's entry in cast.json: "voices" ({"en": "a voice name"}) and "voice"
(how they speak). The narrator is the cast member named by the plan's narrator, "cast". --voice tries
another voice, saved apart as EPISODE_DIR/audio/samples/<who>_<lang>_<voice>_take1.wav; real takes
are EPISODE_DIR/audio/<lang>/s01_take1.wav. The budget, cost log and refusals are those of images.py.
"""

import array
import base64
import io
import json
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import budget  # noqa: E402
import episode  # noqa: E402
import images  # noqa: E402
import shots  # noqa: E402
from images import Refused  # noqa: E402

LANGUAGE = {"en": "English with a gentle Indian accent", "hi": "Hindi, as a native speaker"}
LEAST = 0.01  # held for each call until its real cost is known


def audio_in(reply):
    """("audio/wav", bytes) from the reply; bare samples are wrapped as a 24 kHz mono file."""
    for step in reversed(reply.get("steps") or []):
        for part in reversed(step.get("content") or []) if step.get("type") == "model_output" else []:
            if part.get("type") == "audio" and part.get("data"):
                data = base64.b64decode(part["data"])
                if data[:4] != b"RIFF":
                    out = io.BytesIO()
                    with wave.open(out, "wb") as w:
                        w.setnchannels(1)
                        w.setsampwidth(2)
                        w.setframerate(24000)
                        w.writeframes(data)
                    data = out.getvalue()
                return "audio/wav", data
    raise Refused(f"the model sent no sound ({json.dumps(reply.get('error') or reply.get('status'))[:400]})")


def length(data):
    """Seconds until the last word ends; quiet after it doesn't count.

    Counted from the bytes there, since a streamed header can state a wrong length."""
    with wave.open(io.BytesIO(data), "rb") as w:
        frame, rate = w.getnchannels() * w.getsampwidth(), w.getframerate()
        sound, wide = w.readframes(w.getnframes()), w.getsampwidth() == 2
    whole = len(sound) / frame / rate
    if not wide or not sound:
        return whole
    samples = array.array("h", sound[:len(sound) // 2 * 2])
    if sys.byteorder == "big":
        samples.byteswap()
    step = max(1, rate * frame // 200)  # a hundredth of a second
    loud = [max(map(abs, samples[i:i + step])) for i in range(0, len(samples), step)]
    last = max((i for i, v in enumerate(loud) if v > max(loud) * 0.02), default=None)
    return whole if last is None else min(whole, (last + 1) * step * 2 / frame / rate)


def lines_of(plan, ids, lang):
    """(speaker, words, seconds available) for the shots named."""
    langs = episode.languages(plan)
    if lang not in langs:
        raise Refused(f"the episode has no '{lang}'")
    by_id = {s["id"]: s for s in plan["shots"]}
    who, text, secs = set(), [], 0
    for sid in ids:
        shot = by_id.get(sid, {})
        line = episode.narration(shot, lang, langs[0]).strip() or shot.get("wordless", "")
        if not line:
            raise Refused(f"{sid}: no line in '{lang}'")
        who.add(by_id[sid].get("speaker", "narrator"))
        text.append(line)
        secs += by_id[sid]["seconds"]
    if len(who) > 1:
        raise Refused(f"{'+'.join(ids)}: more than one speaker ({', '.join(sorted(who))})")
    who = who.pop()
    if who == "narrator":
        who = plan.get("narrator", {}).get("cast", who)
    return who, " ".join(text), secs


def directions(plan, ids, lang):
    """How the plan asks for these lines to be said, one text for each shot that says."""
    asked = [s.get("delivery") for s in plan["shots"] if s["id"] in ids]
    return [d.rstrip(".") for d in (x.get(lang) if isinstance(x, dict) else x for x in asked) if d]


def request_body(model, text, voice, style):
    return {"model": model,
            "input": [{"type": "text", "text": text,
                       "annotations": [{"type": "speech_metadata", "style": style}]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]}}


def make(show, ep, ids, lang, voice=None, go=False, prices=None, transport=shots.send):
    show, ep, ids = Path(show), Path(ep), ids.split("+")
    prices = prices or images.read(budget.PRICES)
    prod = images.read(show / "production.json")
    plan = episode.load(ep / "episode.json")
    found = budget.problems(prod, prices, show) + episode.problems(plan)
    if found:
        raise Refused("; ".join(found))
    if prod["routes"]["narration"] != "api":
        raise Refused(f"the route for 'narration' is '{prod['routes']['narration']}', not 'api'")
    who, text, secs = lines_of(plan, ids, lang)
    cast = next((c for c in images.read(show / "cast.json")["cast"] if c["id"] == who), None)
    if not cast:
        raise Refused(f"'{who}' is not in cast.json, so there is no voice for them")
    name = voice or cast.get("voices", {}).get(lang)
    if not name:
        raise Refused(f"{who} has no voice chosen in '{lang}' (cast.json, voices)")
    style = f"{cast['voice']}. {LANGUAGE.get(lang, lang)}."
    style += "".join(f" {d}." for d in directions(plan, ids, lang))
    said = {k: v for k, v in plan.get("pronounce", {}).items() if k in text}
    if said:
        style += " Say the names as: " + "; ".join(f"{k} = {v}" for k, v in said.items()) + "."
    sp, limit = prices["speech"], budget.limit(prod, show, ep)
    cost = max(LEAST, secs * sp["tokens_per_second"] * sp["per_million_audio_tokens"] / 1e6)

    def price(reply):
        by = (reply.get("usage") or {}).get("output_tokens_by_modality") or []
        tokens = sum(m.get("tokens", 0) for m in by if m.get("modality") == "audio")
        return round(tokens * sp["per_million_audio_tokens"] / 1e6, 5)

    takes = images.load_takes(ep)
    images.afford(takes, cost, limit)
    out = [f"narration {'+'.join(ids)} ({lang}): {who} as {name}, at most ${cost:.3f}; "
           f"${images.spent(takes):.2f} of ${limit:.2f} spent so far", f"words: {text}", f"style: {style}"]
    if not go:
        return out + ["not made: add --go to make it"]
    label = f"{who}_{lang}_{name}" if voice else f"{'+'.join(ids)}_{lang}"
    stem = ep / "audio" / "samples" / label if voice else ep / "audio" / lang / "+".join(ids)
    body = request_body(sp["model"], text, name, style)
    fits = {}

    def find(reply):
        mime, data = audio_in(reply)
        fits["seconds"] = round(length(data), 2)
        return mime, data

    done = images.paid_call(show, ep, "narration", label, sp["model"], cost, limit, stem, "take",
                            lambda: transport(body), find, price=price, voice=name, words=text)
    got = fits["seconds"]
    verdict = "fits" if got <= secs else f"TOO LONG by {got - secs:.1f} s"
    return out + [f"{done}; {got:g} s of {secs:g} s: {verdict}"]


def main(argv):
    args, voice, go, rest = [], None, False, iter(argv[1:])
    for a in rest:
        if a == "--go":
            go = True
        elif a == "--voice":
            voice = next(rest, None)
        else:
            args.append(a)
    if len(args) != 4 or any(a.startswith("--") for a in args):
        print("usage: voices.py SHOW_DIR EPISODE_DIR SHOTS LANG [--voice NAME] [--go]")
        return 2
    try:
        print("\n".join(make(*args, voice=voice, go=go)))
    except (Refused, OSError, json.JSONDecodeError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
