"""The image step spends money, so each way it must refuse is planted here and must refuse."""

import base64
import io
import json
import shutil
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import images  # noqa: E402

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

    def test_a_second_try_keeps_the_first(self):
        self.make("sheet", "crow")
        self.make("sheet", "crow")
        self.assertTrue((self.show / "cast" / "crow_try1.png").exists())
        self.assertTrue((self.show / "cast" / "crow_try2.png").exists())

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
