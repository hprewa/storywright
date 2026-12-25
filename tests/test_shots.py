"""The video step costs the most, so each way it must refuse is planted here and must refuse."""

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
import shots  # noqa: E402

budget.PRICES = ROOT / "tests" / "prices.json"  # fixed, so refreshing a price can't change what these show

CLIP = b"not really a clip"
VIDEO = {"type": "video", "mime_type": "video/mp4", "data": base64.b64encode(CLIP).decode()}


def reply(*content):
    return {"id": "i1", "model": "test-1", "steps": [{"type": "thought"},
                                                    {"type": "model_output", "content": list(content)}]}


class Shots(unittest.TestCase):
    def setUp(self):
        self.show = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.show)
        self.ep = self.show / "episodes" / "01"
        (self.ep / "stills").mkdir(parents=True)
        example = ROOT / "examples" / "thirsty-crow"
        shutil.copy(example / "episode.json", self.ep)
        self.prod = json.loads((example / "production.json").read_text())
        self.prod["routes"]["shots"] = "api"
        self.write("production.json", self.prod)
        (self.ep / "stills" / "s01_try1.png").write_bytes(b"still")
        self.write("episodes/01/takes.json",
                   {"picks": {"stills": {"s01": "episodes/01/stills/s01_try1.png",
                                         "s02": "episodes/01/stills/gone.png"}}, "calls": []})
        self.sent = []

    def write(self, name, data):
        (self.show / name).write_text(json.dumps(data))

    def make(self, sid="s01", go=True, final=False, answer=None):
        def transport(body):
            self.sent.append(body)
            return answer or reply(VIDEO)
        return shots.make(self.show, self.ep, sid, final=final, go=go, transport=transport)

    def refuses(self, text, sent=0, **kw):
        with self.assertRaises(images.Refused) as e:
            self.make(**kw)
        self.assertIn(text, str(e.exception))
        self.assertEqual(len(self.sent), sent)

    def test_a_take_is_saved_and_recorded_at_its_price(self):
        self.make()
        self.make(final=True)
        self.assertEqual((self.ep / "takes" / "s01_take1.mp4").read_bytes(), CLIP)
        takes = images.load_takes(self.ep)
        self.assertEqual([(c["resolution"], c["cost"], c["file"]) for c in takes["calls"]],
                         [("360p", 0.138, "episodes/01/takes/s01_take1.mp4"),
                          ("1080p", 0.624, "episodes/01/takes/s01_take2.mp4")])
        self.assertIn("s01", takes["picks"]["stills"])  # the picks survive the log being written
        self.assertEqual(self.sent[0]["response_format"],
                         {"type": "video", "duration": "6s", "resolution": "360p", "aspect_ratio": "16:9"})

    def test_a_still_nobody_approved_refuses(self):
        self.refuses("no approved still", sid="s03")

    def test_a_missing_still_refuses(self):
        self.refuses("the approved still is missing", sid="s02")

    def test_hand_route_refuses(self):
        self.prod["routes"]["shots"] = "hand"
        self.write("production.json", self.prod)
        self.refuses("the route for 'shots' is 'hand'")

    def test_over_budget_refuses(self):
        self.prod["budget_per_episode"] = 0.5
        self.write("production.json", self.prod)
        self.refuses("over budget", final=True)
        self.make()  # the cheaper one still fits

    def test_edit_shot_refuses(self):
        self.refuses("not a shot made by the video model", sid="s05")

    def test_without_go_nothing_is_sent(self):
        self.make(go=False)
        self.assertEqual((self.sent, images.load_takes(self.ep)["calls"]), ([], []))

    def test_no_video_says_why_and_stays_on_the_bill(self):
        self.refuses("I can't make that", sent=1, answer=reply({"type": "text", "text": "I can't make that"}))
        self.assertGreater(images.load_takes(self.ep)["calls"][0]["cost"], 0)

    def test_a_video_at_a_strange_address_is_not_fetched(self):
        self.refuses("unexpected address", sent=1,
                     answer=reply({"type": "video", "uri": "https://example.com/x.mp4"}))


if __name__ == "__main__":
    unittest.main()
