"""A rough cut shows only what the plan says: where everyone is at each moment, and which plans say too little, or show somebody twice."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import layout  # noqa: E402
import moves  # noqa: E402
import staged  # noqa: E402


class Case(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)
        self.plan, self.lay, _ = staged.fresh()
        self.shots = self.plan["shots"]
        self.cameras = self.lay["places"]["yard"]["cameras"]

    def way(self, n=0):
        return moves.Way(self.lay, self.plan, self.shots[n])

    def found(self, check=None):
        self.assertEqual(layout.misplaced(self.show, self.lay, self.plan, layout.images.cast_of(self.show)), [])
        said = moves.checks(self.show, self.lay, self.plan)
        return said[check] if check else [line for lines in said.values() for line in lines]

    def expect(self, check, *lines):
        self.assertEqual(self.found(check), list(lines))


class OnTheWay(Case):
    def test_a_course_goes_through_every_value_and_never_past_it(self):
        values, times = (0, 1, 1, 5), (0, 1, 2, 3)
        self.assertEqual([moves.course(values, times, t) for t in times], list(values))
        on = [moves.course(values, times, t / 50) for t in range(151)]
        self.assertTrue(all(a <= b + 1e-9 for a, b in zip(on, on[1:])))  # it never swings back
        self.assertEqual({round(moves.course(values, times, 1 + t / 10), 9) for t in range(11)}, {1})
        self.assertLess(moves.course((0, 1), (0, 1), 0.1, (True, True)), 0.05)  # it starts from rest
        self.assertEqual((moves.course((3,), (0,), 7), moves.course((2, 4), (1, 2), 0), moves.course((2, 4), (1, 2), 9)), (3, 2, 4))

    def test_everyone_goes_from_their_spot_in_one_beat_to_the_next(self):
        way = self.way()
        self.assertEqual(way.spot("giant", 0, 0)[:2], [2.6, 11])
        self.assertEqual(way.spot("giant", 1, 1.5)[:2], [-0.25, 10.4])
        x, y, _ = way.spot("giant", 0, 0.75)
        self.assertTrue(-0.25 < x < 2.6 and 10.4 < y < 11)
        self.assertEqual(way.spot("hero", 0, 0.75)[:2], [-2.4, 10])
        self.assertEqual([way.pose("giant", t)[0] for t in (0, 0.7, 0.8, 1.5)], ["stand", "stand", "bend", "bend"])

    def test_a_beat_holds_until_the_plan_says_it_goes_on(self):
        self.shots[0]["beat_times"] = [1, 1.4]
        way = self.way()
        self.assertEqual([way.spot("giant", 0, t)[0] for t in (0, 0.5, 1)], [2.6] * 3)
        self.assertEqual(way.spot("giant", 1, 1.45)[0], -0.25)
        self.assertEqual([way.nearest(t) for t in (0, 1.15, 1.25, 1.5)], [0, 0, 1, 1])

    def test_a_blow_is_quick(self):
        """A kick was seen from half-way on, and stood there for a second before it hit; and a flash came a second after the change it goes with."""
        for shape in ("impact", "flash"):
            self.plan["beats"][1]["effects"] = [{"what": "the hit", "shape": shape, "at": "hero"}]
            way = self.way()
            self.assertEqual([way.pose("giant", t)[0] for t in (0, 0.8, 1.25, 1.35, 1.5)], ["stand", "stand", "stand", "bend", "bend"])
            self.assertTrue(-0.25 < way.spot("giant", 0, 1.25)[0] < 1)  # but they are on their way to it all the time
        self.shots[0]["beat_times"] = [1, 1.3]
        self.assertEqual([self.way().nearest(t) for t in (0, 1.05, 1.16)], [0, 0, 1])  # and never before half-way

    def test_the_moment_at_which_a_beat_takes_over_belongs_to_it(self):
        """Worked out twice, it was 0.65 seconds in one place and a hair later in another. A light began at that moment, in a beat without it."""
        self.shots[0]["seconds"] = 4
        for a in range(0, 20):
            for b in range(a + 1, 40):
                self.shots[0]["beat_times"] = [a / 10, b / 10]
                way = self.way()
                self.assertEqual([way.nearest(t) for t in (way.turns[0] - 1e-6, way.turns[0])], [0, 1], (a, b))
                self.assertAlmostEqual(way.turns[0], (a + b) / 20)

    def test_a_shot_goes_through_all_its_beats(self):
        self.shots[0].update(beats=["b1", "b2", "b3"], does={})
        way = self.way()
        self.assertEqual([way.step(t) for t in (0, 0.375, 0.75, 1.5)], [(0, 0), (0, 0.5), (1, 0), (1, 1)])
        self.assertEqual(way.pose("hero", 1.4)[0], "crouch")

    def test_the_camera_goes_from_its_first_view_to_its_second(self):
        self.shots[0]["camera"] = ["main", "low"]
        way, (a, b) = self.way(), self.way().views
        self.assertTrue(way.moving())
        self.assertEqual((way.eye(0), way.eye(1.5)), (a, b))
        half = way.eye(0.75)
        self.assertTrue(b["lens"] < half["lens"] < a["lens"] and a["heading"] < half["heading"] < b["heading"])
        self.shots[0]["camera_times"] = [1, 1.5]
        self.assertEqual(self.way().eye(0.9), a)

    def test_a_camera_turns_the_short_way_round(self):
        first, last = (dict(self.way().views[0], heading=at) for at in (170, -170))
        self.assertAlmostEqual(moves.on_the_way(first, last, 0.5)["heading"], 180)

    def test_an_effect_goes_from_where_one_beat_has_it_to_where_the_next_does(self):
        for beat, at in ((self.plan["beats"][0], [-2, 10, 1]), (self.plan["beats"][1], [2, 10, 3])):
            beat["effects"] = [{"what": "a spark", "shape": "glow", "at": at, "size": 1, "colour": "#ffffff"}]
        self.assertEqual([[round(x, 6) for x in self.way().effects(self.show, t)[0]["at"]] for t in (0, 0.75, 1.5)],
                         [[-2, 10, 1], [0, 10, 2], [2, 10, 3]])


class Planned(Case):
    def test_a_plan_that_says_it_all_passes(self):
        self.assertEqual(self.found(), [])
        self.assertEqual(moves.main(["moves.py", str(self.show), str(self.ep)]), 0)

    def test_nobody_is_in_a_picture_twice_under_two_names(self):
        self.lay["people"]["hero"]["name"] = "the child"
        self.expect("twice", *(f"{sid}: the child is in the picture twice, as child and as hero" for sid in ("s01", "s02")))

    def test_nobody_stands_beside_a_drawing_they_are_in(self):
        self.lay["people"]["giant"]["poses"]["bend"]["has"] = ["hero"]
        self.expect("twice", *(f"s0{n}: the hero is in the picture twice: on their own, and in the giant's pose 'bend'" for n in (1, 2, 3)))

    def test_nobody_stands_in_a_place_that_was_painted_with_them_in_it(self):
        self.cameras["main"]["has"] = ["child"]
        self.expect("twice", *(f"{sid}: the child is in the picture twice: on their own, and in the picture of the place that the camera 'main' has"
                               for sid in ("s01", "s02")))  # the closer view of s02 is cut out of it

    def test_a_drawing_says_who_else_is_in_it(self):
        self.plan["beats"][0]["who"]["child"] = {"with": "hero", "face": "scared"}
        self.expect("twice", "b1: the child is in the hero's pose 'stand', and the layout doesn't say so: \"has\": [\"child\"]")

    def test_no_step_of_the_story_is_shown_twice(self):
        self.shots[1]["beats"] = ["b1", "b2"]
        self.assertIn("s02: shows what happens from b1 to b2 again, after s01: start it on b2, or say in 'again' why it is seen twice",
                      self.found("again"))
        self.shots[1]["again"] = "slowly, because the hand is what the story is about"
        self.expect("again")

    def test_nobody_does_the_same_thing_twice(self):
        self.shots[2]["does"]["giant"] = "Swings its hand, and misses!"
        self.expect("again", "s03: the giant does the same again as in s02: \"Swings its hand, and misses!\", or say in 'again' why it is seen twice")

    def test_in_a_fight_nobody_makes_the_same_move_twice(self):
        self.plan["beats"][2]["who"]["giant"]["pose"] = "stand"
        self.plan["beats"][3]["who"]["giant"]["pose"] = "bend"
        line = "s03: the giant goes from 'stand' to 'bend' again, as in s01: give this one other poses, or say in 'again' why it is seen twice"
        self.expect("again", line)
        del self.plan["fight"]
        self.expect("again")

    def test_nobody_changes_size_at_a_cut(self):
        self.shots[1]["poses"] = {"hero": "crouch"}
        self.expect("sizes", "s02: the hero's head is 1.2 m up as 'stand' before the cut, and 0.7 m as 'crouch' after it, at the same moment: "
                    "give one of the two poses its true 'tall' or 'foot'")
        for pose, at in (("stand", 0.13), ("crouch", 0)):
            self.lay["people"]["hero"]["poses"][pose]["points"] = {"face": [0.5, at]}
        self.assertIn("the hero's face is 1.0 m up as 'stand'", self.found("sizes")[0])
        self.lay["people"]["hero"]["poses"]["crouch"]["tall"] = 0.95
        self.expect("sizes")

    def test_a_new_size_after_a_gap_is_explained_in_it(self):
        self.shots[2].update(beats=["b4", "b4"], gap="The door has shut.")
        self.plan["beats"][3]["who"]["hero"]["grown"] = 2
        self.expect("sizes", "s03: the hero is 2.0 times as big after the join: say in its 'gap' how that came about")
        self.shots[2]["gap"] = "The hero has drunk from the well, and grown."
        self.expect("sizes")

    def test_everyone_in_a_picture_does_something(self):
        del self.shots[0]["does"]["child"], self.shots[2]["does"]
        self.expect("does", "s01: the child is in the picture with nothing to do: say what they do in 'does'",
                    "s03: the giant and the hero are in the picture with nothing to do: say what they do in 'does'")

    def test_only_to_watch_is_nothing(self):
        for text in ("watches", "stands there and watches", "just looks on", "Waits."):
            self.shots[0]["does"]["child"] = text
            self.assertIn(f"s01: the child only \"{text}\", and would stand there like a statue", self.found("does")[0])
        for text in ("watches, and bites its lip", "steps back"):
            self.shots[0]["does"]["child"] = text
            self.expect("does")

    def test_whoever_is_drawn_with_somebody_does_what_that_one_does(self):
        self.plan["beats"][0]["who"]["child"] = {"with": "hero", "face": "scared"}
        self.lay["people"]["hero"]["poses"]["stand"]["has"] = ["child"]
        self.plan["beats"][1]["who"]["child"] = {"hidden": "inside the house"}
        del self.shots[0]["does"]["child"], self.shots[1]["does"]["child"]
        self.expect("does")

    def test_a_camera_that_moves_says_what_it_reacts_to(self):
        self.shots[0]["camera"] = ["main", "low"]
        self.expect("camera", "s01: its camera moves, but nothing says what it reacts to: say so in 'reacts_to'")
        self.shots[0]["reacts_to"] = "the hand coming down"
        self.expect("camera")

    def test_a_move_that_is_only_in_words_cannot_be_seen(self):
        self.shots[0].update(camera_move="pushes in slowly", reacts_to="the hand coming down")
        self.expect("camera", "s01: its camera moves only in words (\"pushes in slowly\"), so nobody can see it yet: give it the two cameras that it "
                    "moves between")
        for words in ("shakes at every step", "stays where it is", "Holds"):  # the first one goes into a caption
            self.shots[0]["camera_move"] = words
            self.expect("camera")


if __name__ == "__main__":
    unittest.main()
