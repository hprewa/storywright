"""The beats hold a story together across its cuts, so each way they can come apart is planted here and must be found."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import beats  # noqa: E402
import episode  # noqa: E402
import staged  # noqa: E402


class PlantedFaults(unittest.TestCase):
    def found(self, change=lambda plan: None):
        plan, _, _ = staged.fresh()
        change(plan)
        return beats.problems(plan)

    def expect(self, change, words):
        found = self.found(change)
        self.assertTrue(any(words in line for line in found), f"no message with {words!r}: {found}")

    def beat(self, n, words, **more):
        self.expect(lambda plan: plan["beats"][n].update(more), words)

    def shot(self, n, words, **more):
        self.expect(lambda plan: plan["shots"][n].update(more), words)

    def test_a_plan_that_holds_together_has_no_faults(self):
        self.assertEqual(self.found(), [])
        self.assertEqual(episode.problems(staged.fresh()[0]), [])  # and it needs no prompts of its own

    def test_the_plan_check_reads_the_beats_too(self):
        plan, _, _ = staged.fresh()
        plan["beats"][1].pop("light")
        self.assertIn("b2: needs 'light'", episode.problems(plan))

    def test_each_beat_says_who_is_where_and_what_they_show(self):
        self.beat(0, "b1: needs 'what'", what="")
        self.beat(0, "b1: 'ghost' is not in the cast", who=staged.who(ghost="by the door, right, stand, calm"))
        for key in ("at", "faces", "face"):
            self.expect(lambda plan: plan["beats"][0]["who"]["hero"].pop(key), f"b1: hero needs '{key}'")
        self.expect(lambda plan: plan["beats"].append(dict(plan["beats"][0])), "b1: two beats have this id")

    def test_nobody_smiles_in_front_of_the_threat(self):
        """A hero who grins at the start of an attack, or while the monster is behind his back, has not noticed the story."""
        plan = staged.fresh()[0]
        plan["beats"][1]["who"]["hero"]["face"] = "quiet smile"
        self.assertEqual(episode.problems(plan), ["b2: hero has the face 'quiet smile' while giant is there: nobody smiles in danger. If "
                                                  "it is meant, say so in \"why\""])
        plan["beats"][1]["who"]["hero"]["why"] = "he dares it to come closer"
        self.assertEqual(episode.problems(plan), [])
        plan["beats"][3]["who"].update(giant={"hidden": "back over the hill", "shown": "b3"})
        plan["beats"][3]["who"]["hero"]["face"] = "proud grin"
        del plan["beats"][3]["effects"]
        self.assertEqual(episode.problems(plan), [])  # it is over, so he may
        plan["beats"][0]["who"]["giant"]["face"] = "grinning"
        self.assertEqual(episode.problems(plan), [])  # and a monster always may

    def test_nobody_vanishes(self):
        self.expect(lambda plan: plan["beats"][2]["who"].pop("child"), "b3: child was there in b2 and is gone")
        for hidden, words in (({"hidden": "inside the house"}, "child is hidden, so say where"),
                              ({"hidden": "", "shown": "b2"}, "child is hidden, so say where"),
                              ({"hidden": "inside the house", "shown": "b4"}, "b4, which should show them going there, isn't earlier")):
            self.expect(lambda plan: plan["beats"][2]["who"].update(child=hidden), words)
        self.expect(lambda plan: [b["who"].update(child={"hidden": "inside", "shown": "b1"}) for b in plan["beats"][:2]]
                    and plan["beats"][2]["who"].update(child={"hidden": "inside", "shown": "b2"}), "b2 doesn't show them going there")

    def test_a_shot_starts_where_the_last_one_ended(self):
        words = "s02: starts on b3, but the shot before ended on b2"
        self.shot(1, words, beats=["b3"])
        for cover in ({"gap": "The child gets inside and shuts the door."}, {"transition": "flash"}):
            found = self.found(lambda plan: plan["shots"][1].update(beats=["b3"], **cover))
            self.assertEqual(found, [])

    def test_a_prop_or_a_door_changes_only_where_it_can_be_seen(self):
        self.shot(1, "s02: door goes from open to shut at the cut, where nobody sees it happen", beats=["b3"])

        def stick(plan):
            plan["beats"][2]["who"]["hero"]["props"] = {"stick": "in his hand"}
            plan["shots"][1]["beats"] = ["b3"]
        self.expect(stick, "s02: hero's stick goes from in his belt to in his hand at the cut")

    def test_a_contact_is_on_a_picture(self):
        def unseen(plan):
            plan["beats"], plan["shots"] = plan["beats"][:2], plan["shots"][:1]
            plan["shots"][0]["no_end"] = "the ending doesn't matter"
        self.expect(unseen, "b2: giant.hand and hero touch here, so its shot needs an end still")
        self.beat(0, "b1: ghost.hand touches someone, but the beat doesn't say where ghost.hand is", contact=[["ghost.hand", "hero"]])
        self.assertEqual(self.found(lambda plan: plan["beats"][3].update(contact=[["the light", "giant"]])), [])  # an effect may touch too

    def test_a_move_the_model_cannot_do_is_acted_or_split(self):
        for word in ("a somersault", "back-flips", "tumbles", "they grapple"):
            self.shot(1, "which the model can't do convincingly", picture=f"Closer: {word}.")
        self.assertEqual(self.found(lambda plan: plan["shots"][1].update(picture="He somersaults.", split="a flash hides the turn")), [])
        self.assertEqual(self.found(lambda plan: plan["shots"][1].update(picture="He somersaults.", move={"who": "the boy", "do": "jump"})), [])

    def test_the_sound_that_comes_with_a_take_is_not_used(self):
        self.shot(0, "s01: uses its take's own sound", ambience=0.5)

    def test_every_shot_names_its_beats_and_its_camera(self):
        self.shot(0, "s01: needs its beats and a camera", camera="")
        self.shot(0, "s01: needs its beats and a camera; there is no beat b9", beats=["b1", "b9"])
        self.shot(0, "s01: its last beat, b1, comes before its first, b2", beats=["b2", "b1"])
        self.shot(2, "b4: no shot starts or ends on it", beats=["b3"])


class Pictures(unittest.TestCase):
    """Which stills a plan needs, and which contacts are heard."""

    def test_every_shot_has_a_start_and_an_end(self):
        frames = beats.frames(staged.fresh()[0])
        self.assertEqual([(f["shot"], f["which"], f["beat"]) for f in frames],
                         [("s01", "start", "b1"), ("s01", "end", "b2"), ("s02", "start", "b2"), ("s02", "end", "b3"),
                          ("s03", "start", "b3"), ("s03", "end", "b4")])
        self.assertEqual([f["same"] for f in frames], [None] * 6)

    def test_a_shot_that_goes_straight_on_has_the_last_picture_again(self):
        plan, _, _ = staged.fresh()
        plan["shots"][1]["camera"] = "main"
        self.assertEqual([f["same"] for f in beats.frames(plan)], [None, None, ("s01", "end"), None, ("s02", "end"), None])
        plan["shots"][1]["transition"] = "flash"  # after a flash it is a picture of its own
        self.assertIsNone(beats.frames(plan)[2]["same"])

    def test_a_shot_whose_ending_does_not_matter_has_one_picture(self):
        plan, _, _ = staged.fresh()
        plan["shots"][2]["no_end"] = "it fades to the title"
        self.assertEqual([f["which"] for f in beats.frames(plan)][-1], "start")

    def test_a_close_up_may_use_another_drawing_at_each_end(self):
        shot = {"poses": {"giant": ["grin", "gape"], "hero": "small"}}
        self.assertEqual((beats.poses(shot, 0), beats.poses(shot, -1)), ({"giant": "grin", "hero": "small"}, {"giant": "gape", "hero": "small"}))

    def test_a_contact_nobody_hears_is_found(self):
        plan, _, _ = staged.fresh()
        self.assertIn("b2: giant.hand and hero touch at 1.5 s, and no effect is heard there", beats.silent(plan)[0])
        for shot, at, heard in ((0, 1.3, True), (1, 0.2, True), (0, 0.5, False), (1, 0.9, False)):
            plan, _, _ = staged.fresh()
            plan["shots"][shot]["sounds"] = [{"file": "thud.wav", "at": at}]
            self.assertEqual(not beats.silent(plan), heard, (shot, at))


if __name__ == "__main__":
    unittest.main()
