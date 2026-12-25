"""Nothing is made from words alone: what goes with every picture and every clip is checked here, without sending anything."""

import base64
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import cards  # noqa: E402
import images  # noqa: E402
import keyframes  # noqa: E402
import shots  # noqa: E402
import staged  # noqa: E402

PICTURE = {"modelVersion": "test-1", "candidates": [{"content": {"parts": [
    {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(b"a picture").decode()}}]}}]}
CLIP = {"id": "i1", "model": "test-1", "steps": [{"type": "model_output", "content": [
    {"type": "video", "mime_type": "video/mp4", "data": base64.b64encode(b"a clip").decode()}]}]}


class Case(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)

    def reach(self, stage):
        """Approve everything before a stage, without its checks: they have tests of their own."""
        import stage as stages
        entry = {"at": stage, "approved": {}}
        for s in stages.STAGES[:stages.STAGES.index(stage)]:
            entry["approved"][s] = {"on": "2026-01-05", "said": "Fine.", "seal": stages.seal(self.show, self.ep, s)}
        stages.write(self.show, self.ep, entry)

    def pick(self, *names):
        """Pick some keyframes only."""
        staged.picked(self.show, self.ep)
        with images.locked(self.ep) as takes:
            for kind, end in (("stills", ""), ("ends", "_end")):
                takes["picks"][kind] = {k: v for k, v in takes["picks"][kind].items() if k + end in names}

    def request(self, name):
        prompt, pictures = keyframes.request(self.show, self.ep, name)
        return prompt, [p.relative_to(self.show).as_posix() for p in pictures]

    def refuses(self, words, what, *args, **kw):
        with self.assertRaises(images.Refused) as e:
            what(*args, **kw)
        self.assertIn(words, str(e.exception))


class Requests(Case):
    def test_a_start_still_is_made_from_the_layout_and_the_sheets(self):
        prompt, pictures = self.request("s01")
        self.assertEqual(pictures, ["episodes/01/layout/s01_start.jpg", "cast/hero.png", "cast/giant.png", "cast/faces/giant_angry.png",
                                    "cast/child.png"])  # the hero's face is too small to see, the giant's isn't
        for words in ("The first attached picture is a rough layout", "The giant comes through the gate, and the small blue boy sees it.",
                      "morning sun, low, from the right", "The state of things: door open.", "the stick in his belt",
                      "The giant: angry, with exactly the face of picture 4.", "picture 3 is the sheet of the giant",
                      "In the picture: the small blue boy, the giant and the child, and nobody else.", staged.STYLE):
            self.assertIn(words, prompt)
        self.assertNotIn("the hero", prompt)  # a name can make a model draw somebody else

    def test_an_end_still_starts_from_the_shots_own_start(self):
        self.refuses("s01_end: pick the shot's start still first", self.request, "s01_end")
        self.pick("s01")
        prompt, pictures = self.request("s01_end")
        self.assertEqual(pictures[:2], ["episodes/01/layout/s01_end.jpg", "episodes/01/stills/s01_try1.jpg"])
        self.assertIn("picture 2 is how this shot starts, a moment earlier", prompt)

    def test_a_start_still_takes_after_the_end_of_the_shot_before(self):
        self.pick("s01", "s01_end")
        prompt, pictures = self.request("s02")
        self.assertEqual(pictures[1], "episodes/01/stills/s01_end_try1.jpg")
        self.assertIn("picture 2 is the same moment seen from another side", prompt)

    def test_whoever_is_hidden_is_said_to_be_out_of_the_picture(self):
        self.pick("s02")
        prompt, pictures = self.request("s02_end")
        self.assertIn("Out of sight, so not in the picture at all: the child (inside the house).", prompt)
        self.assertNotIn("cast/child.png", pictures)

    def test_a_view_nobody_has_a_picture_of_gets_the_place_as_it_is(self):
        plan = staged.fresh()[0]
        plan["shots"][0].update(camera="low", still_prompt="Dust hangs in the air.", still_refs=["cast/door.png"])
        staged.write(self.ep, episode=plan)
        prompt, pictures = self.request("s01")
        self.assertEqual(pictures[-2:], ["cast/door.png", "cast/yard.jpg"])
        self.assertIn("is the real place", prompt)
        self.assertIn("Dust hangs in the air.", prompt)

    def test_a_picture_that_comes_again_is_not_made_again(self):
        plan = staged.fresh()[0]
        plan["shots"][1]["camera"] = "main"
        staged.write(self.ep, episode=plan)
        self.refuses("s02 is the picture s01_end: the shot goes on from it", self.request, "s02")
        self.refuses("the plan has no keyframe 's09'", self.request, "s09")

    def test_a_picture_without_its_rough_frame_is_not_asked_for(self):
        (self.ep / "layout" / "s01_start.jpg").unlink()
        self.refuses("s01: its rough frame isn't drawn yet", self.request, "s01")


class OnTheApiRoute(Case):
    def test_a_keyframe_is_made_and_logged_under_its_own_name(self):
        self.pick("s01")
        self.reach("keyframes")
        sent = []
        images.make("still", self.show, self.ep, "s01_end", go=True, transport=lambda model, body: sent.append(body) or PICTURE)
        parts = sent[0]["contents"][0]["parts"]
        self.assertEqual(base64.b64decode(parts[0]["inlineData"]["data"]), (self.ep / "layout" / "s01_end.jpg").read_bytes())
        call = images.load_takes(self.ep)["calls"][-1]
        self.assertEqual((call["id"], call["file"], call["version"]), ("s01_end", "episodes/01/stills/s01_end_try1.png", "test-1"))

    def test_a_fix_changes_the_picked_end_still(self):
        self.pick("s01", "s01_end")
        self.reach("keyframes")
        lines = images.fix(self.show, self.ep, "s01_end", "Take the bracelet off.")
        self.assertIn("stills/s01_end_try1.jpg", lines[1])

    def make(self, sid, **kw):
        self.sent = []
        return shots.make(self.show, self.ep, sid, transport=lambda body: self.sent.append(body) or CLIP, **kw)

    def test_a_clip_runs_between_its_two_stills_a_second_longer_at_both_ends(self):
        staged.picked(self.show, self.ep)
        self.reach("motion")
        lines = self.make("s01", go=True)
        self.assertIn("4 s at 360p", lines[0])
        data = json.dumps(self.sent[0])
        for name in ("s01_try1.jpg", "s01_end_try1.jpg"):
            self.assertIn(base64.b64encode((self.ep / "stills" / name).read_bytes()).decode(), data)
        for words in ("It starts: The giant comes through the gate, and the small blue boy sees it. It ends: The child is in the doorway.",
                      "the small blue boy goes from calm to scared", "For about the first second", "over about a second before the end",
                      "natural motion blur", "feet step and grip the ground and never slide", "The camera doesn't move."):
            self.assertIn(words, data)

    def test_no_clip_is_made_without_its_end_still(self):
        self.pick("s01")
        self.reach("motion")
        self.refuses("s01: no approved still for s01_end", self.make, "s01", go=True)
        self.assertEqual(self.sent, [])
        self.pick()
        self.reach("motion")
        self.refuses("s01: no approved still for s01 and s01_end", self.make, "s01", go=True)

    def test_a_camera_that_moves_is_told_how(self):
        plan = staged.fresh()[0]
        plan["shots"][0]["camera_move"] = "pushes in slowly"
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        self.reach("motion")
        self.assertIn("The camera pushes in slowly.", "\n".join(self.make("s01")))


class OnTheHandRoute(Case):
    def cards(self, kind):
        return {"keyframes": cards.keyframe_cards, "motion": cards.motion_cards}[kind](self.show, self.ep, staged.fresh()[0])

    def test_a_card_has_what_the_api_would_get(self):
        self.pick("s01")
        self.reach("keyframes")
        text = self.cards("keyframes")
        prompt, pictures = self.request("s01_end")
        self.assertIn(f"**Attach, in this order:** {', '.join(pictures)}\n\n> {prompt}", text)
        self.assertIn("Save as `s01_end_try1.png`.", text)
        self.assertNotIn("Save as `s01_try1.png`.", text)  # that one is picked
        self.assertIn("Not yet:\n\n- s02_end: pick the shot's start still first", text)

    def test_cards_wait_for_their_gate_too(self):
        self.refuses("the keyframes stage comes after beats", self.cards, "keyframes")
        self.refuses("the motion stage comes after beats", self.cards, "motion")
        self.assertEqual(cards.main(["cards.py", str(self.ep / "episode.json")]), 1)  # and the old cards are no way round

    def test_a_motion_card_names_both_stills(self):
        staged.picked(self.show, self.ep)
        self.reach("motion")
        text = self.cards("motion")
        self.assertIn("**First frame:** episodes/01/stills/s02_try1.jpg\n\n**Last frame:** episodes/01/stills/s02_end_try1.jpg", text)
        self.assertIn("4 s. Two to four takes.", text)


if __name__ == "__main__":
    unittest.main()
