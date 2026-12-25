"""A size that jumps, someone who vanishes or turns up: each is planted in pictures and clips drawn here, and must be found."""

import shutil
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import images  # noqa: E402
import scale  # noqa: E402
import staged  # noqa: E402
import view  # noqa: E402

BLUE = {"hue": [200, 230], "saturation": [0.4, 1], "value": [0.3, 1]}


class Colours(unittest.TestCase):
    def test_a_key_is_a_range_of_colours(self):
        self.assertTrue(scale.within((0.2, 0.45, 0.8), [BLUE]))
        self.assertFalse(scale.within((0.8, 0.45, 0.2), [BLUE]))
        self.assertFalse(scale.within((0.7, 0.75, 0.8), [BLUE]))  # too pale
        red = {"hue": [350, 372], "saturation": [0.5, 1]}  # through 360, where red begins again
        self.assertTrue(scale.within((1, 0.1, 0.1), [red]) and scale.within((1, 0.0, 0.1), [red]))
        self.assertFalse(scale.within((1, 0.8, 0.1), [red]))

    def test_the_two_measures_must_agree_before_a_size_is_wrong(self):
        whole = {"tall": 0.4, "root": 0.2}
        self.assertAlmostEqual(scale.times({"tall": 0.2, "root": 0.2}, whole), 1)  # a crouch
        self.assertAlmostEqual(scale.times({"tall": 0.4, "root": 0.12}, whole), 1)  # seen from the side
        self.assertAlmostEqual(scale.times({"tall": 0.6, "root": 0.32}, whole), 1.5)


class Case(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)

    def expect(self, found, words):
        self.assertTrue(any(words in line for line in found), f"no message with {words!r}: {found}")
        return found


class Stills(Case):
    def test_pictures_that_keep_to_the_layout_pass(self):
        staged.picked(self.show, self.ep)
        self.assertEqual(scale.seen(self.show, self.ep), ([], []))

    def test_each_fault_is_found_in_its_own_picture(self):
        def spoil(name, plan, lay):
            who = {b["id"]: b["who"] for b in plan["beats"]}
            if name == "s01":
                lay["people"]["hero"]["tall"] *= 1.3
            elif name == "s01_end":
                del who["b2"]["child"]
            elif name == "s02_end":
                who["b3"]["child"] = who["b2"]["child"]
            elif name == "s03":
                lay["places"]["yard"]["spots"]["by the door"] = [-0.2, 10]
            return name in ("s01", "s01_end", "s02_end", "s03")
        staged.picked(self.show, self.ep, spoil)
        found = scale.stills(self.show, self.ep)
        for words in ("s01 start: the hero is 30% bigger than the size the lineup gives them there",
                      "s01 end: the child is not in the picture, and nothing says they are hidden",
                      "s02 end: the child shows, but b3 says they are hidden: inside the house",
                      "s03 start: the hero stands right of where the layout puts them"):
            self.expect(found, words)
        self.assertEqual(len(found), 4)

    def test_a_thing_of_the_same_colour_in_the_place_is_not_a_person(self):
        """A door as blue as the hero, and as big."""
        box = "drawbox=x=60:y=380:w=130:h=190:color=0x3f7fd8:t=fill"
        yard = self.show / "cast" / "yard.jpg"
        staged.run("-i", yard, "-vf", box, self.show / "cast" / "new.jpg")
        shutil.move(self.show / "cast" / "new.jpg", yard)
        staged.picked(self.show, self.ep, lambda *_: True)  # drawn anew, with the door in them
        self.assertEqual([line for line in scale.stills(self.show, self.ep) if "hero" in line], [])

    def test_whoever_cannot_be_measured_is_named(self):
        cast = [dict(c) for c in staged.CAST]
        del cast[1]["key"]
        staged.write(self.show, cast={"cast": cast})
        staged.picked(self.show, self.ep)
        self.expect(scale.stills(self.show, self.ep), "the child has no key colour in cast.json, so their size can't be checked")
        cast[1]["unkeyed"] = "a grey coat on a grey wall"
        staged.write(self.show, cast={"cast": cast})
        wrong, by_eye = scale.seen(self.show, self.ep)
        self.assertEqual(wrong, [])
        self.expect(by_eye, "the child can't be measured: a grey coat on a grey wall")

    def test_a_size_that_is_meant_is_not_a_fault(self):
        plan = staged.fresh()[0]
        plan["shots"][0]["size"] = "the light makes him grow"
        staged.write(self.ep, episode=plan)

        def bigger(name, _, lay):
            lay["people"]["hero"]["tall"] *= 1.5
            return name == "s01_end"
        staged.picked(self.show, self.ep, bigger)
        wrong, by_eye = scale.seen(self.show, self.ep)
        self.assertEqual(wrong, [])
        self.expect(by_eye, "s01: the sizes aren't checked: the light makes him grow")

    def test_a_picture_nobody_picked_yet_is_missing(self):
        self.expect(scale.stills(self.show, self.ep), "s01 start: no picked still yet")


PLANTED = {  # takes, each with one fault or none, of which 1.0 to 2.5 s is used
    "past": ("s01", {}),
    "inside": ("s02", {"child": "fade=t=out:st=1.8:d=0.1:alpha=1"}),
    "vanishes": ("s01", {"hero": "fade=t=out:st=2:d=0.05:alpha=1"}),
    "grows": ("s01", {"giant": "scale=w='iw*(1+0.4*gt(t,1.6))':h='ih*(1+0.4*gt(t,1.6))':eval=frame"})}


def measure(show, ep, name):
    sid, people = PLANTED[name]
    return scale.take(show, ep, sid, staged.film(show, ep, sid, name, seconds=3.4, people=people), (1, 2.5))


class Takes(Case):
    @classmethod
    def setUpClass(cls):
        cls.show, cls.ep = staged.show(cls)
        with ProcessPoolExecutor(4) as pool:
            cls.found = dict(zip(PLANTED, pool.map(measure, *zip(*((cls.show, cls.ep, name) for name in PLANTED)))))

    addCleanup = classmethod(lambda cls, *args: cls.addClassCleanup(*args))
    setUp = lambda self: None  # every test here looks at the same takes

    def test_someone_who_runs_past_in_front_of_him_makes_no_fault(self):
        self.assertEqual(self.found["past"], [])

    def test_someone_who_goes_where_the_beats_say_makes_no_fault(self):
        self.assertEqual(self.found["inside"], [])

    def test_someone_who_vanishes_is_found(self):
        self.expect(self.found["vanishes"], "s01: the hero disappears at 1.")

    def test_someone_who_grows_is_found(self):
        self.expect(self.found["grows"], "s01: the giant jumps in size at 0.")
        self.expect(self.found["grows"], "bigger than they should be from")

    def test_a_shot_that_is_not_there_is_refused(self):
        for sid, file in (("s09", None), ("s01", None), ("s01", "episodes/01/takes/gone.mp4")):
            with self.assertRaises(images.Refused):
                scale.take(self.show, self.ep, sid, file)


class Effects(Case):
    def test_a_beam_in_the_heros_colour_is_no_part_of_him(self):
        plan, lay, cast = staged.fresh()
        plan["beats"][0]["effects"] = [{"what": "the beam", "shape": "beam", "from": [-1.0, 10, 1], "to": "giant", "size": 1.4, "colour": "#3f7fd8"}]
        frame = staged.frame_of(plan, "s01")
        view.rough(self.show, lay, plan, frame, self.ep / "beam.jpg")
        file = (self.ep / "beam.jpg").relative_to(self.show)
        wrong, _ = scale.in_one(self.show, lay, plan, cast, frame, file)
        self.assertEqual(wrong, [])
        plan["beats"][0]["effects"] = []  # the same picture, but nobody said there is a beam
        wrong, _ = scale.in_one(self.show, lay, plan, cast, frame, file)
        self.expect(wrong, "s01 start: the hero stands right of where the layout puts them")


if __name__ == "__main__":
    unittest.main()
