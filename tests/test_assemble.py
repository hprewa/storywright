"""The edit step: it refuses a cut with something missing, and its checks catch a bad master."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import assemble  # noqa: E402
import images  # noqa: E402

STYLE = "cartoon, no text, no dialogue"


def run(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


class Assemble(unittest.TestCase):
    def setUp(self):
        self.show = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.show)
        self.plan = {"show": "T", "episode": 1, "title": "T", "target_seconds": 5, "style": STYLE,
                     "cast": [{"id": "sky", "sheet": "none"}], "shots": [
                         {"id": "s01", "seconds": 2, "picture": "a", "still_prompt": "a", "video_prompt": "a",
                          "narration": {"en": "one two"}, "speaker": "sky"},
                         {"id": "s02", "seconds": 2, "picture": "b", "still_prompt": "b", "video_prompt": "b"},
                         {"id": "s03", "seconds": 1, "picture": "card", "made_in": "edit", "card": "HI"}]}
        self.takes = {"picks": {"shots": {"s01": "a.mp4", "s02": "b.mp4"}, "voices": {"en": {"s01": "v.wav"}}},
                      "calls": []}
        for name in ("a.mp4", "b.mp4"):
            (self.show / name).write_bytes(b"x")
        self.voice("v.wav", 1.0)
        self.cast = {"sky": {"id": "sky", "effect": "sky"}}

    def voice(self, name, seconds):
        with wave.open(str(self.show / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(b"\x00\x20\x00\xe0" * int(12000 * seconds))

    def cuts(self, **kw):
        return assemble.cutting_list(self.show, self.plan, self.takes, self.cast, "en", **kw)

    def refuses(self, text, **kw):
        with self.assertRaises(images.Refused) as e:
            self.cuts(**kw)
        self.assertIn(text, str(e.exception))

    def test_shots_and_lines_are_placed_in_order(self):
        cuts = self.cuts()
        self.assertEqual([c["start"] for c in cuts], [0, 2, 4])
        self.assertEqual((cuts[0]["voice_at"], cuts[0]["effect"], cuts[2]["card"]), (0.35, "sky", "HI"))

    def test_a_line_and_a_title_can_be_timed_by_hand(self):
        self.plan["shots"][0]["voice_at"] = 0.8
        self.assertEqual(self.cuts()[0]["voice_at"], 0.8)
        self.plan["shots"][0]["voice_at"] = 1.7  # too late for a one-second line in two seconds
        self.assertEqual(self.cuts()[0]["voice_at"], 1.0)
        self.assertIn("fade=t=out:st=0.30", assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1])
        self.plan["shots"][2]["card_at"] = 0.4
        title = next(x for x in assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1].split(";")
                     if x.endswith("[vs03]"))
        self.assertIn("fade=t=in:st=0.4", title)
        self.assertNotIn("t=out", title)  # it stays to the last frame

    def test_a_missing_take_refuses(self):
        del self.takes["picks"]["shots"]["s02"]
        self.refuses("s02: no picked take")

    def test_a_take_still_to_come_shows_as_a_card_only_in_a_review(self):
        del self.takes["picks"]["shots"]["s02"]
        self.assertEqual(self.cuts(review=True)[1]["card"], "s02 to come")
        self.refuses("s02: no picked take")
        (self.show / "still.jpg").write_bytes(b"x")
        self.takes["calls"] = [{"step": "stills", "id": "s02", "status": "ok", "file": "still.jpg"}]
        self.assertEqual(self.cuts(review=True)[1]["still"], "still.jpg")

    def test_a_card_can_carry_on_the_sound_of_a_shot(self):
        self.plan["shots"][2]["sound_from"] = "s01"
        self.assertEqual(self.cuts()[2]["sound"], "a.mp4")
        self.plan["shots"][2]["sound_from"] = "s09"
        self.refuses("no picked take for the sound of 's09'")

    def test_a_shot_that_continues_the_last_has_no_dip_in_its_sound(self):
        self.plan["shots"][1]["continues"] = True
        f = assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1]
        first, second = (next(x for x in f.split(";") if x.endswith(f"[as0{n}]")) for n in (1, 2))
        self.assertIn("afade=t=in", first)
        self.assertNotIn("afade=t=out", first)
        self.assertNotIn("afade=t=in", second)

    def test_an_unpicked_voice_refuses_but_can_be_reviewed(self):
        self.takes["picks"]["voices"] = {}
        self.voice("long.wav", 3)
        self.takes["calls"] = [{"step": "narration", "id": "s01_en", "status": "ok", "file": f}
                               for f in ("v.wav", "long.wav")]
        self.refuses("s01: no picked voice")
        self.assertEqual(self.cuts(review=True)[0]["voice"], "v.wav")  # the newest one is too long

    def test_a_recording_of_old_words_is_never_used(self):
        self.takes["calls"] = [{"step": "narration", "id": "s01_en", "status": "ok", "file": "v.wav",
                                "words": "one two"}]
        self.cuts()
        self.takes["calls"][0]["words"] = "an older line"
        self.refuses("s01: its picked voice says other words than the plan")
        self.takes["picks"]["voices"] = {}
        self.refuses("s01: no picked voice", review=True)

    def test_the_scene_drops_only_under_a_voice_from_the_sky(self):
        self.assertIn("[low9]", assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1])
        self.cast["sky"].pop("effect")
        self.assertNotIn("[low9]", assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1])

    def test_a_line_past_its_shot_refuses(self):
        self.voice("v.wav", 2.5)
        self.refuses("runs 0.5 s past the shot")

    def test_levels_set_in_the_plan_reach_the_mix(self):
        self.plan["shots"][0]["voice_volume"] = 1.7
        self.plan["shots"][2]["music_volume"] = 2.2
        f = assemble.graph(self.cuts(), self.show, "m.mp3", length_of=lambda p: 2)[1]
        self.assertIn("volume=1.7,adelay=350|350", f)
        self.assertIn("volume='0.35*(1+(2.2-1)*clip((t-4.0)*2", f)

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_whole_cut_passes_and_a_bad_one_is_caught(self):
        for name, seconds in (("a.mp4", 2), ("b.mp4", 1)):  # b is short: its last frame has to hold
            run("-f", "lavfi", "-i", f"testsrc=s=320x180:r=24:d={seconds}", "-f", "lavfi", "-i",
                f"sine=f=300:d={seconds}", "-shortest", "-pix_fmt", "yuv420p", str(self.show / name))
        (self.show / "cast.json").write_text(json.dumps({"cast": list(self.cast.values())}))
        ep = self.show / "ep"
        ep.mkdir()
        (ep / "episode.json").write_text(json.dumps(self.plan))

        def make():
            (ep / "takes.json").write_text(json.dumps(self.takes))
            return assemble.make(self.show, ep, "en", ep / "out.mp4")[1]
        self.plan["shots"][2].update(sound_from="s01", card_at=0.3)
        (ep / "episode.json").write_text(json.dumps(self.plan))
        self.assertEqual(make(), ["the picture is frozen at 3.0 s"])
        self.takes["picks"]["trims"] = {"s02": {"from": 0, "to": 1}}  # slowed to fill the shot
        self.assertEqual(make(), [])
        cuts = self.cuts()
        quiet = self.show / "quiet.mp4"
        run("-i", str(ep / "out.mp4"), "-af", "volume=-12dB", "-t", "3", str(quiet))
        wrong = " / ".join(assemble.faults(quiet, cuts))
        self.assertIn("3.0 s long; the plan says 5 s", wrong)
        self.assertIn("loudness", wrong)
        loud = self.show / "loud.mp4"
        run("-i", str(ep / "out.mp4"), "-af", "volume=20dB", str(loud))
        self.assertIn("it peaks at", " / ".join(assemble.faults(loud, cuts)))
        black = self.show / "black.mp4"
        run("-f", "lavfi", "-i", "color=black:s=320x180:r=24:d=5", "-i", str(ep / "out.mp4"), "-map", "0:v",
            "-map", "1:a", "-pix_fmt", "yuv420p", str(black))
        self.assertIn("the picture is black at 0.0 s", assemble.faults(black, cuts))


if __name__ == "__main__":
    unittest.main()
