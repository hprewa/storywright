"""A game's files: the picture and each language's lines apart, which together are the finished film."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import assemble  # noqa: E402
import gamefiles  # noqa: E402
import images  # noqa: E402
import narration  # noqa: E402

STYLE = "cartoon, no text, no dialogue"
FFMPEG = shutil.which("ffmpeg") and re.match(r"ffmpeg version n?(\d+)?", subprocess.run(
    ["ffmpeg", "-version"], capture_output=True, text=True).stdout)
OLD = bool(FFMPEG and int(FFMPEG[1] or 99) < 8)  # drops frames where nothing moves, as Godot's docs warn


def run(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


class GameFiles(unittest.TestCase):
    """Two shots and a title; the second shot's line is longer in Hindi."""

    def setUp(self):
        self.show = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.show)
        shot = {"picture": "a", "still_prompt": "a", "video_prompt": "a"}
        self.plan = {"show": "T", "episode": 1, "title": "T", "target_seconds": 6, "style": STYLE,
                     "languages": ["en", "hi"], "cast": [{"id": "sky", "sheet": "none"}], "shots": [
                         {"id": "s01", "seconds": 2, **shot, "narration": {"en": "one two", "hi": "एक दो"},
                          "speaker": "sky", "voice_at": 0.5},
                         {"id": "s02", "seconds": 3, **shot, "narration": {"en": "three", "hi": "तीन चार"}},
                         {"id": "s03", "seconds": 1, "picture": "card", "made_in": "edit", "card": "HI",
                          "sound_from": "s01"}]}
        said = {x: {s: f"{x}_{s}.wav" for s in ("s01", "s02")} for x in ("en", "hi")}
        self.takes = {"picks": {"shots": {"s01": "a.mp4", "s02": "b.mp4"}, "voices": said}, "calls": []}
        for name, seconds, tone in (("en_s01", 1, 700), ("en_s02", 1, 900), ("hi_s01", 1.4, 500), ("hi_s02", 2, 1100)):
            with wave.open(str(self.show / f"{name}.wav"), "wb") as w:
                w.setparams((1, 2, 24000, 0, "NONE", ""))
                turns, up = 0, []  # a rising tone: like speech, and unlike a steady one, it only matches in its place
                for i in range(int(seconds * 24000)):
                    turns += tone * (1 + i / 24000) / 24000
                    up.append(b"\x00\x20" if turns % 1 < 0.5 else b"\x00\xe0")
                w.writeframes(b"".join(up))
        self.cast = {"sky": {"id": "sky", "effect": "sky"}}

    def tongues(self, *langs):
        for name in ("a.mp4", "b.mp4"):
            (self.show / name).touch()
        return {x: assemble.cutting_list(self.show, self.plan, self.takes, self.cast, x) for x in langs}

    def files(self, *langs):
        for name, seconds in (("a.mp4", 2), ("b.mp4", 3)):
            run("-f", "lavfi", "-i", f"testsrc=s=320x180:r=24:d={seconds}", "-f", "lavfi", "-i",
                f"anoisesrc=d={seconds}:a=0.1:seed=1", "-pix_fmt", "yuv420p", self.show / name)
        (self.show / "cast.json").write_text(json.dumps({"cast": list(self.cast.values())}))
        ep = self.show / "ep"
        ep.mkdir()
        (ep / "episode.json").write_text(json.dumps(self.plan))
        (ep / "takes.json").write_text(json.dumps(self.takes))
        with mock.patch.multiple(assemble, WIDTH=320, HEIGHT=180):
            return ep / "game", *gamefiles.make(self.show, ep, ep / "game", *langs)

    def test_a_caption_is_shown_while_its_line_is_spoken(self):
        cuts = self.tongues("en", "hi")
        said = {k: (a, round(b, 2)) for k, (a, b) in gamefiles.shown(cuts["en"]).items()}
        self.assertEqual(said, {"s01": (0.5, 1.8), "s02": (2.35, 3.65)})
        self.assertIn("00:00:02,350 --> 00:00:04,650\nतीन चार",
                      narration.captions(self.plan, "hi", gamefiles.shown(cuts["hi"])))
        cuts["en"][1]["voice_at"] = 1.6  # the next line starts before the caption is done
        self.assertEqual(gamefiles.shown(cuts["en"])["s01"], (0.5, 1.6))

    def test_captions_without_times_keep_to_their_shots(self):
        self.assertIn("00:00:02,000 --> 00:00:05,000\nthree", narration.captions(self.plan, "en"))

    def test_the_scenes_are_lowered_under_every_language(self):
        both = ";".join(gamefiles.graph(self.tongues("en", "hi"), self.show, length_of=lambda p: 3)[2])
        self.assertIn("[key_en][key_hi]amix=inputs=2", both)
        self.assertIn("volume='1-(max(clip((t-0.200)", both)  # the sky speaks in both at once: once is enough
        self.assertIn("[scenes][say_en][mix_en][say_hi][mix_hi]amerge=inputs=5[all]", both)

    def test_a_language_that_is_not_there_refuses(self):
        self.tongues("en")
        with mock.patch.object(assemble, "opened", lambda *a: (self.plan, self.takes, self.cast)):
            for lang, says in (("fr", "the episode has no 'fr'"), ("hi", "s02: no picked voice in 'hi'")):
                self.takes["picks"]["voices"]["hi"].pop("s02", None)
                with self.assertRaises(images.Refused) as e:
                    gamefiles.make(self.show, self.show, self.show, lang)
                self.assertIn(says, str(e.exception))

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_the_files_together_are_the_film_and_a_bad_one_is_caught(self):
        out, tongues, wrong = self.files("en", "hi")
        lost = [x for x in wrong if x.startswith("the picture has 14") and "use a newer one" in x]
        self.assertEqual(wrong, lost if OLD else [])  # an old ffmpeg loses some of the title card, and it is noticed
        self.assertEqual(sorted(p.name for p in out.iterdir()), [
            "captions_en.srt", "captions_hi.srt", "narration_en.ogg", "narration_hi.ogg", "picture.ogv"])
        heard = gamefiles.samples(out / "narration_en.ogg")  # the first line, from the sky, waits as planned
        self.assertAlmostEqual(next(i for i, v in enumerate(heard) if abs(v) > 2000) / 8000, 0.5, delta=0.02)
        good = self.show / "good"
        shutil.copytree(out, good)

        def broken(name, *args):
            """What the checks say once `name` has been made again with these ffmpeg arguments."""
            shutil.copytree(good, out, dirs_exist_ok=True)
            run("-i", good / name, *args, out / name)
            return " / ".join(gamefiles.faults(out, tongues, self.show))
        sound, copied = gamefiles.SOUND, ["-c:v", "copy"]
        self.assertIn("narration_en.ogg is 4.00 s long; the picture is 6.00 s",
                      broken("narration_en.ogg", "-t", "4", *sound))
        self.assertIn("narration_hi.ogg doesn't have the line of s02 in its place",
                      broken("narration_hi.ogg", "-af", "adelay=50:all=1,atrim=0:6", *sound))  # a twentieth late
        self.assertIn("with narration_hi.ogg it peaks at", broken("narration_hi.ogg", "-af", "volume=20dB", *sound))
        self.assertIn("with narration_en.ogg its loudness is",
                      broken("narration_en.ogg", "-af", "volume=-20dB", *sound))
        self.assertIn("the picture's own sound ends at 5.50 s, not 6.00 s",
                      broken("picture.ogv", "-af", "atrim=0:5.5", *copied, *sound))
        self.assertIn("the picture's own sound has the line of s02 in it (en)", broken(
            "picture.ogv", "-i", good / "narration_en.ogg", "-filter_complex", "[0:a][1:a]amix=normalize=0[a]",
            "-map", "0:v", "-map", "[a]", *copied, *sound))
        self.assertIn("the picture has 120 frames, not 144", broken("picture.ogv", "-t", "5", *gamefiles.VIDEO, *sound))
        self.assertIn("Godot can't play the picture: it is mjpeg", broken(
            "picture.ogv", "-c:v", "mjpeg", "-pix_fmt", "yuvj420p", "-c:a", "flac", "-f", "matroska"))


if __name__ == "__main__":
    unittest.main()
