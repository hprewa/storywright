"""Check an episode plan (episode.json) before any shot is made.

    python3 tools/episode.py check PATH/episode.json      # exit 0 if the plan holds
    python3 tools/episode.py summary PATH/episode.json    # one line per shot

The agent writes the story; this decides whether it fits. Each problem is one line naming the
shot and what is wrong. Rules (SPEC.md, Part 1):

- every shot has a unique id like s01 (or s01b, for one added later), a length, a picture, and who appears in it;
- a shot made by a video model (the default) is 1 to max_shot_seconds long and has a still
  prompt and a video prompt; a shot made in the edit ("made_in": "edit") needs neither;
- narration fits its shot: at most max_words_per_second words a second, in every language the
  episode is made in ("languages", primary first; narration is then a map of language to text,
  and max_words_per_second can be a map too, since languages differ in pace);
- every cast member a shot names is in the episode's cast;
- the shots add up to target_seconds, within tolerance (10% by default);
- the style line is set, and asks for no text and no dialogue: titles go in the edit, and
  every voice comes from the audio step, so no character speaks on screen (no lip-sync);
- a shot can say how it comes in from the one before ("transition": "dissolve", "page" for a page
  turn, "dip" for down to black and up again, or "flash" for up to white and back; "transition_seconds"
  for how long, centred on the cut); without one it is a straight cut. Its transitions take at most half of a shot;
- a shot's "speaker" (who voices its line, off screen) is "narrator" or a cast member;
- "film_seconds", how long to film it, is at least the shot's length and at most one generation;
  "video_refs" (whose sheets go with the start still) names cast the shot shows; and "move", an
  action a person films for the shot to copy, says "who" makes it on screen and what to "do";
- each of a shot's "sounds" (its effects) has a "file", when it starts ("at", in seconds from the cut;
  it may ring on past the shot's end) and, if not as recorded, a "volume";
- a shot's "grade" turns its light in the edit (tools/grade.py): a "look", which is a .cube file, and the times it comes in
  "from" and "to", in seconds from the cut, both within the shot. Only a take of its own can have one;
- "music_mix" (how the music sits) sets any of "volume", "fade_in" and "fade_out", each 0 or more;
- "fight", for a plan with a fight or a chase, names its "threat" (a cast member) and its first and last
  shot ("from", "to"). The threat is in the cast of every shot between them, or the shot's "threat_seen"
  says what of it we see (its shadow, its beam); in the first shot it is there itself, before anyone reacts.
  In a beat where it is there, nobody else has a smiling face, unless their "why" says that it is meant. "slow" says why the
  fight isn't cut fast, if it isn't, and "one_way" why it doesn't go to and fro (tools/beats.py);
- "thumbnail" names the picture that will stand for the episode where viewers choose: a shot's still ("s08"), or the
  still of its end ("s08_end"). In an episode made in stages it can be a still of its own (tools/beats.py says how);
- an episode made in stages has "beats", and they hold (tools/beats.py). Its shots need no prompts: stills and
  takes are made from the beats, and a "video_prompt" only adds what happens on the way from one to the next. Every beat
  also says what we hear, in few words (tools/hear.py).
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402

DEFAULTS = {"max_shot_seconds": 8, "max_words_per_second": 2.5, "tolerance": 0.10}
SHOT_ID = re.compile(r"^s\d{2,3}[a-z]?$")
MADE_IN = {"video", "edit"}
SMILE = re.compile(r"smil|grin|giggl|laugh|smirk|\bcheer|\bhappy|\bjoy|\bplayful", re.I)
TRANSITIONS = {"dissolve": 0.5, "page": 0.83, "dip": 0.6, "flash": 0.25}  # and how long each takes unless the shot says


def words(text):
    """Words in `text`, split on spaces, so scripts with combining marks (Devanagari) count right."""
    return sum(1 for t in (text or "").split() if any(ch.isalnum() for ch in t))


def languages(plan):
    """The episode's languages, primary first (one, "en", if the plan names none)."""
    return list(plan.get("languages") or ["en"])


def narration(shot, lang, primary):
    """The shot's narration in `lang`: a plain string counts as the primary language."""
    text = shot.get("narration")
    if isinstance(text, dict):
        return text.get(lang) or ""
    return (text or "") if lang == primary else ""


def rate(rules, lang):
    limit = rules["max_words_per_second"]
    if isinstance(limit, dict):
        return limit.get(lang, DEFAULTS["max_words_per_second"])
    return limit


def transition(shot):
    """How a shot comes in from the one before it, and over how many seconds; (None, 0) is a straight cut."""
    kind = shot.get("transition")
    return (kind, shot.get("transition_seconds", TRANSITIONS.get(kind, 0))) if kind else (None, 0)


def transition_problems(shots):
    """What is wrong with how the shots come in, as lines of text."""
    out, halves = [], [0.0] * (len(shots) + 1)
    for i, shot in enumerate(shots):
        sid, (kind, over) = shot.get("id", f"shot #{i + 1}"), transition(shot)
        if kind is None:
            if "transition_seconds" in shot:
                out.append(f"{sid}: transition_seconds needs a transition")
        elif kind not in TRANSITIONS:
            out.append(f"{sid}: transition must be one of {sorted(TRANSITIONS)}")
        elif i == 0:
            out.append(f"{sid}: it is the first shot, so it has nothing to come in from")
        elif shot.get("continues"):
            out.append(f"{sid}: it goes straight on from the shot before, so it can't have a transition")
        elif not isinstance(over, (int, float)) or over <= 0:
            out.append(f"{sid}: transition_seconds must be more than 0")
        else:
            halves[i] = over / 2
    for i, shot in enumerate(shots):
        secs, taken = shot.get("seconds"), halves[i] + halves[i + 1]
        if isinstance(secs, (int, float)) and taken > secs / 2:
            out.append(f"{shot.get('id')}: its transitions take {taken:g} s of its {secs:g} s; at most half")
    return out


def sound_problems(shot, secs):
    """What is wrong with a shot's sound effects, as lines of text."""
    out, sid = [], shot.get("id")
    for s in shot.get("sounds", []):
        name, at = s.get("file"), s.get("at")
        if not name:
            out.append(f"{sid}: a sound needs a 'file'")
        elif not isinstance(at, (int, float)) or not 0 <= at < secs:
            out.append(f"{sid}: the sound '{name}' must start from 0 to {secs:g} s")
        elif s.get("volume", 1) < 0:
            out.append(f"{sid}: the sound '{name}' has a volume below 0")
    return out


def grade_problems(shot, after, secs):
    """What is wrong with how the edit turns a shot's light, as lines of text. `after` is the next shot, or None."""
    sid, grade = shot.get("id"), shot.get("grade")
    if grade is None:
        return []
    if not isinstance(grade, dict):
        return [f"{sid}: its grade must be a 'look' with 'from' and 'to'"]
    out, (start, end) = [f"{sid}: its grade has '{key}'; it takes look, from and to" for key in grade if key not in ("look", "from", "to")], (
        grade.get(key) for key in ("from", "to"))
    if not str(grade.get("look") or "").endswith(".cube"):
        out.append(f"{sid}: the look of its grade must be a .cube file")
    if not all(isinstance(at, (int, float)) for at in (start, end)) or not 0 <= start < end <= secs:
        out.append(f"{sid}: its grade must run 'from' one moment 'to' a later one, within its {secs:g} s")
    if shot.get("made_in", "video") != "video":
        out.append(f"{sid}: a grade turns the light of a take, and this shot is made in the edit")
    if shot.get("continues") or (after or {}).get("continues"):
        out.append(f"{sid}: a grade needs a take of its own, and " + (
            "this shot goes straight on from the one before" if shot.get("continues") else f"{after.get('id')} goes straight on from this one"))
    return out


def fought(plan):
    """The ids of the shots of the plan's fight, from its first to its last; none without a fight."""
    fight, ids = plan.get("fight"), [s.get("id") for s in plan["shots"]]
    return ids[ids.index(fight["from"]):ids.index(fight["to"]) + 1] if fight else []


def fight_problems(plan, cast):
    """Shots of the fight that leave out who it is against, and people who smile at it, as lines of text."""
    out, shots = [], plan["shots"]
    for s in shots:
        if "threat_seen" in s and not str(s["threat_seen"] or "").strip():
            out.append(f"{s.get('id')}: threat_seen must say what of it we see")
    if "fight" not in plan:
        return out
    fight, ids = plan["fight"], [s.get("id") for s in shots]
    threat, first, last = (fight.get(k) for k in ("threat", "from", "to"))
    if threat not in cast:
        out.append(f"fight: '{threat}' is not in the cast")
    out += [f"fight: there is no shot '{i}'" for i in (first, last) if i not in ids]
    if threat not in cast or first not in ids or last not in ids:
        return out
    if ids.index(first) > ids.index(last):
        return out + [f"fight: {first} comes after {last}"]
    for s in shots:
        if s["id"] not in fought(plan) or threat in s.get("cast", []):
            continue
        if s["id"] == first:
            out.append(f"{first}: the fight starts here, so '{threat}' itself must be on screen, before anyone reacts to it")
        elif "threat_seen" not in s:
            out.append(f"{s['id']}: '{threat}' is the threat of the fight and isn't in the shot; add it to the cast, "
                       "or say in threat_seen what of it we see (its shadow, its beam)")
    used = {b for s in shots if s["id"] in fought(plan) for b in s.get("beats", [])}
    for beat in plan.get("beats", []):
        here = beat.get("who") or {}
        if beat.get("id") in used and beats.seen(here.get(threat, {})):
            out += [f"{beat['id']}: {who} has the face '{now['face']}' while {threat} is there: nobody smiles in danger. If it is meant, "
                    'say so in "why"' for who, now in here.items()
                    if who != threat and SMILE.search(str(now.get("face") or "")) and not now.get("why")]
    return out


def problems(plan):
    """Every reason `plan` (a parsed episode.json) is not ready, as lines of text."""
    out = []
    if not isinstance(plan, dict):
        return ["the plan is not a JSON object"]
    rules = {**DEFAULTS, **plan.get("rules", {})}
    for key in ("show", "episode", "title", "target_seconds", "style", "cast", "shots"):
        if key not in plan:
            out.append(f"missing '{key}'")
    if out:
        return out
    style = plan["style"] or ""
    if not style.strip():
        out.append("the style line is empty")
    else:
        if "no text" not in style.lower():
            out.append("the style line must ask for 'no text' (titles and captions go in the edit)")
        if "no dialogue" not in style.lower():
            out.append("the style line must ask for 'no dialogue' (voices come from the audio step; "
                       "no one speaks on screen)")
    for key, value in plan.get("music_mix", {}).items():
        if key not in ("volume", "fade_in", "fade_out"):
            out.append(f"music_mix has '{key}'; it takes volume, fade_in and fade_out")
        elif not isinstance(value, (int, float)) or value < 0:
            out.append(f"music_mix: {key} must be 0 or more")
    cast = {c.get("id") for c in plan["cast"] if isinstance(c, dict)}
    for c in plan["cast"]:
        if not isinstance(c, dict) or not c.get("id") or not c.get("sheet"):
            out.append(f"cast entry {c!r} needs an id and a sheet")
    seen, total = set(), 0.0
    shots = plan["shots"]
    langs = languages(plan)
    if len(set(langs)) != len(langs):
        out.append("a language is listed twice")
    if not shots:
        out.append("the episode has no shots")
    for i, shot in enumerate(shots):
        sid = shot.get("id", f"shot #{i + 1}")
        if not SHOT_ID.match(str(shot.get("id", ""))):
            out.append(f"{sid}: id must look like s01")
        if sid in seen:
            out.append(f"{sid}: id used twice")
        seen.add(sid)
        made_in = shot.get("made_in", "video")
        if made_in not in MADE_IN:
            out.append(f"{sid}: made_in must be one of {sorted(MADE_IN)}")
        secs = shot.get("seconds")
        if not isinstance(secs, (int, float)) or secs <= 0:
            out.append(f"{sid}: needs a length in seconds")
            continue
        total += secs
        if made_in == "video":
            if secs > rules["max_shot_seconds"]:
                out.append(f"{sid}: {secs} s is longer than one generation "
                           f"({rules['max_shot_seconds']} s); split it into two shots")
            for key in () if "beats" in plan else ("still_prompt", "video_prompt"):
                if not (shot.get(key) or "").strip():
                    out.append(f"{sid}: needs a {key}")
        if not (shot.get("picture") or "").strip():
            out.append(f"{sid}: needs a picture (one line on what we see)")
        for who in shot.get("cast", []):
            if who not in cast:
                out.append(f"{sid}: '{who}' is not in the cast")
        for who in shot.get("video_refs", []):
            if who not in shot.get("cast", []):
                out.append(f"{sid}: video_refs: '{who}' is not in the shot")
        if not secs <= shot.get("film_seconds", secs) <= max(secs, rules["max_shot_seconds"]):
            out.append(f"{sid}: film_seconds must be from {secs:g} to {rules['max_shot_seconds']:g}")
        if "move" in shot and not all(str(shot["move"].get(k) or "").strip() for k in ("who", "do")):
            out.append(f"{sid}: a move needs 'who' and 'do'")
        out += sound_problems(shot, secs) + grade_problems(shot, shots[i + 1] if i + 1 < len(shots) else None, secs)
        speaker = shot.get("speaker", "narrator")
        if speaker != "narrator" and speaker not in cast:
            out.append(f"{sid}: speaker '{speaker}' must be 'narrator' or in the cast")
        for key in ("narration", "delivery"):
            for lang in shot[key] if isinstance(shot.get(key), dict) else ():
                if lang not in langs:
                    out.append(f"{sid}: {key} in '{lang}', which is not in the episode's languages")
        spoken = any(narration(shot, lang, langs[0]) for lang in langs)
        for lang in langs:
            line = narration(shot, lang, langs[0])
            if spoken and not line.strip():
                out.append(f"{sid}: no narration in '{lang}'")
            n = words(line)
            if n and n / secs > rate(rules, lang):
                fits = int(rate(rules, lang) * secs)
                tag = f" ({lang})" if len(langs) > 1 else ""
                out.append(f"{sid}: {n} words of narration{tag} in {secs} s; at most {fits} fit")
    import hear  # here, because it needs this file first
    out += transition_problems(shots) + fight_problems(plan, cast) + beats.problems(plan) + hear.problems(plan)
    if isinstance(plan.get("thumbnail"), dict) and "beats" not in plan:
        out.append("a thumbnail of its own is made from a beat, and the plan has none: name one of the shots' stills")
    elif not isinstance(plan.get("thumbnail", {}), dict) and str(plan["thumbnail"]).removesuffix("_end") not in seen:
        out.append(f"the thumbnail is '{plan['thumbnail']}', which is no picture of the plan")
    target = plan["target_seconds"]
    if isinstance(target, (int, float)) and target > 0 and shots:
        if abs(total - target) > rules["tolerance"] * target:
            out.append(f"the shots add up to {total:g} s; the target is {target:g} s "
                       f"(within {rules['tolerance']:.0%})")
    return out


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def summary(plan):
    lines = [f"{plan['show']} episode {plan['episode']}: {plan['title']}"]
    total = 0
    for s in plan["shots"]:
        total += s["seconds"]
        lines.append(f"  {s['id']}  {s['seconds']:>4g} s  {s.get('made_in', 'video'):5}  "
                     f"{words(narration(s, languages(plan)[0], languages(plan)[0])):>2} words  "
                     f"{s['picture'][:60]}")
    lines.append(f"  total {total:g} s of {plan['target_seconds']:g} s")
    return "\n".join(lines)


def asked(plan):
    """What the approval of the beats asks of a plan that has no faults, as {check: [what is wrong]}. `problems` leaves it out, or an episode that
    was finished before a check was there would be wrong all of a sudden."""
    import hear
    return {"hear": hear.unheard(plan), "rhythm": beats.rhythm(plan), "to and fro": beats.tussle(plan), "light": beats.stray(plan)}


def main(argv):
    if len(argv) != 3 or argv[1] not in ("check", "summary"):
        print(__doc__.strip().splitlines()[0])
        print("usage: episode.py check|summary PATH/episode.json")
        return 2
    try:
        plan = load(argv[2])
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read the plan: {e}")
        return 1
    if argv[1] == "summary":
        print(summary(plan))
        return 0
    import hear
    found, says = problems(plan), any("hear" in b for b in plan.get("beats", []))
    found = found or ([line for lines in asked(plan).values() for line in lines] if says else [])
    for line in found:
        print(line)
    if not found and "beats" in plan and not says:
        print(f"note: {hear.unheard(plan)[0]}")  # no fault in a plan from before; in a new one the approval of the beats asks for it
    if not found:
        print(f"ok: {len(plan['shots'])} shots, {sum(s['seconds'] for s in plan['shots']):g} s")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
