"""The image step spends money, so each way it must refuse is planted here and must refuse."""

import base64
import io
import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import budget  # noqa: E402
import cards  # noqa: E402
import images  # noqa: E402

budget.PRICES = ROOT / "tests" / "prices.json"  # fixed, so refreshing a price can't change what these show

PIXELS = b"not really a picture"


def reply(*parts, **more):
    return {"modelVersion": "test-1", "candidates": [{"content": {"parts": list(parts)}, **more}]}


GOOD = reply({"inlineData": {"mimeType": "image/png", "data": base64.b64encode(PIXELS).decode()}})


class Images(unittest.TestCase):
    def setUp(self):
        self.show = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.show)
        self.ep = self.show / "episodes" / "01"
        self.ep.mkdir(parents=True)
        example = ROOT / "examples" / "thirsty-crow"
        shutil.copy(example / "episode.json", self.ep)
        prod = json.loads((example / "production.json").read_text())
        prod["routes"].update(cast="api", stills="api")
        prod["sheet_refs"] = ["style/ref.png"]
        self.write_prod(prod)
        (self.show / "cast.json").write_text(json.dumps({"cast": [
            {"id": "crow", "name": "Crow", "sheet": "cast/crow.png", "look": "a small crow"}]}))
        for name in ("style/ref.png", "cast/crow.png"):
            (self.show / name).parent.mkdir(exist_ok=True)
            (self.show / name).write_bytes(b"ref")
        self.sent = []

    def write_prod(self, prod):
        self.prod = prod
        (self.show / "production.json").write_text(json.dumps(prod))

    def make(self, kind="still", who="s01", go=True, answer=GOOD):
        def transport(model, body):
            self.sent.append((model, body))
            if isinstance(answer, Exception):
                raise answer
            return answer
        return images.make(kind, self.show, self.ep, who, go=go, transport=transport)

    def refuses(self, text, **kw):
        with self.assertRaises(images.Refused) as e:
            self.make(**kw)
        self.assertIn(text, str(e.exception))

    def calls(self):
        return images.load_takes(self.ep)["calls"]

    def test_still_is_saved_and_recorded(self):
        self.make()
        self.assertEqual((self.ep / "stills" / "s01_try1.png").read_bytes(), PIXELS)
        call = self.calls()[0]
        self.assertEqual((call["status"], call["version"], call["file"]),
                         ("ok", "test-1", "episodes/01/stills/s01_try1.png"))
        self.assertGreater(call["cost"], 0)
        body = self.sent[0][1]
        self.assertEqual(len(body["contents"][0]["parts"]), 2)  # the crow's sheet, then the prompt
        self.assertEqual(body["generationConfig"]["imageConfig"], {"aspectRatio": "16:9", "imageSize": "2K"})

    def test_a_sheet_is_wide_in_an_upright_episode_too(self):
        plan = json.loads((self.ep / "episode.json").read_text())
        plan.setdefault("settings", {})["aspect"] = "9:16"
        (self.ep / "episode.json").write_text(json.dumps(plan))
        self.make()
        self.make("sheet", "crow")
        cast = json.loads((self.show / "cast.json").read_text())
        cast["cast"][0]["sheet_aspect"] = "9:16"
        (self.show / "cast.json").write_text(json.dumps(cast))
        self.make("sheet", "crow")
        self.assertEqual([body["generationConfig"]["imageConfig"]["aspectRatio"] for _, body in self.sent], ["9:16", "16:9", "9:16"])

    def test_the_cost_is_what_the_reply_says_was_used(self):
        used = {"promptTokenCount": 1500, "thoughtsTokenCount": 1000,
                "candidatesTokensDetails": [{"modality": "IMAGE", "tokenCount": 1120}, {"modality": "TEXT", "tokenCount": 100}]}
        self.make(answer={**GOOD, "usageMetadata": used})
        self.assertAlmostEqual(self.calls()[0]["cost"], (1500 * 2 + 1100 * 12 + 1120 * 120) / 1e6)

    def test_a_second_try_keeps_the_first(self):
        self.make("sheet", "crow")
        self.make("sheet", "crow")
        self.assertTrue((self.show / "cast" / "crow_try1.png").exists())
        self.assertTrue((self.show / "cast" / "crow_try2.png").exists())

    def test_a_fix_changes_one_thing_in_the_newest_still(self):
        self.make(answer=reply({"inlineData": {"mimeType": "image/png", "data": base64.b64encode(b"first").decode()}}))
        images.fix(self.show, self.ep, "s01", "Give the crow a red beak.", go=True,
                   transport=lambda model, body: self.sent.append((model, body)) or GOOD)
        parts = self.sent[1][1]["contents"][0]["parts"]
        self.assertEqual([base64.b64decode(p["inlineData"]["data"]) for p in parts[:-1]], [b"first"])
        self.assertIn("Give the crow a red beak.", parts[-1]["text"])
        self.assertIn("Keep everything else", parts[-1]["text"])
        self.assertEqual((self.ep / "stills" / "s01_try2.png").read_bytes(), PIXELS)
        call = self.calls()[1]
        self.assertEqual((call["from"], call["change"]),
                         ("episodes/01/stills/s01_try1.png", "Give the crow a red beak."))

    def test_a_fix_attaches_only_the_sheets_it_is_given(self):
        self.make()
        lines = images.fix(self.show, self.ep, "s01", "Give the crow a red beak.", using=["crow"])
        self.assertTrue(lines[1].endswith("s01_try1.png, " + str(self.show / "cast" / "crow.png")), lines[1])
        with self.assertRaises(images.Refused):
            images.fix(self.show, self.ep, "s01", "Give the crow a red beak.", using=["fox"])

    def test_a_fix_starts_from_the_picked_still(self):
        self.make()
        self.make()
        with images.locked(self.ep) as takes:
            takes["picks"] = {"stills": {"s01": "episodes/01/stills/s01_try1.png"}}
        lines = images.fix(self.show, self.ep, "s01", "Give the crow a red beak.")
        self.assertIn("s01_try1.png", lines[1])

    def test_a_fix_can_start_from_a_frame_of_a_take(self):
        (self.ep / "takes").mkdir()
        (self.ep / "takes" / "frame.png").write_bytes(b"frame")
        more = dict(start="episodes/01/takes/frame.png", go=True,
                    transport=lambda model, body: self.sent.append((model, body)) or GOOD)
        images.fix(self.show, self.ep, "s01", "Give the crow a red beak.", **more)
        first = self.sent[0][1]["contents"][0]["parts"][0]
        self.assertEqual(base64.b64decode(first["inlineData"]["data"]), b"frame")
        self.assertEqual(self.calls()[0]["from"], "episodes/01/takes/frame.png")
        with self.assertRaises(images.Refused) as e:
            images.fix(self.show, self.ep, "s01", "Give the crow a red beak.", **{**more, "start": "gone.png"})
        self.assertIn("missing attachment", str(e.exception))
        self.assertEqual(len(self.sent), 1)

    def test_a_fix_needs_a_still_and_something_to_change(self):
        for change, why in (("Give the crow a red beak.", "no still"), ("  ", "what to change")):
            with self.assertRaises(images.Refused) as e:
                images.fix(self.show, self.ep, "s01", change)
            self.assertIn(why, str(e.exception))
        self.assertEqual(self.calls(), [])

    def test_without_go_nothing_is_sent(self):
        self.make(go=False)
        self.assertEqual((self.sent, self.calls()), ([], []))

    def test_hand_route_refuses(self):
        self.prod["routes"]["stills"] = "hand"
        self.write_prod(self.prod)
        self.refuses("the route for 'stills' is 'hand'")
        self.assertEqual(self.sent, [])

    def test_over_budget_refuses_on_what_was_already_spent(self):
        self.prod["budget_per_episode"] = 0.2
        self.write_prod(self.prod)
        self.make()
        self.refuses("over budget")
        self.assertEqual(len(self.sent), 1)

    def test_runs_at_once_keep_every_record_and_the_budget(self):
        self.prod["budget_per_episode"] = 0.6  # room for four images at $0.134
        self.write_prod(self.prod)
        gate = threading.Barrier(4, timeout=5)

        def transport(model, body):
            gate.wait()  # all four are in flight together
            return GOOD

        def run(_):
            try:
                images.make("still", self.show, self.ep, "s01", go=True, transport=transport)
                return "made"
            except images.Refused as e:
                return str(e)
        with ThreadPoolExecutor(6) as pool:
            got = list(pool.map(run, range(6)))
        self.assertEqual(got.count("made"), 4)
        self.assertEqual(sum("over budget" in g for g in got), 2)
        self.assertEqual(sorted(c["try"] for c in self.calls()), [1, 2, 3, 4])
        self.assertTrue(all(c["status"] == "ok" for c in self.calls()))

    def test_a_sheet_can_set_its_pose(self):
        cast = json.loads((self.show / "cast.json").read_text())
        cast["cast"][0].update(pose="perched", sheet_note="A younger one.")
        (self.show / "cast.json").write_text(json.dumps(cast))
        self.make("sheet", "crow")
        prompt = self.sent[0][1]["contents"][0]["parts"][-1]["text"]
        self.assertIn("perched", prompt)
        self.assertIn("A younger one.", prompt)
        self.assertNotIn("do not draw the attached", prompt)

    def test_a_sheet_can_carry_its_own_prompt_and_pictures(self):
        cast = json.loads((self.show / "cast.json").read_text())
        cast["cast"].append({"id": "crow_clay", "name": "Crow", "sheet": "cast/crow_clay.png", "look": "the crow",
                             "sheet_prompt": "The attached crow, modelled in clay.", "sheet_refs": ["cast/crow.png"]})
        (self.show / "cast.json").write_text(json.dumps(cast))
        (self.show / "cast" / "crow.png").write_bytes(b"the crow")
        self.make("sheet", "crow_clay")
        picture, words = self.sent[0][1]["contents"][0]["parts"]
        self.assertEqual(words["text"], "The attached crow, modelled in clay.")
        self.assertEqual(base64.b64decode(picture["inlineData"]["data"]), b"the crow")  # not the show-wide one

    def test_a_still_can_follow_an_earlier_one(self):
        plan = json.loads((self.ep / "episode.json").read_text())
        plan["shots"][1]["still_refs"] = ["episodes/01/stills/s01_try1.png"]
        (self.ep / "episode.json").write_text(json.dumps(plan))
        self.refuses("missing attachment", who="s02")
        self.make()
        self.make(who="s02")
        self.assertEqual(len(self.sent[-1][1]["contents"][0]["parts"]), 3)
        self.assertIn("s01_try1.png", cards.cards(plan))

    def test_missing_sheet_refuses(self):
        (self.show / "cast" / "crow.png").unlink()
        self.refuses("missing attachment")
        self.assertEqual(self.sent, [])

    def test_edit_shot_has_no_still(self):
        self.refuses("not a shot that needs a still", who="s05")

    def test_api_error_costs_nothing(self):
        err = urllib.error.HTTPError("u", 429, "no", {}, io.BytesIO(b"quota"))
        self.refuses("HTTP 429: quota", answer=err)
        self.assertEqual(self.calls()[0]["cost"], 0)

    def test_a_broken_connection_counts_at_full_price(self):
        self.refuses("full price", answer=TimeoutError("timed out"))
        self.assertGreater(self.calls()[0]["cost"], 0)

    def test_no_image_says_why(self):
        self.refuses("SAFETY", answer=reply({"text": "sorry"}, finishReason="SAFETY"))

    def test_a_draft_image_is_not_taken_for_the_final(self):
        draft = {"thought": True, "inlineData": {"mimeType": "image/png", "data": "AAAA"}}
        self.make(answer=reply(draft, *GOOD["candidates"][0]["content"]["parts"]))
        self.assertEqual((self.ep / "stills" / "s01_try1.png").read_bytes(), PIXELS)


if __name__ == "__main__":
    unittest.main()
