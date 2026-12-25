"""The voice step: what it must refuse, and the line that runs past its shot."""

import base64
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import budget  # noqa: E402
import images  # noqa: E402
import voices  # noqa: E402

budget.PRICES = ROOT / "tests" / "prices.json"  # fixed, so refreshing a price can't change what these show


def reply(seconds, tokens=100):
    pcm = b"\0\0" * int(24000 * seconds)
    return {"usage": {"output_tokens_by_modality": [{"modality": "audio", "tokens": tokens}]},
            "steps": [{"type": "model_output", "content": [
                {"type": "audio", "mime_type": "audio/l16", "data": base64.b64encode(pcm).decode()}]}]}


class Voices(unittest.TestCase):
    def setUp(self):
        self.show = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.show)
        self.ep = self.show / "episodes" / "01"
        self.ep.mkdir(parents=True)
        example = ROOT / "examples" / "thirsty-crow"
        self.plan = json.loads((example / "episode.json").read_text())
        self.plan["narrator"]["cast"] = "teller"
        self.plan["pronounce"] = {"crow": "kroh", "Ganga": "GUN-gaa"}
        self.prod = json.loads((example / "production.json").read_text())
        self.save()
        (self.show / "cast.json").write_text(json.dumps({"cast": [
            {"id": "teller", "voice": "warm and slow", "voices": {"en": "Kore"}},
            {"id": "crow", "voice": "croaky"}]}))
        self.sent = []

    def save(self):
        (self.ep / "episode.json").write_text(json.dumps(self.plan))
        (self.show / "production.json").write_text(json.dumps(self.prod))

    def make(self, ids="s01", lang="en", voice=None, go=True, seconds=3):
        def transport(body):
            self.sent.append(body)
            return reply(seconds)
        return voices.make(self.show, self.ep, ids, lang, voice=voice, go=go, transport=transport)[-1]

    def refuses(self, text, **kw):
        with self.assertRaises(images.Refused) as e:
            self.make(**kw)
        self.assertIn(text, str(e.exception))
        self.assertEqual(self.sent, [])

    def test_a_line_is_saved_in_its_voice_at_its_real_cost(self):
        self.assertIn("3 s of 6 s: fits", self.make())
        self.assertTrue((self.ep / "audio" / "en" / "s01_take1.wav").read_bytes().startswith(b"RIFF"))
        call = images.load_takes(self.ep)["calls"][0]
        self.assertEqual((call["voice"], call["cost"], call["status"]), ("Kore", 0.0009, "ok"))
        self.assertEqual(call["words"], self.plan["shots"][0]["narration"]["en"])
        part = self.sent[0]["input"][0]
        self.assertEqual(part["text"], self.plan["shots"][0]["narration"]["en"])  # only words are spoken
        self.assertIn("crow = kroh", part["annotations"][0]["style"])
        self.assertNotIn("Ganga", part["annotations"][0]["style"])

    def test_a_line_that_runs_past_its_shot_is_reported(self):
        self.assertIn("TOO LONG by 1.5 s", self.make(seconds=7.5))

    def test_quiet_after_the_last_word_does_not_count(self):
        def wav(seconds, quiet):
            out = voices.io.BytesIO()
            with voices.wave.open(out, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(b"\x00\x20\x00\xe0" * int(12000 * seconds) + b"\x10\x00" * int(24000 * quiet))
            return out.getvalue()
        self.assertAlmostEqual(voices.length(wav(2, 0.5)), 2, places=2)
        self.assertAlmostEqual(voices.length(wav(2, 0)), 2, places=2)

    def test_a_sample_is_kept_apart_from_the_takes(self):
        self.assertIn("of 13 s: fits", self.make("s01+s02", voice="Leda"))
        self.assertTrue((self.ep / "audio" / "samples" / "teller_en_Leda_take1.wav").exists())

    def test_no_voice_chosen_refuses(self):
        self.refuses("no voice chosen in 'hi'", lang="hi")

    def test_two_speakers_in_one_recording_refuse(self):
        self.plan["shots"][1]["speaker"] = "crow"
        self.save()
        self.refuses("more than one speaker", ids="s01+s02")

    def test_hand_route_refuses(self):
        self.prod["routes"]["narration"] = "hand"
        self.save()
        self.refuses("the route for 'narration' is 'hand'")

    def test_over_budget_refuses(self):
        self.prod["budget_per_episode"] = 0.005
        self.save()
        self.refuses("over budget")

    def test_a_shot_can_have_its_own_delivery_or_a_sound_without_words(self):
        shot = self.plan["shots"][0]
        shot["delivery"] = "Whispered"
        self.plan["shots"][1].pop("narration")
        self.plan["shots"][1]["wordless"] = "<chuckle>"
        self.save()
        self.make()
        self.make("s02")
        self.assertIn("Whispered.", self.sent[0]["input"][0]["annotations"][0]["style"])
        self.assertEqual(self.sent[1]["input"][0]["text"], "<chuckle>")
        self.assertNotIn("Whispered", self.sent[1]["input"][0]["annotations"][0]["style"])

    def test_a_language_can_have_its_own_delivery(self):
        self.plan["shots"][0]["delivery"] = {"hi": "Quick and light."}
        self.save()
        self.assertEqual(voices.directions(self.plan, ["s01"], "hi"), ["Quick and light"])
        self.assertEqual(voices.directions(self.plan, ["s01"], "en"), [])
        self.make()
        self.assertNotIn("Quick and light", self.sent[0]["input"][0]["annotations"][0]["style"])

    def test_a_silent_shot_refuses(self):
        self.plan["shots"][0].pop("narration")
        self.save()
        self.refuses("no line in 'en'")


if __name__ == "__main__":
    unittest.main()
