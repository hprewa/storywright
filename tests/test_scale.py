"""A size that jumps, someone who vanishes or turns up: each is planted in pictures and clips drawn here, and must be found."""

import contextlib
import io
import shutil
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import images  # noqa: E402
import layout  # noqa: E402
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


class Sizes(unittest.TestCase):
    """What is measured on a plane of somebody's colour."""

    def plane(self, *boxes):
        out = bytearray(scale.WIDE * scale.HIGH)
        for x, y, wide, tall in boxes:
            for row in range(y, y + tall):
                out[row * scale.WIDE + x:row * scale.WIDE + x + wide] = b"\xff" * wide
        return bytes(out)

    def test_someone_cut_in_two_by_a_skirt_is_one_person(self):
        self.assertAlmostEqual(scale.sized(self.plane((600, 300, 80, 90), (600, 420, 80, 80)))["tall"], 200 / 720)

    def test_the_light_on_the_trunk_behind_them_makes_nobody_taller(self):
        """Streaks and specks of their colour stand over them, as high as the tree."""
        alone = scale.sized(self.plane((600, 400, 160, 200)))
        specks = [(620 + 30 * (k % 2), 100 + 40 * k, 9, 9) for k in range(6)]
        for more in ([(660, 60, 2, 345)], specks, [(660, 60, 2, 345), *specks]):
            found = scale.sized(self.plane((600, 400, 160, 200), *more))
            self.assertAlmostEqual(found["tall"], alone["tall"], 2, more)
            self.assertAlmostEqual(found["root"], alone["root"], 2, more)

    def test_whoever_is_only_a_line_is_still_measured(self):
        self.assertAlmostEqual(scale.sized(self.plane((600, 300, 2, 120)))["tall"], 120 / 720)


class Beside(unittest.TestCase):
    """Two who touch, a child and an ox: how many times too big the child is beside it. They are 1 and 3 metres tall."""
    OWN = {"child": {0: {"tall": 1, "root": 0.4}, 1: {"tall": 1, "root": 0.4}}, "ox": {0: {"tall": 3, "root": 2}, 1: {"tall": 3, "root": 2}}}

    def found(self, child, ox, far=(1,), own=OWN):
        now = {who: dict(zip(("tall", "root"), size)) for who, size in (("child", child), ("ox", ox))}
        return round(scale.beside(now, own, ("child", "ox"), far), 2)

    def test_a_camera_that_moves_in_makes_both_bigger_and_is_no_drift(self):
        for near in (0.1, 0.2, 0.4):
            self.assertEqual(self.found((near, 0.4 * near), (3 * near, 2 * near)), 1)

    def test_a_child_that_grows_to_match_the_ox_is(self):
        self.assertEqual(self.found((0.15, 0.06), (0.3, 0.2)), 1.5)
        self.assertEqual(self.found((0.1, 0.04), (0.2, 0.2 / 1.5)), 1.5)  # the same thing, if the ox shrinks

    def test_a_crouch_or_a_turn_is_none(self):
        self.assertEqual(self.found((0.05, 0.04), (0.3, 0.2)), 1)
        self.assertEqual(self.found((0.1, 0.04), (0.3, 0.12)), 1)
        self.assertEqual(self.found((0.05, 0.04), (0.3, 0.12)), 1)  # both at once: the heights say too small, the areas too big

    def test_whoever_lies_down_in_one_still_and_stands_in_the_other_fits_either(self):
        own = {**self.OWN, "child": {0: {"tall": 0.3, "root": 0.25}, 1: {"tall": 1, "root": 0.4}}}
        self.assertEqual(self.found((0.1, 0.04), (0.3, 0.2), own=own), 1)
        self.assertEqual(self.found((0.03, 0.025), (0.3, 0.2), own=own), 1)
        self.assertEqual(self.found((0.15, 0.06), (0.3, 0.2), own=own), 1.5)

    def test_whoever_is_nearer_on_the_map_may_be_bigger(self):
        """The head of a long ox touches the child, and its body is further away."""
        self.assertEqual(self.found((0.14, 0.056), (0.3, 0.2), far=(1, 1.4)), 1)
        self.assertEqual(self.found((0.21, 0.084), (0.3, 0.2), far=(1, 1.4)), 1.5)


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

    def test_nobody_with_a_colour_of_their_own_is_said_not_crashed_on(self):
        staged.picked(self.show, self.ep)
        staged.write(self.show, cast={"cast": [{k: v for k, v in c.items() if k != "key"} for c in staged.CAST]})
        self.expect(scale.stills(self.show, self.ep), "the hero has no key colour in cast.json")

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

    def test_a_colour_can_be_tried_for_one_episode(self):
        """The same coat has other things around it in another episode's places, so its colour there is another one."""
        def found(*more):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(scale.main(["scale.py", "measure", str(self.show), str(self.ep / "layout" / "s01_start.jpg"), *more]), 0)
            return {line.split(":")[0]: "tall" in line for line in out.getvalue().splitlines()}
        staged.write(self.ep, cast={"cast": [{"id": "child", "key": None, "unkeyed": "a wall as pink as the coat"},
                                             {"id": "hero", "key": {"hue": [100, 110]}}]})
        self.assertEqual(found(), {"hero": True, "child": True, "giant": True})
        self.assertEqual(found(str(self.ep)), {"hero": False, "giant": True})

    def test_whoever_turns_up_in_a_take_that_has_no_place_for_them_is_found(self):
        """The child is inside the house from the start of this shot to its end."""
        good = staged.film(self.show, self.ep, "s03", "without", seconds=3)
        self.assertEqual(scale.take(self.show, self.ep, "s03", good, [(1, 2)]), [])
        child = next(c for c in staged.CAST if c["id"] == "child")
        box = f"drawbox=x=300:y=150:w=60:h=110:color={self.colour_of(child)}:t=fill:enable='gt(t,1.4)'"
        bad = staged.film(self.show, self.ep, "s03", "with", seconds=3, clip=box)
        self.expect(scale.take(self.show, self.ep, "s03", bad, [(1, 2)]), "s03: the child turns up at 1.")

    def colour_of(self, one):
        """A colour out of the middle of somebody's key."""
        import colorsys
        hue, full, light = (sum(one["key"][k]) / 2 for k in ("hue", "saturation", "value"))
        return "0x" + "".join(f"{round(c * 255):02x}" for c in colorsys.hsv_to_rgb(hue / 360, full, light))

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


class Outlines(Case):
    """Light may change everyone's colours, but never where their outline runs in a still that keeps to its rough frame."""

    def painted(self, change, spoil=None):
        """The picked stills, with that of s02 changed by a filter. Returns what its colours say, and what the check says in the end."""
        staged.picked(self.show, self.ep, spoil)
        file, (plan, lay, cast) = self.ep / "stills" / "s02_try1.jpg", staged.fresh()
        staged.run("-i", file, "-vf", change, "-q:v", "2", self.ep / "lit.jpg")
        shutil.move(self.ep / "lit.jpg", file)
        by_colour = scale.in_one(self.show, lay, plan, cast, staged.frame_of(plan, "s02"), file.relative_to(self.show))
        return by_colour[0], [line for line in scale.stills(self.show, self.ep) if line.startswith("s02 start")]

    def test_light_that_changes_their_colours_is_no_fault(self):
        by_colour, found = self.painted("hue=h=70:s=0.8")
        self.expect(by_colour, "s02 start: the hero is not in the picture")
        self.assertEqual(found, [])

    def test_a_wrong_size_or_place_or_nobody_at_all_is_still_found_in_that_light(self):
        def moved(name, _, lay):
            lay["places"]["yard"]["spots"]["by the door"] = [-1.9, 10]
            return name == "s02"

        def bigger(name, _, lay):
            lay["people"]["hero"]["tall"] *= 1.2
            return name == "s02"

        def gone(name, plan, _):
            plan["beats"][1]["who"].pop("hero")
            return name == "s02"
        for spoil in (moved, bigger, gone):
            by_colour, found = self.painted("hue=h=70:s=0.8", spoil)
            self.assertEqual([line for line in found if "hero" in line], [line for line in by_colour if "hero" in line], spoil.__name__)
            self.expect(found, "the hero")

    def test_an_outline_fits_in_its_own_picture_only(self):
        plan, lay, _ = staged.fresh()
        frame, alone = staged.frame_of(plan, "s02"), self.ep / "alone.png"
        view.alone(self.show, lay, plan, frame, "hero", alone)
        points = scale.outline(alone)
        self.assertTrue(scale.fits(scale.drawn_lines(layout.picture(self.ep, frame)), points))
        self.assertFalse(scale.fits(scale.drawn_lines(layout.picture(self.ep, staged.frame_of(plan, "s01"))), points))
        self.assertFalse(scale.fits(scale.drawn_lines(self.show / "cast" / "yard.jpg"), points))
        staged.run("-f", "lavfi", "-i", "color=gray:s=1280x720,noise=alls=90:all_seed=7", "-frames:v", "1", self.ep / "noise.png")
        self.assertFalse(scale.fits(scale.drawn_lines(self.ep / "noise.png"), points))
        self.assertFalse(scale.fits(scale.drawn_lines(layout.picture(self.ep, frame)), points[:20]))

    def test_leaves_in_the_colour_of_someone_hidden_are_not_them(self):
        """A tree in the colour of the child's coat is made of specks, and a coat isn't."""
        staged.picked(self.show, self.ep)
        file, dots = self.ep / "stills" / "s02_end_try1.jpg", "lt(mod(X,W/160),W/320)*lt(mod(Y,W/160),W/320)*lt(X,W/4)*lt(Y,H/3)"
        staged.run("-i", file, "-vf", "format=gbrp,geq=" + ":".join(f"{c}='if({dots},{v},{c}(X,Y))'" for c, v in zip("rgb", (208, 79, 154))),
                   "-pix_fmt", "yuvj444p", "-q:v", "2", self.ep / "leaves.jpg")
        shutil.move(self.ep / "leaves.jpg", file)
        self.assertEqual([line for line in scale.stills(self.show, self.ep) if "s02 end" in line], [])
        coat = "drawbox=x=iw/5:y=ih/4:w=iw/24:h=ih/7:color=0xd04f9a:t=fill"
        staged.run("-i", file, "-vf", coat, "-q:v", "2", self.ep / "coat.jpg")
        shutil.move(self.ep / "coat.jpg", file)
        self.expect(scale.stills(self.show, self.ep), "s02 end: the child shows, but b3 says they are hidden: inside the house")

    def test_a_colour_that_somebody_else_in_the_picture_has_is_no_proof_of_someone_hidden(self):
        """The hero's eyes are as pink as the hidden child's coat, and fill a picture of his face. The child's green hat is still only theirs."""
        staged.picked(self.show, self.ep)
        pink, green = next(c["key"] for c in staged.CAST if c["id"] == "child"), {"hue": [110, 140], "saturation": [0.6, 1], "value": [0.4, 1]}
        staged.write(self.show, cast={"cast": [{**c, "key": [pink, green]} if c["id"] == "child" else c for c in staged.CAST]})
        box = "drawbox=x=iw/5:y=ih/4:w=iw/24:h=ih/7:color={}:t=fill"

        def paint(file, colour):
            staged.run("-i", file, "-vf", box.format(colour), "-q:v", "2", self.ep / ("box" + file.suffix))
            shutil.move(self.ep / ("box" + file.suffix), file)
        still, shows = self.ep / "stills" / "s02_end_try1.jpg", "s02 end: the child shows, but b3 says they are hidden: inside the house"
        paint(still, "0xd04f9a")
        self.expect(scale.stills(self.show, self.ep), shows)  # nobody else has pink yet
        paint(self.show / "cast" / "hero.png", "0xd04f9a")
        wrong, eye = scale.seen(self.show, self.ep)
        self.assertEqual([line for line in wrong if "s02 end" in line], [])
        self.expect(eye, "s02 end: a colour of the child shows, but the hero has it too")
        paint(still, "0x20a030")
        self.expect(scale.stills(self.show, self.ep), shows)


class Along(unittest.TestCase):
    """One person through a take, by the sizes that were measured: 1 is as big as they should be, None is not there."""

    def lines(self, sizes, start=1, end=1, hidden=False):
        looks = [size and {"tall": size, "root": size, "met": False} for size in [*sizes, start, end]]
        return scale.along(looks[:-2], *looks[-2:], hidden, "the child", "s01")

    def test_whoever_goes_inside_is_half_covered_on_the_way(self):
        """Behind the door frame they are smaller from look to look, and then they are gone. That is no jump in size."""
        going = [1, 1, 1, 0.8, 0.7, 0.6, 0.5, 0.2, None, None, None]
        self.assertEqual(self.lines(going, end=None, hidden=True), [])
        self.assertEqual(self.lines(going[::-1], start=None, hidden=True), [])  # and the same on the way out

    def test_a_speck_of_their_colour_is_not_them(self):
        """Once they are gone, the sun on someone else's sleeve can have their colour."""
        going = [1, 1, 1, 0.84, 0.25, 0.24, 0.25, 0.24, None, 0.2]
        self.assertEqual(self.lines(going, end=None, hidden=True), [])
        self.assertEqual(self.lines(going[::-1], start=None, hidden=True), [])

    def test_whoever_turns_small_and_stays_so_before_they_go_is_found(self):
        self.assertEqual(self.lines([1, 1, 1, 0.6, 0.6, 0.6, 0.6, None, None], end=None, hidden=True),
                         ["s01: the child jumps in size at 0.2 s", "s01: the child is 40% smaller than they should be from 0.2 s"])

    def test_a_jump_before_they_go_inside_is_still_found(self):
        self.assertEqual(self.lines([1, 1, 1.4, 1.4, 1, 1, 0.5, None, None], end=None, hidden=True),
                         ["s01: the child jumps in size at 0.2 s", "s01: the child jumps in size at 0.3 s"])

    def test_a_door_in_the_colour_of_someone_who_is_not_there_is_not_them(self):
        """Nobody by the layout, and the still has something in their colour too. Only what is much bigger than that is them after all."""
        look = lambda size: size and {"tall": size, "root": size, "solid": 0.9, "met": False}  # noqa: E731
        lines = lambda sizes, *stills: scale.turned_up([look(s) for s in sizes], [look(s) for s in stills], "the child", "s01", 2)  # noqa: E731
        self.assertEqual(lines([0.1, 0.12, 0.07, 0.1, 0.13], 0.1, None), [])
        self.assertEqual(lines([None, 0.02, 0.01, 0.02, 0.02], None, None), [])  # too small to be anybody
        self.assertEqual(lines([0.1, 0.1, 0.3, 0.3, 0.3, 0.3], 0.1, 0.1), ["s01: the child turns up at 2.2 s, and no beat shows them there"])
        self.assertEqual(lines([0.1, 0.3, 0.1, 0.1], 0.1, 0.1), [])  # a blink

    def test_whoever_shrinks_to_nothing_with_no_word_of_it_is_found(self):
        found = self.lines([1, 1, 1, 0.8, 0.7, 0.6, 0.5, 0.2, None, None, None], end=None)
        self.assertIn("s01: the child jumps in size at 0.2 s", found)
        self.assertIn("s01: the child disappears at 0.7 s, and no keyframe says they are hidden", found)


def grown(when, times=1.5):
    """A filter that makes somebody so many times as big, at the moments that ffmpeg is told."""
    return f"scale=w='iw*(1+{times - 1}*{when})':h='ih*(1+{times - 1}*{when})':eval=frame"


INSIDE = {"child": "fade=t=out:st=1.8:d=0.1:alpha=1"}
# drawn at one size from start to end: where a picture changes its size halfway, one ffmpeg cuts it at the new height, and a newer one still at the old
NEARER = "split[far][near];[near]scale=832:468,crop=640:360:0:108[near];[far][near]overlay=enable='gt(t,1.6)'"
PLANTED = {  # takes, each with one fault or none, of which 1.0 to 2.5 s is used: the shot, who changes, the whole picture, the pieces
    "past": ("s01", {}),
    "inside": ("s02", INSIDE),
    "vanishes": ("s01", {"hero": "fade=t=out:st=2:d=0.05:alpha=1"}),
    "grows": ("s01", {"giant": grown("gt(t,1.6)", 1.4)}),
    "evens": ("s02", {**INSIDE, "hero": grown("gt(t,1.6)", 1.6)}),
    "nearer": ("s02", INSIDE, NEARER),
    "between": ("s02", {**INSIDE, "hero": grown("between(t,1.42,1.98)")}, "", [(1, 1.4), (2, 2.5)])}


def measure(show, ep, name):
    sid, people, clip, parts = (*PLANTED[name], *("", [(1, 2.5)])[len(PLANTED[name]) - 2:])
    return scale.followed(show, ep, sid, staged.film(show, ep, sid, name, seconds=3.4, people=people, clip=clip), parts)


class Takes(Case):
    @classmethod
    def setUpClass(cls):
        cls.show, cls.ep = staged.show(cls)
        with ProcessPoolExecutor(4) as pool:
            seen = dict(zip(PLANTED, pool.map(measure, *zip(*((cls.show, cls.ep, name) for name in PLANTED)))))
        cls.found, cls.rows = ({name: one[k] for name, one in seen.items()} for k in (0, 1))

    addCleanup = classmethod(lambda cls, *args: cls.addClassCleanup(*args))
    setUp = lambda self: None  # every test here looks at the same takes

    def test_someone_who_runs_past_in_front_of_him_makes_no_fault(self):
        self.assertEqual(self.found["past"], [])

    def test_someone_who_goes_where_the_beats_say_makes_no_fault(self):
        self.assertEqual(self.found["inside"], [])

    def test_someone_who_vanishes_is_found(self):
        """At the second of the take at which it happens, where whoever looks for it can find it."""
        self.expect(self.found["vanishes"], "s01: the hero disappears at 2.")

    def test_someone_who_grows_is_found(self):
        self.expect(self.found["grows"], "s01: the giant jumps in size at 1.")
        self.expect(self.found["grows"], "bigger than they should be from")

    def test_someone_who_grows_beside_whoever_touches_him_is_found(self):
        """The giant's hand is on him, so they are as far away as each other, and he can't get bigger than he is in the still."""
        self.expect(self.found["evens"], "s02: the hero is 1.6 times the size they should be beside the giant, and the two touch, at 2.0, 2.4 s")

    def test_a_camera_that_moves_in_on_two_who_touch_makes_neither_grow_beside_the_other(self):
        found = self.expect(self.found["nearer"], "s02: the hero is 2")  # by himself he does look bigger
        self.assertEqual([line for line in found if "beside" in line], [])

    def test_what_the_edit_leaves_out_is_not_measured(self):
        self.assertEqual(self.found["between"], [])

    def test_everybody_is_measured_every_half_second_of_a_piece_and_at_its_cuts(self):
        looks = {name: [(row["piece"], round(row["at"], 1)) for row in self.rows[name]] for name in ("evens", "between")}
        self.assertEqual(looks, {"evens": [(1, 1), (1, 1.5), (1, 2), (1, 2.4)], "between": [(1, 1), (1, 1.3), (2, 2), (2, 2.4)]})
        table = scale.rowed(self.rows["evens"], {who: who for who in ("hero", "child", "giant")})
        self.assertRegex(table[0], r"^  piece 1   1\.0 s  hero \d+% \d+%  child \d+% \d+%  giant \d+% \d+%  \|  .*hero beside giant \d+%$")
        self.assertRegex(table[-1], r"child out of sight .*hero beside giant 1[56]\d% <-$")

    def test_a_shot_where_nobody_can_be_measured_is_left_to_the_eye(self):
        """Its take isn't measured, and that is said, whether cast.json gives the reason or not."""
        show, ep = staged.show(self)
        file = staged.film(show, ep, "s01", "nobody", seconds=1.5)
        self.assertNotIn("nobody in it", "".join(scale.by_eye(show, ep, "s01")))
        bare = [{k: v for k, v in c.items() if k != "key"} for c in staged.CAST]
        for cast in (bare, [{**c, "unkeyed": "grey on grey"} for c in bare]):
            staged.write(show, cast={"cast": cast})
            self.assertEqual(scale.take(show, ep, "s01", file), [])
            self.assertEqual(scale.by_eye(show, ep, "s01")[0],
                             "s01: nobody in it can be measured, so judge everyone's size and colours by eye")

    def test_two_who_touch_and_cannot_both_be_measured_are_left_to_the_eye(self):
        show, ep = staged.show(self)
        plan, lay, cast = staged.fresh()
        self.assertEqual(scale.untold(lay, plan, cast, "s02"), [])
        del cast["giant"]["key"]
        told = ["s02: the hero and the giant touch, and can't both be measured, so hold them against the start still in every piece: "
                "is the hero still as big beside the giant?"]
        self.assertEqual([scale.untold(lay, plan, cast, sid) for sid in ("s02", "s03")], [told, []])
        staged.write(show, cast={"cast": list(cast.values())})
        self.assertIn(told[0], scale.by_eye(show, ep, "s02"))

    def test_a_colour_that_something_around_them_has_too_counts_beside_whoever_they_touch_only(self):
        show, ep = staged.show(self)
        plan, lay, cast = staged.fresh()
        cast["giant"]["unkeyed"] = "a purple coat before a purple wall"
        staged.write(show, cast={"cast": list(cast.values())})
        self.assertEqual(scale.take(show, ep, "s01", str(self.ep / "takes" / "s01_grows.mp4"), [(1, 2.5)]), [])
        self.expect(scale.take(show, ep, "s02", str(self.ep / "takes" / "s02_evens.mp4"), [(1, 2.5)]), "the size they should be beside the giant")
        self.expect(scale.by_eye(show, ep, "s02"), "the giant is only measured beside whoever they touch: a purple coat before a purple wall")
        self.assertEqual(scale.untold(lay, plan, cast, "s02"), [])

    def test_a_shot_that_is_not_there_is_refused(self):
        for sid, file in (("s09", None), ("s01", None), ("s01", "episodes/01/takes/gone.mp4")):
            with self.assertRaises(images.Refused):
                scale.take(self.show, self.ep, sid, file)


class Upright(Case):
    """The layout keeps whoever a picture is about in the middle, for an upright cut. A painter or a take may still move them out of it."""

    def setUp(self):
        super().setUp()
        self.plan, self.lay, self.cast = staged.fresh()
        self.lay["upright"], yard = 0.25, self.lay["places"]["yard"]
        yard["cameras"]["wide"] = {"at": [0, 0, 1.4], "heading": 0, "lens": 0.9, "horizon": 0.6}
        yard["cameras"]["close"]["centre"] = [0.4, 0.62]
        self.plan["shots"][0]["camera"] = "wide"
        staged.write(self.ep, episode=self.plan, layout=self.lay)

    def test_a_still_that_puts_them_at_the_edge_is_found(self):
        frame, file, spots = staged.frame_of(self.plan, "s01"), self.ep / "painted.jpg", self.lay["places"]["yard"]["spots"]
        look = lambda: (view.rough(self.show, painted, self.plan, frame, file),  # noqa: E731
                        scale.in_one(self.show, self.lay, self.plan, self.cast, frame, file.relative_to(self.show))[0])[1]
        painted = {**self.lay, "places": {"yard": {**self.lay["places"]["yard"], "spots": {**spots}}}}
        self.assertEqual(look(), [])
        painted["places"]["yard"]["spots"]["by the door"] = [-3.1, 10]  # near enough to his place for the check of the places
        found = look()
        self.expect(found, "s01 start: an upright cut would keep only ")
        self.expect(found, "% of the hero")
        self.assertEqual(len(found), 1)
        del self.lay["upright"]
        self.assertEqual(look(), [])

    def test_a_take_that_lets_them_drift_to_the_edge_is_found(self):
        slides = "crop=w=576:h=324:x='2+60*clip((t-1.6)*4,0,1)':y=18,scale=640:360"  # the camera swings to the right, so everyone goes left
        good, bad = (staged.film(self.show, self.ep, "s02", name, seconds=3.4, clip=clip) for name, clip in (
            ("stays", "crop=w=576:h=324:x=2:y=18,scale=640:360"), ("drifts", slides)))
        self.assertEqual(scale.take(self.show, self.ep, "s02", good, [(1, 2.5)]), [])
        found = scale.take(self.show, self.ep, "s02", bad, [(1, 2.5)])
        self.expect(found, "s02: the hero leaves the upright cut at 1.")
        self.assertEqual(len(found), 1)
        staged.write(self.ep, layout={k: v for k, v in self.lay.items() if k != "upright"})
        self.assertEqual(scale.take(self.show, self.ep, "s02", bad, [(1, 2.5)]), [])


class Effects(Case):
    def look(self, painted, told, name="s01"):
        """(what is wrong, what is left to the eye) in a picture of one plan, held against another."""
        _, lay, cast = staged.fresh()
        cast["hero"]["key"] = [{**colour, "value": [0.6, 1]} for colour in cast["hero"]["key"]]  # a shadow is too dark for it
        frame, file = staged.frame_of(told, name), self.ep / "painted.jpg"
        view.rough(self.show, lay, painted, frame, file)
        return scale.in_one(self.show, lay, told, cast, frame, file.relative_to(self.show))

    def test_whoever_stands_in_a_dome_or_a_shadow_is_left_to_the_eye(self):
        """Gold light turns a blue boy green, and a shadow turns him black: nobody's size can be read off their colour there."""
        bare = staged.fresh()[0]
        for effect in ({"shape": "dome", "size": 1.7, "colour": "#ffd27a"}, {"shape": "shade", "size": 1.7, "flat": 0.9}):
            plan = staged.fresh()[0]
            plan["beats"][0]["effects"] = [{"what": "the veil", "at": "hero", **effect}]
            wrong, by_eye = self.look(plan, plan)
            self.assertEqual(wrong, [], effect)
            self.expect(by_eye, "s01 start: the hero: in the veil colours change, so judge them by eye")
        self.expect(self.look(plan, bare)[0], "the hero is")  # the same picture, but nobody said that there is a shadow
        self.assertEqual(self.look(bare, bare), ([], []))

    def test_what_is_left_of_someone_is_not_them(self):
        """A monster that burst leaves a cloak in its own colour, and nobody knows where the painter will put it."""
        painted, told = staged.fresh()[0], staged.fresh()[0]
        cloak = {"what": "the cloak it left", "shape": "beam", "size": 1.2, "colour": "#7a52b8", "of": "giant"}
        for plan, x, z in ((painted, -0.5, 3), (told, 2, 0.4)):
            plan["beats"][3]["who"]["giant"] = {"hidden": "burst like a bubble", "shown": "b3"}
            plan["beats"][3]["effects"] = [{**cloak, "from": [x, 10, z], "to": [x + 1.5, 10, z]}]
        wrong, by_eye = self.look(painted, told, "s03_end")
        self.assertEqual(wrong, [])
        self.expect(by_eye, "s03 end: the giant: the cloak it left may have their colours, so judge them by eye")
        del told["beats"][3]["effects"][0]["of"]
        self.expect(self.look(painted, told, "s03_end")[0], "the giant shows, but b4 says they are hidden: burst like a bubble")

    def test_a_dome_that_springs_up_in_a_take_makes_nobody_disappear(self):
        file = staged.film(self.show, self.ep, "s01", "dome", seconds=3.4, people={"hero": "hue=h=120:enable='gt(t,1.8)'"})
        self.expect(scale.take(self.show, self.ep, "s01", file, [(1, 2.5)]), "the hero disappears at")
        plan = staged.fresh()[0]
        plan["beats"][1]["effects"] = [{"what": "the dome", "shape": "dome", "at": "hero", "size": 1.7, "colour": "#ffd27a"}]
        staged.write(self.ep, episode=plan)
        self.assertEqual(scale.take(self.show, self.ep, "s01", file, [(1, 2.5)]), [])
        self.expect(scale.by_eye(self.show, self.ep, "s01"), "s01 end: the hero, the child: in the dome colours change, so judge them by eye")
        self.assertEqual(scale.by_eye(self.show, self.ep, "s03"), [])

    def test_a_dark_shape_against_the_sun_is_left_to_the_eye(self):
        plan, lay, cast = staged.fresh()
        plan["shots"][0]["dark"] = ["giant"]
        frame, file = staged.frame_of(plan, "s01"), self.ep / "dark.jpg"
        view.rough(self.show, lay, plan, frame, file)
        wrong, by_eye = scale.in_one(self.show, lay, plan, cast, frame, file.relative_to(self.show))
        self.assertEqual(wrong, [])
        self.expect(by_eye, "s01 start: the giant: a dark shape has no colours, so judge them by eye")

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
