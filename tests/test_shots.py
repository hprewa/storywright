"""The video step costs the most, so each way it must refuse is planted here and must refuse."""

import base64
import json
import shutil
import subprocess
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

    def test_a_take_is_booked_at_what_its_reply_says_was_used(self):
        """What is sent and what the model thinks is billed too, and once that was five times the video itself."""
        self.make(answer={**reply(VIDEO), "usage": {"total_input_tokens": 2000, "total_thought_tokens": 60000, "total_output_tokens": 11000}})
        self.assertAlmostEqual(images.load_takes(self.ep)["calls"][0]["cost"], 0.003 + 0.54 + 0.132)
        shots.fix(self.show, self.ep, "s01", "Make it night.", go=True,
                  transport=lambda body: {**reply(VIDEO), "usage": {"total_output_tokens": 10000}})
        self.assertAlmostEqual(images.load_takes(self.ep)["calls"][1]["cost"], 0.12)

    def with_shot(self, **more):
        plan = json.loads((self.ep / "episode.json").read_text(encoding="utf-8"))
        plan["shots"][0].update(more)
        self.write("episodes/01/episode.json", plan)
        self.write("cast.json", {"cast": [{"id": "crow", "name": "Crow", "sheet": "cast/crow.png", "look": "black"}]})
        (self.show / "cast").mkdir()
        (self.show / "cast" / "crow.png").write_bytes(b"sheet")

    def sent_files(self):
        return [(part["type"], base64.b64decode(part["data"])) for part in self.sent[0]["input"] if "data" in part]

    def test_a_lone_still_is_sent_as_the_first_frame(self):
        self.make()
        self.assertEqual(self.sent_files(), [("image", b"still")])
        self.assertEqual(self.sent[0]["generation_config"], {"video_config": {"task": "image_to_video"}})

    def test_the_characters_sheets_go_with_the_still(self):
        self.with_shot(video_refs=["crow"])
        self.make()
        self.assertEqual(self.sent_files(), [("image", b"still"), ("image", b"sheet")])
        self.assertNotIn("generation_config", self.sent[0])  # that task takes one picture only
        text = self.sent[0]["input"][-1]["text"]
        self.assertIn("first attached picture as the exact first frame", text)
        self.assertIn("never show a sheet", text)

    def test_a_last_frame_goes_right_after_the_first(self):
        self.with_shot(video_refs=["crow"])
        with images.locked(self.ep) as takes:
            takes["picks"]["ends"] = {"s01": "episodes/01/stills/s01_end.png"}
        self.refuses("the last frame is missing")
        (self.ep / "stills" / "s01_end.png").write_bytes(b"end")
        self.make()
        self.assertEqual(self.sent_files(), [("image", b"still"), ("image", b"end"), ("image", b"sheet")])
        self.assertNotIn("generation_config", self.sent[0])  # that task takes one picture only
        text = self.sent[0]["input"][-1]["text"]
        self.assertIn("first attached picture as the exact first frame and the second as the exact last frame", text)
        self.assertIn("The other pictures are the characters' sheets", text)
        self.assertEqual(images.load_takes(self.ep)["calls"][0]["end"], "episodes/01/stills/s01_end.png")

    def test_a_filmed_move_goes_with_the_still(self):
        self.with_shot(move={"who": "the crow", "do": "Flap twice."})
        self.make()  # nobody has filmed it yet: the shot can still be made from its words
        self.assertEqual(self.sent_files(), [("image", b"still")])
        self.sent.clear()
        with images.locked(self.ep) as takes:
            takes["picks"]["moves"] = {"s01": "episodes/01/moves/s01.mp4"}
        self.refuses("the filmed move is missing")
        (self.ep / "moves").mkdir()
        (self.ep / "moves" / "s01.mp4").write_bytes(b"move")
        self.make()
        self.assertEqual(self.sent_files(), [("image", b"still"), ("video", b"move")])
        self.assertIn("The crow moves exactly like the person in the attached video", self.sent[0]["input"][-1]["text"])
        self.assertEqual([c.get("move") for c in images.load_takes(self.ep)["calls"]],
                         [None, "episodes/01/moves/s01.mp4"])

    def test_a_take_can_be_longer_than_its_shot(self):
        self.with_shot(film_seconds=7)
        self.make()
        self.assertEqual(self.sent[0]["response_format"]["duration"], "7s")
        self.assertAlmostEqual(images.load_takes(self.ep)["calls"][0]["cost"], 7 * 0.023)

    def fix(self, change="Take off the hat.", go=True, final=False):
        def transport(body):
            self.sent.append(body)
            return reply(VIDEO)
        return shots.fix(self.show, self.ep, "s01", change, go=go, final=final, transport=transport)

    def test_a_fix_changes_one_thing_in_a_take(self):
        self.make(final=True)
        self.sent.clear()
        self.fix(go=False)
        self.assertEqual(self.sent, [])
        self.fix()
        self.assertEqual(self.sent_files(), [("video", CLIP)])
        self.assertEqual(self.sent[0]["input"][-1]["text"], "Take off the hat. Keep everything else the same.")
        self.assertEqual(self.sent[0]["response_format"], {"type": "video", "resolution": "1080p", "aspect_ratio": "16:9"})
        call = images.load_takes(self.ep)["calls"][-1]
        self.assertEqual([call[k] for k in ("file", "from", "change", "seconds", "resolution", "cost")],
                         ["episodes/01/takes/s01_take2.mp4", "episodes/01/takes/s01_take1.mp4", "Take off the hat.",
                          6, "1080p", 0.624])

    def test_a_rehearsal_is_made_again_at_the_final_resolution(self):
        self.make()
        for final, resolution, cost in ((False, "360p", 6 * 0.023), (True, "1080p", 0.624)):
            self.fix(final=final)
            call = images.load_takes(self.ep)["calls"][-1]
            self.assertEqual((self.sent[-1]["response_format"]["resolution"], call["resolution"]), (resolution, resolution))
            self.assertAlmostEqual(call["cost"], cost)

    def test_a_fix_starts_from_the_picked_take_or_the_newest(self):
        with self.assertRaisesRegex(images.Refused, "no take of s01"):
            self.fix()
        self.make()
        self.make()
        self.fix()
        self.assertTrue(images.load_takes(self.ep)["calls"][-1]["from"].endswith("s01_take2.mp4"))
        with images.locked(self.ep) as takes:
            takes["picks"]["shots"] = {"s01": "episodes/01/takes/s01_take1.mp4"}
        self.fix()
        self.assertTrue(images.load_takes(self.ep)["calls"][-1]["from"].endswith("s01_take1.mp4"))

    def test_a_fix_can_start_from_a_take_that_was_mended_in_code(self):
        """It is in no log, so how long it is and how big comes from the file: here 6.4 seconds, of which every one that was begun costs."""
        name = "episodes/01/takes/s01_take1_dusty.mp4"
        with images.locked(self.ep) as takes:
            takes["picks"]["shots"] = {"s01": name}
        self.assertRaisesRegex(images.Refused, "no take of s01", self.fix)  # neither filmed yet, nor there
        self.make()
        self.assertRaisesRegex(images.Refused, "no take of s01.*s01_take1_dusty", self.fix)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=tan:s=640x360:r=25:d=6.4", str(self.show / name)], check=True)
        for final, resolution in ((False, "360p"), (True, "1080p")):
            self.sent.clear()
            self.fix(final=final)
            call = images.load_takes(self.ep)["calls"][-1]
            self.assertEqual((call["from"], call["seconds"], call["resolution"]), (name, 7, resolution))
            self.assertEqual(self.sent_files(), [("video", (self.show / name).read_bytes())])
        self.assertAlmostEqual(call["cost"], 7 * 0.104)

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
