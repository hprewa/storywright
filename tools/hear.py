"""What we hear in every beat of a staged plan: the lines, the music and the key sounds.

    python3 tools/hear.py PATH/episode.json     # all of it, in order and with its times; exit 1 if something is missing

Half of a film is its sound, and as long as that is words it costs nothing to change. So every beat in episode.json (tools/beats.py) says
what we hear from it on:

    "hear": {"line": "But it was no hill.", "music": "stops dead", "sounds": ["a long hiss", "the jaws slam shut"]}

- "line" is what is said, in the episode's first language, word for word as in the "narration" of a shot that shows this beat. Nobody's lips
  move in a take. So the narrator says it or, with "by", somebody from the cast whose face we don't see just then (tools/moves.py looks). And
  every line has to be recorded again in every language, so keep them few and short: at most max_words_per_line words in one of them (12), and
  at most max_words_per_minute for each minute of the film (30). Both can be set in the plan's "rules";
- "music" is what the music does from here on: "goes on", if nothing changes, or "none";
- "sounds" are the key sounds, one to three, those that tell the story. Later an effect says which of them it makes: {"file": "...",
  "at": 1.2, "for": "a long hiss"}, in a shot's "sounds" or in the plan's "beds";
- "silence" says why nothing at all is heard, in place of all that.

The beats are approved only when every one of them says it, something new is heard in each, and the shots have the same lines. The rough cut
writes the music and the sounds on the screen (tools/roughcut.py), the request for the music gets its turns from here (tools/music.py), and in
the sound stage every key sound needs an effect that makes it. What is heard can change without a new approval of the beats: no picture hangs
on it. A plan made before there was "hear" has none in any beat, and works as it did.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
import episode  # noqa: E402

KEYS = "line", "by", "music", "sounds", "silence"
MOST, SHORT, TURN = 3, 6, 10  # key sounds in a beat, words in one of them, and words for what the music does
RULES = {"max_words_per_line": 12, "max_words_per_minute": 30}
GOES_ON = re.compile(r"\W*(it |the music )?((goes|plays|runs|carries) on|continues|stays|the same|as before)( as before| the same)?\W*", re.I)
NONE = re.compile(r"\W*(none|no music|nothing|silence|silent)\W*", re.I)
STOPS = re.compile(r"\W*(it |the music |all of it )?(stops?|ends?|cuts? (off|out)|falls? silent|fades? (out|away))\b", re.I)
EXAMPLE = '"hear": {"music": "stops dead", "sounds": ["a long hiss"]}'


def turns(plan):
    """{beat: what the music does there}, or "" where nothing changes: it goes on, or there was none and there still isn't."""
    out, plays = {}, False
    for beat in plan.get("beats", []):
        music = (beat.get("hear") or {}).get("music", "")
        if NONE.fullmatch(music):
            out[beat["id"]], plays = "stops" if plays else "", False
        elif not music or GOES_ON.fullmatch(music):
            out[beat["id"]] = ""
        else:
            out[beat["id"]], plays = music, not STOPS.match(music)
    return out


def by_id(plan):
    return {b["id"]: b for b in plan.get("beats", [])}


def each(beat, cast):
    """What is wrong with how one beat writes it down, as lines of text."""
    bid, hear = beat.get("id"), beat.get("hear")
    if hear is None:
        return []
    if not isinstance(hear, dict):
        return [f"{bid}: 'hear' must say what we hear: {EXAMPLE}"]
    out = [f"{bid}: 'hear' has '{key}'; it takes {', '.join(KEYS)}" for key in hear if key not in KEYS]
    out += [f"{bid}: '{key}' in 'hear' must say something, or not be there" for key in ("line", "by", "music", "silence")
            if key in hear and not (isinstance(hear[key], str) and hear[key].strip())]
    sounds = hear.get("sounds", [])
    if not isinstance(sounds, list) or not all(isinstance(one, str) and one.strip() for one in sounds):
        return out + [f"{bid}: 'sounds' in 'hear' must be a list of sounds, in words: {EXAMPLE}"]
    if out:
        return out
    if len(sounds) > MOST:
        out.append(f"{bid}: has {len(sounds)} key sounds; at most {MOST}")
    out += [f"{bid}: the sound \"{one}\" has {episode.words(one)} words; at most {SHORT}" for one in sounds if episode.words(one) > SHORT]
    if episode.words(hear.get("music")) > TURN:
        out.append(f"{bid}: has {episode.words(hear['music'])} words for the music; at most {TURN}")
    if "silence" in hear and len(hear) > 1:
        out.append(f"{bid}: is silent, and still has {' and '.join(k for k in hear if k != 'silence')}")
    if "by" in hear and "line" not in hear:
        out.append(f"{bid}: says who speaks, but not the line")
    if hear.get("by", "narrator") not in {*cast, "narrator"}:
        out.append(f"{bid}: '{hear['by']}', who says its line, must be 'narrator' or in the cast")
    return out


def agreed(plan):
    """Where a beat and the shots that show it don't have the same line, as lines of text."""
    out, said, known, first = [], set(), by_id(plan), episode.languages(plan)[0]
    for shot in plan["shots"]:
        words = episode.narration(shot, first, first).strip()
        mine = [known[b] for b in shot.get("beats", []) if b in known and known[b].get("hear", {}).get("line")]
        if not words or not shot.get("beats"):
            continue
        runs = [mine[a:b] for a in range(len(mine)) for b in range(a + 1, len(mine) + 1)]  # a long shot may say those of more than one beat
        run = next((run for run in runs if " ".join(b["hear"]["line"].strip() for b in run) == words), None)
        if run is None:
            out.append(f"{shot['id']}: says \"{words}\", and no beat of it has that line in 'hear'")
            continue
        who = shot.get("speaker", "narrator")
        out += [f"{b['id']}: its line is said by {b['hear'].get('by', 'narrator')}, and in {shot['id']} by {who}" for b in run
                if b["hear"].get("by", "narrator") != who]
        said |= {b["id"] for b in run}
    return out + [f"{b['id']}: no shot that shows it says its line, \"{b['hear']['line']}\": put it into a 'narration'"
                  for b in plan["beats"] if b.get("hear", {}).get("line") and b["id"] not in said]


def problems(plan):
    """What is wrong with what the beats say of it, as lines of text. Nothing, as long as no beat says any: `unheard` finds that."""
    if not any("hear" in b for b in plan.get("beats", [])):
        return []
    out = [line for beat in plan["beats"] for line in each(beat, {c.get("id") for c in plan["cast"]})]
    if out:
        return out
    named = {one for b in plan["beats"] for one in b.get("hear", {}).get("sounds", [])}
    out = [f"{where}: the sound '{s.get('file')}' is \"for\" '{s['for']}', and no beat has that among its key sounds"
           for where, some in [*((s["id"], s.get("sounds", [])) for s in plan["shots"]), ("beds", plan.get("beds", []))]
           for s in some if "for" in s and s["for"] not in named]
    return out + agreed(plan)


def unheard(plan):
    """What the beats leave out, and lines that are too long or too many, as lines of text: for the approval of the beats."""
    if not any(b.get("hear") for b in plan["beats"]):
        return [f"no beat says what we hear: its line, if it has one, what the music does and the key sounds ({EXAMPLE})"]
    out, rules, first, music = [], {**RULES, **plan.get("rules", {})}, episode.languages(plan)[0], turns(plan)
    for beat in plan["beats"]:
        bid, hear = beat["id"], beat.get("hear")
        if not hear:
            out.append(f"{bid}: doesn't say what we hear: {EXAMPLE}")
        elif "silence" in hear:
            continue
        elif "music" not in hear:
            out.append(f"{bid}: doesn't say what the music does: a few words, \"goes on\" or \"none\"")
        elif not (hear.get("line") or hear.get("sounds") or music[bid]):
            out.append(f"{bid}: nothing new is heard in it: give it a key sound, a line or a turn of the music, or say in 'silence' why not")
        long = episode.words((hear or {}).get("line"))
        if long > rules["max_words_per_line"]:
            out.append(f"{bid}: its line has {long} words; at most {rules['max_words_per_line']}, because it is recorded again in every language")
    secs = sum(s["seconds"] for s in plan["shots"])
    words, fit = sum(episode.words(episode.narration(s, first, first)) for s in plan["shots"]), int(rules["max_words_per_minute"] * secs / 60)
    if words > fit:
        out.append(f"the lines have {words} words in {secs:g} s; at most {fit}: let the pictures and the sounds tell the rest")
    return out


def heard(plan):
    """[(when, in seconds from the start of the film, the shot, the beat)] for every beat, where it is first reached."""
    out, at, known = {}, 0.0, by_id(plan)
    for shot in plan["shots"]:
        for bid, when in zip(shot.get("beats", []), beats.times(shot) if known and shot.get("beats") else []):
            out.setdefault(bid, (at + beats.shown(shot, when), shot, known[bid]))
        at += shot["seconds"]
    return list(out.values())


def missing(plan):
    """The key sounds that no effect makes: a check of the sound stage, as lines of text."""
    out, beds = [], {b.get("for") for b in plan.get("beds", [])}
    for beat in plan["beats"]:
        shots = [s for s in plan["shots"] if beat["id"] in s.get("beats", [])]
        made = beds | {one.get("for") for s in shots for one in s.get("sounds", [])}
        out += [f"{beat['id']}: \"{one}\" is a key sound, and nothing in {' and '.join(s['id'] for s in shots)} makes it: put an effect in its "
                "'sounds', and say what it is 'for'" for one in beat.get("hear", {}).get("sounds", []) if one not in made]
    return out


def sheet(plan):
    """All of it in order, in words: what the sound is built from."""
    out, music = [f"{plan['show']} episode {plan['episode']}: {plan['title']}. What we hear:"], turns(plan)
    for at, shot, beat in heard(plan):
        hear = beat.get("hear", {})
        says = [f"{hear.get('by', 'narrator')}: “{hear['line']}”"] if hear.get("line") else []
        says += [f"music: {music[beat['id']]}"] if music[beat["id"]] else []
        says += [", ".join(hear["sounds"])] if hear.get("sounds") else []
        says += [f"silence: {hear['silence']}"] if "silence" in hear else []
        out.append(f"  {int(at // 60)}:{at % 60:04.1f}  {shot['id']}  {beat['id']}  {'; '.join(says) or '(nothing yet)'}")
    return "\n".join(out)


def main(argv):
    if len(argv) != 2:
        print("usage: hear.py PATH/episode.json")
        return 2
    try:
        plan = episode.load(argv[1])
    except (OSError, ValueError) as e:
        print(f"cannot read the plan: {e}")
        return 1
    if "beats" not in plan:
        print("the plan has no beats: only an episode made in stages says what we hear in each")
        return 1
    found = episode.problems(plan)
    left = [] if found else unheard(plan)
    print("\n".join(found or [sheet(plan), *(["", *left] if left else [])]))
    return 1 if found or left else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
