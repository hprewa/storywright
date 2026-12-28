"""Make an episode's files for a game: the picture with its scenes' sound, and each language's lines apart.

    python3 tools/gamefiles.py SHOW_DIR EPISODE_DIR OUT_DIR LANG [LANG ...]

It writes, from the same picks and the same mix as tools/assemble.py:
  picture.ogv           the film with the scenes' own sound (and any music), and no narration
  narration_<lang>.ogg  that language's lines, each in its place, in a file as long as the film
  captions_<lang>.srt   the same lines as captions, each shown while it is spoken

A game starts the picture and one narration at the same moment, both at full volume, and what it plays is the
finished film: the scenes are already lowered under the lines, and where the film holds its loudest moments
down, both files are held down together. The scenes are lowered under a line in any of the languages, so
name every language the game has, and make all the files again when one is added. The first sets the level,
and the others' lines are brought to it.

Godot moves a video by the game's frames and its sound by the clock, so if the game stalls while the film plays
(loading a level, say), the picture stays behind from then on. The assemble skill says how a game keeps them
together, and what a browser needs.

The picture is Ogg Theora with Vorbis sound, the only video Godot plays without an add-on, made with the
settings in its docs ("Playing videos"). Those docs also say to use a daily build of ffmpeg for it.

Checks (exit 1 if any fails): a kind of file Godot plays; every frame there (an ffmpeg older than 8 leaves out
those where nothing moves); the picture's sound and each narration as long as the film; every line the
recording that was picked, in its place, and none in the picture's own sound; and the two together as loud as
the film, near -14 LUFS with no peak above -1 dB.
"""

import array
import math
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble  # noqa: E402
import episode  # noqa: E402
import narration  # noqa: E402
from images import Refused  # noqa: E402

PLAYS = ["theora", "yuv420p", "vorbis"]  # what Godot opens
VIDEO = ["-c:v", "libtheora", "-q:v", "6", "-g:v", "64"]  # Godot's docs: "Recommended Theora encoding settings"
SOUND = ["-c:a", "libvorbis", "-q:a", "6"]
AFTER = 0.3  # seconds a caption stays once its line has ended
LEAST = 1.2  # and the shortest time it is shown


def shown(cuts):
    """When each line's caption is on screen: (start, end) by shot. It never runs into the next line."""
    said = [c for c in cuts if c["voice"]]
    ends = [c["voice_at"] for c in said[1:]] + [cuts[-1]["start"] + cuts[-1]["seconds"]]
    return {c["id"]: (c["voice_at"], min(end, c["voice_at"] + max(LEAST, c["voice_seconds"] + AFTER)))
            for c, end in zip(said, ends)}


def graph(tongues, show, music=None, marks="", length_of=assemble.seconds_of):
    """(ffmpeg inputs, filters for the picture, [v], filters for the sound, [all]).

    [all] is every sound side by side, so one limiter can hold them all down at once: the scenes in channels
    0 and 1, then four for each language: its lines in two, and the lines and scenes together in two."""
    inputs, picture, sound = assemble.scenes(next(iter(tongues.values())), show, music, length_of, marks)
    gates, n = [], len(tongues)
    for lang, cuts in tongues.items():
        said, sky = assemble.lines(cuts, show, inputs, f"voice_{lang}")
        sound += said + [f"[voice_{lang}]asplit=3[key_{lang}][with_{lang}][say_{lang}]"]
        gates += sky
    sound.append("".join(f"[key_{x}]" for x in tongues) + f"amix=inputs={n}:duration=first:normalize=0[key]")
    sound += assemble.lowered(gates)
    sound.append(f"[low]asplit={n + 1}[scenes]" + "".join(f"[low_{x}]" for x in tongues))
    sound += [f"[low_{x}][with_{x}]amix=inputs=2:duration=first:normalize=0[mix_{x}]" for x in tongues]
    sound.append("[scenes]" + "".join(f"[say_{x}][mix_{x}]" for x in tongues) + f"amerge=inputs={2 * n + 1}[all]")
    return inputs, picture, sound


def samples(path):
    """A file's sound in one channel, as 8000 whole numbers a second."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-ac", "1", "-ar", "8000",
                          "-f", "s16le", "-"], capture_output=True).stdout
    found = array.array("h", out[:len(out) // 2 * 2])
    if sys.byteorder == "big":
        found.byteswap()
    return found


def alike(a, b):
    """How far two pieces of sound are the same sound: 1 is the same, near 0 has nothing in common."""
    under = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    return abs(sum(x * y for x, y in zip(a, b))) / under if under else 0


def faults(out, tongues, show):
    """What is wrong with the files, as lines of text."""
    picture, wrong = out / "picture.ogv", []
    cuts = next(iter(tongues.values()))
    total = sum(c["seconds"] for c in cuts)
    kind = assemble.about(picture, "v", "codec_name", "pix_fmt") + assemble.about(picture, "a", "codec_name")
    if kind != PLAYS:
        wrong.append(f"Godot can't play the picture: it is {', '.join(kind)}, not {', '.join(PLAYS)}")
    count = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                            "stream=nb_read_packets", "-of", "csv=p=0", str(picture)], capture_output=True, text=True)
    got, frames = int(count.stdout.strip().rstrip(",") or 0), round(total * assemble.FPS)
    if got != frames:
        wrong.append(f"the picture has {got} frames, not {frames} (ffmpeg before 8 loses still ones: use a newer one)")
    scenes = samples(picture)
    if len(scenes) / 8000 < total - 0.05:
        wrong.append(f"the picture's own sound ends at {len(scenes) / 8000:.2f} s, not {total:.2f} s")
    for lang, cuts in tongues.items():
        said = out / f"narration_{lang}.ogg"
        codec, long = assemble.about(said, "a", "codec_name", "duration")
        if codec != PLAYS[2]:
            wrong.append(f"Godot can't play {said.name}: it is {codec}, not {PLAYS[2]}")
        if abs(float(long) - total) > 0.05:
            wrong.append(f"{said.name} is {float(long):.2f} s long; the picture is {total:.2f} s")
        voice = samples(said)
        for c in (c for c in cuts if c["voice"]):
            a, long = int(c["voice_at"] * 1000) * 8, int(c["voice_seconds"] * 8000)
            line = voice[a:a + long]
            if alike(line, samples(show / c["voice"])[:long]) < 0.5:  # its own is over 0.9, another's under 0.1
                wrong.append(f"{said.name} doesn't have the line of {c['id']} in its place")
            if alike(line, scenes[a:a + long]) > 0.3:
                wrong.append(f"the picture's own sound has the line of {c['id']} in it ({lang})")
        level, peak = assemble.measured(assemble.ffmpeg(
            "-i", str(picture), "-i", str(said), "-filter_complex", "[1:a]pan=stereo|c0=c0|c1=c0[both];[0:a][both]"
            "amix=inputs=2:normalize=0,ebur128=peak=true[out]", "-map", "[out]", "-f", "null", "-"))
        if abs(level - assemble.LOUDNESS) > 1.5:
            wrong.append(f"with {said.name} its loudness is {level:g} LUFS; it should be near {assemble.LOUDNESS}")
        if peak > assemble.PEAK:
            wrong.append(f"with {said.name} it peaks at {peak:g} dB; at most {assemble.PEAK}")
    return wrong


def make(show, ep, out, *langs):
    show, ep, out = Path(show), Path(ep), Path(out)
    plan, takes, cast = assemble.opened(show, ep)
    tongues = {}
    for lang in langs:
        if lang not in episode.languages(plan):
            raise Refused(f"the episode has no '{lang}'")
        tongues[lang] = assemble.cutting_list(show, plan, takes, cast, lang, ep=ep)
        if not any(c["voice"] for c in tongues[lang]):
            raise Refused(f"nothing is said in '{lang}'")
    first = next((show / c["take"] for c in tongues[langs[0]] if c["take"]), None)
    music, marks = takes.get("picks", {}).get("music"), assemble.marks_of(first)
    inputs, picture, sound = graph(tongues, show, music, marks)
    given = [a for i in inputs for a in i]

    def loudness(k):
        """Of the scenes and the lines of language k together, before anything is held down."""
        mix = f"[all]pan=stereo|c0=c{4 * k + 4}|c1=c{4 * k + 5},ebur128=peak=true[mix]"
        return assemble.measured(assemble.ffmpeg(*given, "-filter_complex", ";".join(sound + [mix]), "-map", "[mix]",
                                                 "-f", "null", "-"))[0]
    level = loudness(0)
    for k, lang in enumerate(langs[1:], 1):  # the scenes are shared, so it is the lines that are brought to the first's
        more = 10 ** ((level - loudness(k)) / 20)
        for c in tongues[lang]:
            c["voice_volume"] *= more
    inputs, picture, sound = graph(tongues, show, music, marks)
    parts = ["[p0]pan=stereo|c0=c0|c1=c1[scene]"]
    parts += [f"[p{k + 1}]pan=mono|c0=c{4 * k + 2}[only_{x}]" for k, x in enumerate(tongues)]
    sound.append(f"[all]volume={assemble.LOUDNESS - level:.2f}dB,alimiter=limit=0.79:level=false:latency=true,"
                 f"asplit={len(parts)}" + "".join(f"[p{k}]" for k in range(len(parts))))
    out.mkdir(parents=True, exist_ok=True)
    files = ["-map", "[v]", "-map", "[scene]", *VIDEO, *SOUND, str(out / "picture.ogv")]
    for lang, cuts in tongues.items():
        files += ["-map", f"[only_{lang}]", *SOUND, str(out / f"narration_{lang}.ogg")]
        (out / f"captions_{lang}.srt").write_text(narration.captions(plan, lang, shown(cuts)), encoding="utf-8")
    assemble.ffmpeg(*given, "-filter_complex", ";".join(picture + sound + parts), *files)
    return tongues, faults(out, tongues, show)


def main(argv):
    if len(argv) < 5 or any(a.startswith("--") for a in argv[1:]):
        print("usage: gamefiles.py SHOW_DIR EPISODE_DIR OUT_DIR LANG [LANG ...]")
        return 2
    try:
        _, wrong = make(*argv[1:])
    except (Refused, OSError, ValueError) as e:
        print(f"refused: {e}")
        return 1
    size = (Path(argv[3]) / "picture.ogv").stat().st_size / 1e6
    print(f"wrote {argv[3]}: picture.ogv ({size:.1f} MB), and the narration and captions in {', '.join(argv[4:])}")
    print("\n".join(wrong) if wrong else "ok: every frame is there, and each narration fits the picture")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
