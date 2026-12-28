"""The animatic is the last look before the money goes: it has to be of the approved pictures, at the plan's times, and heard."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import animatic  # noqa: E402
import assemble  # noqa: E402
import images  # noqa: E402
import shots  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402


class Animatic(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)
        self.out = self.ep / "animatic.mp4"

    def plan(self, change):
        plan = staged.fresh()[0]
        change(plan)
        staged.write(self.ep, episode=plan)

    def with_sound(self, plan):
        staged.run("-f", "lavfi", "-i", "sine=f=220:d=1", self.show / "bed.wav")
        plan["beds"] = [{"file": "bed.wav"}]
        plan["shots"][1]["sounds"] = [{"file": "thud.wav", "at": 0}]
        plan["shots"][2]["narration"], plan["beats"][3]["hear"]["line"] = {"en": "It goes."}, "It goes."

    def test_an_animatic_plays_the_plan_and_opens_the_gate_to_the_takes(self):
        self.plan(self.with_sound)
        staged.picked(self.show, self.ep)
        for name in ("beats", "layout", "roughcut", "keyframes"):
            stage.approve(self.show, self.ep, name, "Fine.", staged.rough(self.show, self.ep) if name == "roughcut" else None)
        wrong, later = animatic.make(self.show, self.ep, "en", self.out)
        self.assertEqual(wrong, [])
        self.assertEqual(later, ["s02: no sound file yet: thud.wav", "s03: its line isn't recorded yet, so it is written in the picture",
                                 "no music yet"])
        self.assertAlmostEqual(assemble.seconds_of(self.out), 4, delta=0.1)
        self.assertEqual(animatic.problems(self.show, self.ep, self.out), [])
        stage.approve(self.show, self.ep, "animatic", "It reads.", self.out)
        self.assertEqual(stage.where(self.show, self.ep)["approved"]["animatic"]["file"], "animatic.mp4")
        lines = shots.make(self.show, self.ep, "s01", transport=lambda body: self.fail("it was sent"))
        self.assertIn("4 s at 360p", lines[0])

        def longer(plan):
            self.with_sound(plan)
            plan["shots"][1]["seconds"] = 1.6
        self.plan(longer)
        self.assertEqual(animatic.problems(self.show, self.ep, self.out), ["it was made before s02 changed: make it again"])
        with self.assertRaises(images.Refused) as e:
            shots.make(self.show, self.ep, "s01")
        self.assertIn("the animatic changed after it was approved", str(e.exception))

    def test_the_light_turns_in_it_as_in_the_film(self):
        plan, _ = staged.dusk(self.show, self.ep)
        staged.picked(self.show, self.ep, plan=plan)
        for rough in (False, True):
            self.assertEqual(animatic.make(self.show, self.ep, "en", self.out, rough=rough)[0], [])
            blue = [staged.colour_at(self.out, (0.9, 0.1), at)[2] for at in (0.1, 0.45, 1.2, 1.45)]
            self.assertAlmostEqual(blue[0], blue[1], delta=4)  # as it is painted, and then half of the blue goes
            for now in blue[2:]:
                self.assertAlmostEqual(now, blue[0] / 2, delta=6)
        animatic.make(self.show, self.ep, "en", self.out)
        self.assertFalse([line for line in animatic.problems(self.show, self.ep, self.out) if "changed" in line])
        staged.look(self.show / staged.LOOK, 1, 0.9, 0.7)
        self.assertIn("it was made before s01 changed: make it again", animatic.problems(self.show, self.ep, self.out))

    def test_a_rough_one_is_only_a_preview(self):
        wrong, later = animatic.make(self.show, self.ep, "en", self.out, rough=True)
        self.assertEqual(wrong, [])
        self.assertIn("nothing to hear yet: put temporary sounds in the plan before it is judged", later)
        found = animatic.problems(self.show, self.ep, self.out)
        self.assertIn("it was made from rough frames: make it from the picked keyframes", found)
        self.assertIn("there is nothing to hear in it: a story is judged with its sound, even a temporary one", found)

    def test_a_picture_that_is_missing_stops_it(self):
        with self.assertRaises(images.Refused) as e:
            animatic.make(self.show, self.ep, "en", self.out)
        self.assertIn("no picked still yet for s01 start, s01 end", str(e.exception))

    def test_a_film_that_is_no_animatic_is_refused(self):
        self.out.write_bytes(b"x")
        self.assertEqual(animatic.problems(self.show, self.ep, self.out),
                         ["animatic.mp4 has no animatic.mp4.json beside it: make it with tools/animatic.py"])

    def test_a_picture_changed_since_makes_it_old(self):
        plan = staged.fresh()[0]
        staged.picked(self.show, self.ep)
        before = animatic.made_of(self.show, self.ep, plan, images.load_takes(self.ep))
        (self.ep / "stills" / "s02_try1.jpg").write_bytes(b"another picture")
        after = animatic.made_of(self.show, self.ep, plan, images.load_takes(self.ep))
        self.assertEqual([a[0] for a, b in zip(before, after) if a != b], ["s02"])
        self.assertEqual(json.loads(json.dumps(before)), before)  # as it is read back from its file

    def test_a_long_line_is_broken_over_several(self):
        lines = animatic.wrapped("one two three four five six", 10)
        self.assertEqual(lines, ["one two", "three four", "five six"])
        self.assertEqual(animatic.wrapped(""), [])


if __name__ == "__main__":
    unittest.main()
