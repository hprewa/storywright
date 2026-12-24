"""Cut an episode together from its picked takes and one language's narration, then check the result.

    python3 tools/assemble.py SHOW_DIR EPISODE_DIR LANG OUT.mp4 [--review]

It reads episode.json for the order and lengths, and takes.json for what was picked:
  picks.shots    {"s01": "path"}            the take for each shot made by a video model
  picks.voices   {"en": {"s01": "path"}}    the recording of each line
  picks.trims    {"s01": {"from": 0, "to": 4.7}}   the good part of a take, retimed to the shot
  picks.music    "path"                     optional: looped under everything
Paths are relative to SHOW_DIR. --review fills a voice nobody has picked yet with the newest
recording that fits, so a cut can be watched before its voices are approved.

A shot may set "ambience" (the volume of the take's own sound: 1 is as filmed, 0 mutes it),
"voice_volume" and "music_volume" (1 is the usual level for each), "voice_at" (when its line starts, in
seconds, if not just after the cut), and "continues": true when it goes
straight on from the shot before in the same take, so the sound has no dip at the join. A shot made in
the edit can have a "card" (the words on a black title card), "card_at" (when they appear, in seconds;
they then stay to the last frame) and "sound_from" (a shot whose sound rises under it, full as the words appear, and runs to its end).
A cast member's "effect": "sky" keeps their words dry and clear, with a quiet lower copy under them and
a short, quiet echo behind; while they speak the scene drops 9 dB and its hum (350 to 900 Hz) is
thinned. Sound under any voice is lowered while it speaks. --review also shows a shot whose take is
still to come as its newest still, or as a card with its name. A recording whose words are no longer
the plan's words is never used.

Checks (exit 1 if any fails): length within 5% of the plan; loudness -14 LUFS, give or take 1.5,
with no peak above -1 dB;
no black or frozen picture for more than half a second, title cards aside; every line inside its shot.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import episode  # noqa: E402
import images  # noqa: E402
import voices  # noqa: E402
from images import Refused  # noqa: E402

FPS, WIDTH, HEIGHT, LOUDNESS, PEAK, LEAD = 24, 1280, 720, -14, -1, 0.35


def seconds_of(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return float(out.stdout.strip().rstrip(","))


def words_of(takes, path):
    """What a recording says, from the cost log (a hand-trimmed copy, take1_cut.wav, says what take1 does)."""
    name = path.replace("_cut.", ".")
    return next((c.get("words") for c in takes["calls"] if c.get("file") == name), None)


def newest_still(takes, sid, show):
    """The picked still for a shot, or the newest one made."""
    made = [c["file"] for c in takes["calls"] if c["step"] == "stills" and c["id"] == sid and c["status"] == "ok"]
    found = takes.get("picks", {}).get("stills", {}).get(sid) or (made[-1] if made else None)
    return found if found and (show / found).is_file() else None


def newest_that_fits(takes, sid, lang, secs, show, words):
    for c in reversed(takes["calls"]):
        if c["step"] == "narration" and c["id"] == f"{sid}_{lang}" and c["status"] == "ok":
            if c.get("words", words) != words:
                continue
            if voices.length((show / c["file"]).read_bytes()) <= secs:
                return c["file"]
    return None


def cutting_list(show, plan, takes, cast, lang, review=False):
    """One entry per shot: what to show, what is heard, and when. Refused if anything is missing."""
    picks, primary = takes.get("picks", {}), episode.languages(plan)[0]
    out, missing, t = [], [], 0.0
    for shot in plan["shots"]:
        sid, secs = shot["id"], shot["seconds"]
        item = {"id": sid, "start": t, "seconds": secs, "ambience": shot.get("ambience", 1),
                "voice_volume": shot.get("voice_volume", 1), "music_volume": shot.get("music_volume", 1),
                "card": shot.get("card", "") if shot.get("made_in") == "edit" else None,
                "card_at": shot.get("card_at", 0), "sound": None, "still": None, "pending": False,
                "continues": bool(shot.get("continues")),
                "take": None, "voice": None, "effect": None, "trim": picks.get("trims", {}).get(sid)}
        t += secs
        if shot.get("made_in", "video") == "video":
            item["take"] = picks.get("shots", {}).get(sid)
            if not item["take"] and review:
                item.update(pending=True, card=f"{sid} to come", still=newest_still(takes, sid, show))
            elif not item["take"] or not (show / item["take"]).is_file():
                missing.append(f"{sid}: no picked take")
        elif shot.get("sound_from"):
            other = shot["sound_from"]
            item["sound"] = picks.get("shots", {}).get(other)
            item["trim"] = picks.get("trims", {}).get(other)
            if not item["sound"] or not (show / item["sound"]).is_file():
                missing.append(f"{sid}: no picked take for the sound of '{other}'")
        words = episode.narration(shot, lang, primary).strip() or shot.get("wordless")
        if words:
            item["voice"] = picks.get("voices", {}).get(lang, {}).get(sid)
            if not item["voice"] and review:
                item["voice"] = newest_that_fits(takes, sid, lang, secs, show, words)
            if not item["voice"] or not (show / item["voice"]).is_file():
                missing.append(f"{sid}: no picked voice in '{lang}'")
            elif (words_of(takes, item["voice"]) or words) != words:
                missing.append(f"{sid}: its picked voice says other words than the plan")
            else:
                long = voices.length((show / item["voice"]).read_bytes())
                if long > secs + 0.01:
                    missing.append(f"{sid}: its line runs {long - secs:.1f} s past the shot")
                item["voice_seconds"] = long
                lead = min(shot.get("voice_at", LEAD), max(0, secs - long) / (1 if "voice_at" in shot else 2))
                item["voice_at"] = round(item["start"] + lead, 3)
            who = shot.get("speaker", "narrator")
            item["effect"] = cast.get(who, {}).get("effect")
        out.append(item)
    if missing:
        raise Refused("; ".join(missing))
    return out


def graph(cuts, show, music=None, length_of=seconds_of):
    """(ffmpeg inputs, filter graph) for the cut."""
    inputs, f, joined, spoken, gates = [], [], "", [], []
    for n, c in enumerate(cuts):
        i, sid, secs = len(inputs), c["id"], c["seconds"]
        rise = "" if c["continues"] else "afade=t=in:d=0.08,"
        fall = ("" if n + 1 < len(cuts) and cuts[n + 1]["continues"]
                else f"afade=t=out:st={secs - 0.12:.3f}:d=0.12,")
        frames = round(secs * FPS)
        if c["take"]:
            inputs.append(["-i", str(show / c["take"])])
            trim = c["trim"] or {}
            a = trim.get("from", 0)
            b = trim.get("to") or length_of(show / c["take"])
            speed = max(0.5, (b - a) / secs) if trim else 1
            tempo = f"atempo={speed:.5f}," if abs(speed - 1) > 1e-6 else ""
            f.append(f"[{i}:v:0]trim={a}:{b},setpts=(PTS-STARTPTS)/{speed:.5f},fps={FPS},scale={WIDTH}:{HEIGHT},"
                     f"setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=2,trim=end_frame={frames},"
                     f"setpts=PTS-STARTPTS[v{sid}]")
            f.append(f"[{i}:a:0]atrim={a}:{b},asetpts=PTS-STARTPTS,{tempo}aresample=48000,"
                     f"aformat=channel_layouts=stereo,volume={c['ambience']},{rise}apad,"
                     f"atrim=0:{secs},{fall}asetpts=PTS-STARTPTS[a{sid}]")
        else:
            text = re.sub(r"[^\w .!?-]", "", c["card"] or "")
            if c["still"]:
                inputs.append(["-loop", "1", "-framerate", str(FPS), "-t", str(secs), "-i", str(show / c["still"])])
            else:
                inputs.append(["-f", "lavfi", "-t", str(secs), "-i", f"color=black:s={WIDTH}x{HEIGHT}:r={FPS}"])
            words = (f"drawtext=text='{text}':fontsize=150:fontcolor=0xF8C43D:x=(w-tw)/2:y=(h-th)/2,"
                     + (f"fade=t=in:st={c['card_at']}:d=0.3," if c["card_at"]
                        else f"fade=t=in:d=0.4,fade=t=out:st={secs - 0.7:.2f}:d=0.6,") if text else "")
            if c["pending"]:  # a label for the draft, not a title
                words = (f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},"
                         f"drawtext=text='{text}':fontsize=34:fontcolor=white:box=1:boxcolor=black@0.6:"
                         "boxborderw=12:x=30:y=h-th-30,")
            f.append(f"[{i}:v:0]{words}setsar=1,format=yuv420p,trim=end_frame={frames},setpts=PTS-STARTPTS[v{sid}]")
            if c["sound"]:
                trim, k = c["trim"] or {}, len(inputs)
                inputs.append(["-i", str(show / c["sound"])])
                a, b = trim.get("from", 0), trim.get("to") or length_of(show / c["sound"])
                f.append(f"[{k}:a:0]atrim={a}:{b},asetpts=PTS-STARTPTS,aresample=48000,"
                         f"aformat=channel_layouts=stereo,aloop=loop=-1:size={int((b - a) * 48000)},"
                         f"volume={c['ambience']},afade=t=in:d={c['card_at'] + 0.4:.2f},atrim=0:{secs},{fall}asetpts=PTS-STARTPTS[a{sid}]")
            else:
                f.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{secs}[a{sid}]")
        joined += f"[v{sid}][a{sid}]"
    total = sum(c["seconds"] for c in cuts)
    f.append(f"{joined}concat=n={len(cuts)}:v=1:a=1[v][scene]")
    for c in cuts:
        if c["voice"]:
            i = len(inputs)
            inputs.append(["-i", str(show / c["voice"])])
            at, sid, source = int(c["voice_at"] * 1000), c["id"], f"[{i}:a:0]"
            if c["effect"] == "sky":
                f.append(f"{source}aresample=48000,asplit=3[dry{sid}][deep{sid}][far{sid}]")
                f.append(f"[deep{sid}]asetrate=36000,aresample=48000,atempo=1.33333,lowpass=f=500,"
                         f"volume=0.3[low{sid}]")
                f.append(f"[far{sid}]adelay=140,highpass=f=300,lowpass=f=2500,volume=0.1[back{sid}]")
                f.append(f"[dry{sid}][low{sid}][back{sid}]amix=inputs=3:duration=longest:normalize=0[sky{sid}]")
                source = f"[sky{sid}]"
                a, b = c["voice_at"] - 0.3, c["voice_at"] + c["voice_seconds"] + 0.4
                gates.append(f"clip((t-{a:.3f})/0.3,0,1)*clip(({b:.3f}-t)/0.4,0,1)")
            f.append(f"{source}aresample=48000,aformat=channel_layouts=stereo,volume={c['voice_volume']},adelay={at}|{at}[n{c['id']}]")
            spoken.append(f"[n{c['id']}]")
    bed = "[scene]"
    if music:
        i = len(inputs)
        level = "0.35" + "".join(  # each change eases in and out over half a second
            f"*(1+({c['music_volume']}-1)*clip((t-{c['start']})*2,0,1)*clip(({c['start'] + c['seconds']}-t)*2,0,1))"
            for c in cuts if c["music_volume"] != 1)
        inputs.append(["-stream_loop", "-1", "-i", str(show / music)])
        f.append(f"[{i}:a:0]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total},volume='{level}':eval=frame,"
                 f"afade=t=in:d=1.5,afade=t=out:st={total - 2}:d=2[music]")
        f.append("[scene][music]amix=inputs=2:duration=first:normalize=0[bed]")
        bed = "[bed]"
    if spoken:
        f.append(f"{''.join(spoken)}amix=inputs={len(spoken)}:duration=longest:normalize=0,apad,"
                 f"atrim=0:{total},asplit=2[voice][key]")
        if gates:  # 1 while a voice from the sky speaks, 0 the rest of the time, eased between
            now = "+".join(gates)
            f.append(f"{bed}asplit=2[open][shut]")
            f.append(f"[open]volume='1-({now})':eval=frame[full]")
            f.append(f"[shut]equalizer=f=620:t=h:w=560:g=-12,volume='0.355*({now})':eval=frame[low9]")
            f.append("[full][low9]amix=inputs=2:duration=first:normalize=0[thin]")
            bed = "[thin]"
        f.append(f"{bed}[key]sidechaincompress=threshold=0.02:ratio=6:attack=40:release=500[low]")
        f.append("[low][voice]amix=inputs=2:duration=first:normalize=0[mix]")
        bed = "[mix]"
    f.append(f"{bed}alimiter=limit=0.9[out]")
    return inputs, ";".join(f)


def ffmpeg(*args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *args], capture_output=True, text=True)
    if r.returncode:
        raise Refused("ffmpeg failed: " + r.stderr[-900:])
    return r.stderr


def levels(path):
    """(loudness in LUFS, highest true peak in dB) of the whole file."""
    log = ffmpeg("-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-")
    return (float(re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", log)[-1]),
            float(re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", log)[-1]))


def loudness(path):
    return levels(path)[0]


def faults(path, cuts):
    """What is wrong with the finished file, as lines of text."""
    out, plan = [], sum(c["seconds"] for c in cuts)
    got = seconds_of(path)
    if abs(got - plan) > 0.05 * plan:
        out.append(f"it is {got:.1f} s long; the plan says {plan:g} s")
    level, peak = levels(path)
    if abs(level - LOUDNESS) > 1.5:
        out.append(f"its loudness is {level:g} LUFS; it should be near {LOUDNESS}")
    if peak > PEAK:
        out.append(f"it peaks at {peak:g} dB; at most {PEAK}")
    cards = [(c["start"], c["start"] + c["seconds"]) for c in cuts if not c["take"]]
    log = ffmpeg("-i", str(path), "-an", "-vf", "blackdetect=d=0.5:pix_th=0.05,freezedetect=n=-60dB:d=0.5",
                 "-f", "null", "-")
    for what, start in re.findall(r"(black|freeze)_start:\s*([\d.]+)", log):
        if not any(a - 0.1 <= float(start) < b for a, b in cards):
            out.append(f"the picture is {'black' if what == 'black' else 'frozen'} at {float(start):.1f} s")
    return out


def make(show, ep, lang, out, review=False):
    show, ep, out = Path(show), Path(ep), Path(out)
    plan = episode.load(ep / "episode.json")
    found = episode.problems(plan)
    if found:
        raise Refused("; ".join(found))
    cast = {c["id"]: c for c in images.read(show / "cast.json")["cast"]}
    takes = images.load_takes(ep)
    cuts = cutting_list(show, plan, takes, cast, lang, review)
    inputs, filters = graph(cuts, show, takes.get("picks", {}).get("music"))
    raw = out.with_name(out.stem + ".raw.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        ffmpeg(*[a for i in inputs for a in i], "-filter_complex", filters, "-map", "[v]", "-map", "[out]",
               "-c:v", "libx264", "-crf", "20", "-preset", "fast", "-c:a", "aac", "-b:a", "256k", str(raw))
        gain = LOUDNESS - loudness(raw)
        ffmpeg("-i", str(raw), "-c:v", "copy", "-af",
               f"volume={gain:.2f}dB,alimiter=limit=0.79:level=false", "-ar", "48000",
               "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out))
    finally:
        raw.unlink(missing_ok=True)
    return cuts, faults(out, cuts)


def main(argv):
    args = [a for a in argv[1:] if a != "--review"]
    if len(args) != 4 or any(a.startswith("--") for a in args):
        print("usage: assemble.py SHOW_DIR EPISODE_DIR LANG OUT.mp4 [--review]")
        return 2
    try:
        cuts, wrong = make(*args, review="--review" in argv)
    except (Refused, OSError, ValueError) as e:
        print(f"refused: {e}")
        return 1
    print(f"wrote {args[3]}: {len(cuts)} shots, {sum(c['seconds'] for c in cuts):g} s, {loudness(args[3]):g} LUFS")
    print("\n".join(wrong) if wrong else "ok: length, loudness, picture and lines all pass")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
