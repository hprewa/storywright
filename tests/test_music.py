"""The music step: its timing follows the plan, and what it must refuse."""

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
import music  # noqa: E402

budget.PRICES = ROOT / "tests" / "prices.json"  # fixed, so refreshing a price can't change what these show

REPLY = {"steps": [{"type": "model_output", "content": [
    {"type": "text", "text": "[Intro]"},
    {"type": "audio", "mime_type": "audio/mpeg", "data": base64.b64encode(b"song").decode()}]}]}


class Music(unittest.TestCase):
    def setUp(self):
        self.show = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.show)
        self.ep = self.show / "episodes" / "01"
        self.ep.mkdir(parents=True)
        example = ROOT / "examples" / "thirsty-crow"
        self.plan = json.loads((example / "episode.json").read_text())
        self.plan["music"] = "Soft flute. From {s02} a drum."
        self.prod = json.loads((example / "production.json").read_text())
        self.prod["routes"]["music"] = "api"
        self.sent = []

    def make(self, go=True, reply=REPLY):
        (self.ep / "episode.json").write_text(json.dumps(self.plan))
        (self.show / "production.json").write_text(json.dumps(self.prod))

        def transport(body):
            self.sent.append(body)
            return reply
        return music.make(self.show, self.ep, go=go, transport=transport)

    def refuses(self, text):
        with self.assertRaises(images.Refused) as e:
            self.make()
        self.assertIn(text, str(e.exception))
        self.assertEqual(self.sent, [])

    def test_a_track_is_saved_with_the_plan_timing(self):
        self.make()
        self.assertEqual((self.ep / "audio" / "music_take1.mp3").read_bytes(), b"song")
        self.assertIn(f"From 0:{self.plan['shots'][0]['seconds']:02d} a drum", self.sent[0]["input"])
        self.assertIn("no singing", self.sent[0]["input"])
        self.assertEqual(images.load_takes(self.ep)["calls"][0]["cost"], 0.1)

    def test_nothing_is_sent_without_go(self):
        self.assertIn("not made", self.make(go=False)[-1])
        self.assertEqual(self.sent, [])

    def test_no_description_refuses(self):
        del self.plan["music"]
        self.refuses("no music description")

    def test_a_shot_not_in_the_plan_refuses(self):
        self.plan["music"] = "From {s99} a drum."
        self.refuses("not in the plan: s99")

    def test_hand_route_refuses(self):
        self.prod["routes"]["music"] = "hand"
        self.refuses("the route for 'music' is 'hand'")

    def test_over_budget_refuses(self):
        self.prod["budget_per_episode"] = 0.05
        self.refuses("over budget")

    def test_a_reply_without_music_refuses(self):
        with self.assertRaises(images.Refused) as e:
            self.make(reply={"status": "blocked", "steps": []})
        self.assertIn("sent no music", str(e.exception))


if __name__ == "__main__":
    unittest.main()
