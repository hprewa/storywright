"""Each fault a generated take can have is planted in a clip drawn here, and the check that is for it must find it."""

import contextlib
import io
import re
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import board  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import scale  # noqa: E402
import staged  # noqa: E402
import takes  # noqa: E402

# the giant's own colour in the shade, over a part of it: a part that melts loses the light on it too, so that box goes right across
PAINT = "drawbox=x=iw*{}:y=ih*{}:w=iw*{}:h=ih*{}:color=0x583b84:t=fill:enable='{}'"
PLANTED = {  # each with its one fault, in a take of the first shot, of which 1.0 to 2.5 s is used
    "right": {},
    "stops": {"stops": 2.1},
    "vanishes": {"people": {"hero": "fade=t=out:st=2:d=0.05:alpha=1"}},
    "turns": {"people": {"giant": "hue=h=20:enable='gt(t,1.9)'"}},
    "blind": {"people": {"giant": PAINT.format(0.3, 0.08, 0.4, 0.08, "gt(t,1.9)")}},
    "melts": {"people": {"giant": PAINT.format(0, 0.28, 1, 0.36, "between(t,1.8,2.1)")}},
    "melts later": {"people": {"giant": PAINT.format(0, 0.28, 1, 0.36, "between(t,3,3.3)")}}}


def one(show, ep, name, how):
    return takes.checked(show, ep, "s01", staged.film(show, ep, "s01", name.replace(" ", "_"), **how))


class Takes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.show, cls.ep = staged.show(cls)
        staged.picked(cls.show, cls.ep)
        with ProcessPoolExecutor(4) as pool:
            jobs = {name: pool.submit(one, cls.show, cls.ep, name, how) for name, how in PLANTED.items()}
            cls.found = {name: job.result() for name, job in jobs.items()}

    addCleanup = classmethod(lambda cls, *args: cls.addClassCleanup(*args))

    def expect(self, name, check, words):
        """The fault is found by its own check, and by no other."""
        found = self.found[name]
        self.assertTrue(any(words in line for line in found[check]), f"no message with {words!r}: {found}")
        self.assertEqual([k for k, lines in found.items() if lines], [check], found)

    def test_a_good_take_has_nothing_against_it(self):
        self.assertEqual(self.found["right"], {"settle": [], "scale": [], "colour": [], "smear": []})

    def test_a_take_that_slows_to_a_stop_is_found(self):
        self.expect("stops", "settle", "s01: s01_stops.mp4: it slows to a stop before the cut, at 2.50 s")

    def test_someone_who_vanishes_is_found(self):
        self.assertIn("the hero disappears at", self.found["vanishes"]["scale"][0])

    def test_someone_who_turns_another_colour_is_found(self):
        self.expect("turns", "colour", "the giant turns another colour")

    def test_a_mark_that_gets_lost_is_found(self):
        self.expect("blind", "colour", "the giant loses the red eyes from")

    def test_a_part_that_melts_and_comes_back_is_found(self):
        self.expect("melts", "smear", "the giant melts from")
        first, last = map(float, re.search(r"from (\S+) to (\S+) s \(middle centre\)", self.found["melts"]["smear"][0]).groups())
        self.assertTrue(1.8 <= first < last <= 2.1, (first, last))

    def test_only_the_part_that_is_used_counts(self):
        self.assertEqual(self.found["melts later"]["smear"], [])

    def test_the_best_take_comes_first(self):
        files = [f"episodes/01/takes/s01_{name}.mp4" for name in ("melts", "right")]
        self.assertEqual([(Path(f).stem, len(lines)) for f, lines in takes.compared(self.show, self.ep, "s01", files)],
                         [("s01_right", 0), ("s01_melts", 1)])

    def test_a_shot_without_a_picked_take_is_named(self):
        self.assertEqual(takes.picked(self.show, self.ep)["picked"], [f"s0{n}: no picked take yet" for n in (1, 2, 3)])
        with self.assertRaises(images.Refused):
            takes.compared(self.show, self.ep, "s02")


class Nobody(unittest.TestCase):
    def test_a_shot_where_nobody_can_be_measured_goes_to_the_eye(self):
        """It is said by every check that would have measured them, and it stops none of them."""
        show, ep = staged.show(self)
        staged.picked(show, ep)
        staged.write(show, cast={"cast": [{**{k: v for k, v in c.items() if k != "key"}, "unkeyed": "grey on grey"} for c in staged.CAST]})
        files = {f"s0{n}": staged.film(show, ep, f"s0{n}") for n in (1, 2, 3)}
        with images.locked(ep) as log:
            log["picks"]["shots"] = files
        self.assertEqual({k: v for k, v in takes.picked(show, ep).items() if v}, {})
        for argv in (["takes.py", "check", show, ep, "s01", files["s01"]], ["takes.py", "picked", show, ep]):
            said = io.StringIO()
            with contextlib.redirect_stdout(said):
                self.assertEqual(takes.main([str(a) for a in argv]), 0, said.getvalue())
            self.assertIn("by eye: s01: nobody in it can be measured", said.getvalue())
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            scale.main(["scale.py", "take", str(show), str(ep), "s01", files["s01"]])
        self.assertIn("by eye: s01: nobody in it can be measured", said.getvalue())
        self.assertNotIn("everyone is there", said.getvalue())


class Parts(unittest.TestCase):
    """Which part of a take is used, and what the plan may explain."""

    shot = {"id": "s01", "seconds": 1.5}

    def test_a_take_is_used_from_a_second_in_unless_it_is_trimmed(self):
        self.assertEqual(takes.used(self.shot, {}, "a.mp4", 4), (1, 2.5))
        self.assertEqual(takes.used(self.shot, {}, "a.mp4", 3), (0.5, 2))
        trimmed = {"picks": {"shots": {"s01": "a.mp4"}, "trims": {"s01": {"from": 0.2, "to": 1.7}}}}
        self.assertEqual(takes.used(self.shot, trimmed, "a.mp4", 4), (0.2, 1.7))
        self.assertEqual(takes.used(self.shot, trimmed, "b.mp4", 4), (1, 2.5))  # the trim is the picked take's

    def test_the_last_second_of_a_take_is_never_used(self):
        moving = [20.0] * 96
        self.assertEqual(takes.settle(self.shot, "a.mp4", moving, (1, 2.5), 4), [])
        self.assertIn("in the last second", takes.settle(self.shot, "a.mp4", moving, (1.9, 3.4), 4)[0])

    def test_at_a_continuous_join_a_take_is_used_to_its_last_frame(self):
        """A second was cut off on both sides of a join that nobody should see, so the film would have skipped two."""
        self.assertEqual(takes.used(self.shot, {}, "a.mp4", 3, (1, 0)), (1, 3))
        self.assertEqual(takes.used(self.shot, {}, "a.mp4", 3, (0, 1)), (0, 1.5))
        self.assertEqual(takes.used(self.shot, {}, "a.mp4", 2, (0, 0)), (0, 2))
        moving = [20.0] * 96
        self.assertEqual(takes.settle(self.shot, "a.mp4", moving, (1, 4), 4, (1, 0)), [])
        self.assertIn("in the last second", takes.settle(self.shot, "a.mp4", moving, (0, 3.4), 4, (0, 1))[0])

    def test_what_the_plan_explains_is_let_be(self):
        still, part = [20.0] * 50 + [0.0] * 50, (1, 2.5)
        self.assertEqual(len(takes.settle(self.shot, "a.mp4", still, part, 4)), 1)
        self.assertEqual(takes.settle({**self.shot, "holds": "he freezes"}, "a.mp4", still, part, 4), [])
        looks = [{"giant": [20.0] * 576} for _ in range(96)]
        for look in looks[40:46]:
            look["giant"] = [2.0] * 576
        self.assertEqual(len(takes.smear(self.shot, "a.mp4", looks, {"giant": "the giant"}, part)), 1)
        self.assertEqual(takes.smear({**self.shot, "soft": "dust"}, "a.mp4", looks, {"giant": "the giant"}, part), [])
        dark, light = ({"giant": {"colour": (264, 0.55, v), "marks": {}}} for v in (0.3, 0.7))
        self.assertEqual(len(takes.colour(self.shot, "a.mp4", [dark] * 16, [light, light], {"giant": "the giant"}, part)), 1)
        self.assertEqual(takes.colour({**self.shot, "lit": "a flash"}, "a.mp4", [dark] * 16, [light, light], {"giant": "the giant"}, part), [])

    def test_a_blink_and_a_fast_move_are_no_smear(self):
        looks = [[20.0] * 576 for _ in range(60)]
        looks[30] = looks[31] = [2.0] * 576  # two frames: a blink
        self.assertEqual(takes.melted(looks), [])
        for look in looks[20:]:  # blurred from then on: a camera that lost its focus, not a part that melts and comes back
            look[:] = [6.0] * 576
        self.assertEqual(takes.melted(looks), [])

    def test_colours_are_compared_the_short_way_round(self):
        self.assertIsNone(takes.drift((355, 0.8, 0.8), (5, 0.8, 0.8)))
        self.assertIn("another colour", takes.drift((355, 0.8, 0.8), (30, 0.8, 0.8)))
        self.assertIn("darker", takes.drift((10, 0.8, 0.4), (10, 0.8, 0.8)))
        self.assertIn("paler", takes.drift((10, 0.4, 0.8), (10, 0.8, 0.8)))

    def test_the_hue_of_a_faint_colour_swings_with_the_light(self):
        """Seven degrees more or less of a red coat are seen. Of feathers that are nearly grey, amber light turns 28, and nobody sees it."""
        sheet, dusk, teal = (256, 0.19, 0.26), (284, 0.19, 0.24), (190, 0.19, 0.24)
        self.assertIsNone(takes.drift(dusk, sheet, takes.LIGHT))
        self.assertIn("another colour", takes.drift(teal, sheet, takes.LIGHT))
        self.assertIn("another colour", takes.drift((284, 0.6, 0.6), (256, 0.6, 0.6), takes.LIGHT))


class Stills(unittest.TestCase):
    def test_a_still_keeps_the_colours_and_marks_of_the_sheets(self):
        show, ep = staged.show(self)
        staged.run("-i", show / "cast" / "giant.png", "-vf", "colorchannelmixer=rr=0.45:gg=0.45:bb=0.45", show / "cast" / "giant_dark.png")
        staged.figure(show / "cast" / "giant_dull.png", (330, 660), "#7a52b8", eyes="#101010")
        staged.picked(show, ep)
        self.assertEqual(takes.colours_of_stills(show, ep), [])

        def spoil(name, _, lay):
            lay["people"]["giant"]["poses"]["stand"]["file"] = {"s01": "cast/giant_dark.png", "s03_end": "cast/giant_dull.png"}.get(name)
            return name in ("s01", "s03_end")
        staged.picked(show, ep, spoil)
        found = takes.colours_of_stills(show, ep)
        self.assertIn("s01 start: the giant is darker", found[0])
        self.assertEqual(found[-1], "s03 end: the giant has lost the red eyes that the layout shows there")

    def test_a_speck_of_a_mark_is_not_the_mark(self):
        """A menacing face came back as a comic one: two red dots were left of its burning eyes, and they counted as red eyes."""
        show, ep = staged.show(self)
        staged.figure(show / "cast" / "giant_comic.png", (330, 660), "#7a52b8", eyes="#f4efe6", iris="#ff1414")

        def spoil(name, _, lay):
            lay["people"]["giant"]["poses"]["stand"]["file"] = "cast/giant_comic.png"
            return name == "s03_end"
        staged.picked(show, ep, spoil)
        self.assertEqual(takes.colours_of_stills(show, ep), ["s03 end: the giant has lost the red eyes that the layout shows there"])

    def test_someone_in_a_shadow_is_not_called_darker(self):
        show, ep = staged.show(self)
        shadow = [{"what": "the shadow", "shape": "shade", "at": "giant", "size": 9, "flat": 1}]

        def spoil(name, plan, _):
            plan["beats"][0]["effects"] = shadow
            return name == "s01"
        staged.picked(show, ep, spoil)
        self.assertIn("s01 start: the giant is darker", takes.colours_of_stills(show, ep)[0])
        plan = staged.fresh()[0]
        plan["beats"][0]["effects"] = shadow
        staged.write(ep, episode=plan)
        self.assertEqual(takes.colours_of_stills(show, ep), [])
        file = staged.film(show, ep, "s01", people=PLANTED["turns"]["people"])  # nor, in a take, someone who comes out of one
        self.assertEqual(takes.checked(show, ep, "s01", file)["colour"], [])
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            takes.main(["takes.py", "check", str(show), str(ep), "s01", file])
        self.assertIn("by eye: s01 start: the child, the giant: in the shadow colours change, so judge them by eye", said.getvalue())

    def test_someone_out_of_the_picture_has_no_colour_in_it(self):
        """Only the giant's shadow was in a still, and a dark corner of the place was taken for the giant in the wrong colour."""
        show, ep = staged.show(self)
        lay = staged.fresh()[1]
        lay["places"]["yard"]["spots"]["by the gate"] = [14, 11]
        staged.write(ep, layout=lay)
        staged.picked(show, ep, lambda name, _, spoilt: spoilt["places"].update(lay["places"]) or True)
        still = show / "episodes" / "01" / "stills" / "s01_try1.jpg"
        staged.run("-i", still, "-vf", "drawbox=x=iw*0.8:y=ih*0.5:w=iw*0.1:h=ih*0.3:color=0x281d3e:t=fill", still.with_suffix(".png"))
        staged.run("-i", still.with_suffix(".png"), still)
        self.assertEqual([line for line in takes.colours_of_stills(show, ep) if line.startswith("s01 start")], [])

    def test_a_mark_too_small_to_see_is_not_missed(self):
        """Far away, or with the head out of the picture, there is no mark to lose."""
        show, ep = staged.show(self)
        lay = staged.fresh()[1]
        far = lay["places"]["yard"]["spots"]["in front of the gate"]
        lay["places"]["yard"]["spots"]["in front of the gate"] = [far[0] * 6, far[1] * 6]
        staged.write(ep, layout=lay)
        staged.figure(show / "cast" / "giant_dull.png", (520, 500), "#7a52b8", eyes="#101010", bend=0.92)

        def spoil(name, _, spoilt):
            spoilt["places"]["yard"]["spots"]["in front of the gate"] = lay["places"]["yard"]["spots"]["in front of the gate"]
            spoilt["people"]["giant"]["poses"]["bend"]["file"] = "cast/giant_dull.png"
            return name in ("s01_end", "s02_end", "s03")
        staged.picked(show, ep, spoil)  # in the close shot (s02) the eyes can still be seen, in the wide ones they can't
        self.assertEqual([line for line in takes.colours_of_stills(show, ep) if "red eyes" in line],
                         ["s02 end: the giant has lost the red eyes that the layout shows there"])


class ThePage(unittest.TestCase):
    """The takes to watch and answer: beside each shot its still, what has to show on whom, and what the checks found."""

    @classmethod
    def setUpClass(cls):
        cls.show, cls.ep = staged.show(cls)
        cls.plan = staged.fresh()[0]
        cls.plan["beats"][1]["state"]["hero"] = "dust on his back"
        cls.plan["shots"][1]["cuts"] = [{"to": 0.7}, {"to": 1.5, "on": "giant"}]
        staged.write(cls.ep, episode=cls.plan)
        staged.picked(cls.show, cls.ep)
        with images.locked(cls.ep) as log:
            log["picks"]["shots"] = {sid: staged.film(cls.show, cls.ep, sid, seconds=3) for sid in ("s01", "s02", "s03")}
        cls.film = staged.rough(cls.show, cls.ep)

    addCleanup = classmethod(lambda cls, *args: cls.addClassCleanup(*args))

    def page(self, found=None):
        """What the checks find has tests of its own."""
        with mock.patch.object(takes, "picked", return_value=found or {"picked": [], "scale": []}):
            return board.take_page(self.show, self.ep, self.film)

    def test_it_has_the_film_the_still_and_the_pictures_of_every_piece(self):
        page = self.page()
        for words in ("The Gate: the takes</h1>", 'type: "video/mp4"', "3 shots, 4 s", "Does everyone have on them what the list says",
                      "Is everyone as big beside the others as in the still", "Spent so far: $0.00 of $15.00", "The automatic checks pass",
                      "3 of its takes are small ones"):
            self.assertIn(words, page)
        cards = page.split('<section class="shot"')[1:]
        self.assertEqual([card.count("data:image/jpeg") for card in cards], [4, 4, 4])  # the still, and three moments; or both pieces, and the end
        self.assertEqual([card.count("<figcaption>The still</figcaption>") for card in cards], [1, 1, 1])
        self.assertIn("<figcaption>0.35 s</figcaption>", cards[1])  # the middle of its first piece
        self.assertEqual(re.findall(r'(?:src|href)="(?!data:)', page), [])

    def test_it_lists_what_should_show_on_them_and_what_the_checks_found_at_each_shot(self):
        line = "s02: s02_take1.mp4: the hero is 1.6 times the size they should be beside the giant, and the two touch, at 1.5 s"
        page = self.page({"picked": [], "scale": [line], "colour": []})
        cards = page.split('<section class="shot"')[1:]
        self.assertIn("The hero</b>: dust on his back, from the end of s01 on.", page)
        for card, words in zip(cards, ("nothing yet, then dust on his back", "dust on his back", "dust on his back")):
            self.assertIn(f"<dt>Should show</dt><dd>The hero: {words}</dd>", card)
        self.assertIn("The checks found 1 thing to look at: it stands at its shot below.", page)
        self.assertNotIn("The automatic checks pass", page)
        self.assertEqual(["The checks" in card for card in cards], [False, True, False])
        self.assertIn("<details><summary>1 thing to look at</summary><ul><li>the hero is 1.6 times the size they should be beside the giant, and the two "
                      "touch, at 1.5 s</li></ul></details>", cards[1])  # nobody needs the name of the file there

    def test_what_no_check_can_measure_stands_at_its_shot(self):
        cast = [{k: v for k, v in c.items() if k != "key" or c["id"] != "giant"} for c in staged.CAST]
        with mock.patch.object(images, "cast_of", return_value={c["id"]: c for c in cast}):
            cards = self.page().split('<section class="shot"')[1:]
        self.assertEqual(["By eye" in card for card in cards], [True, True, False])
        self.assertIn("<dd>its piece 2 is on the giant, who has no colour of their own to be measured by: is their head in it?</dd>", cards[1])
        self.assertIn("is the hero still as big beside the giant?</dd>", cards[1])

    def test_it_asks_only_what_the_takes_can_answer(self):
        """The questions about the layout, and the answers to those before it, stood on a page about how everyone moves."""
        lay = layout.load(self.ep)
        with mock.patch.object(layout, "load", return_value={**lay, "ask": ["Is the giant too tall?"], "answers": {"Same size": "shot 2"}}):
            page = self.page()
        self.assertNotIn("Is the giant too tall?", page)
        self.assertNotIn("Same size", page)

    def test_a_film_that_is_not_of_these_takes_is_refused(self):
        with images.locked(self.ep) as log:
            del log["picks"]["shots"]["s03"]
        with self.assertRaisesRegex(images.Refused, "no picked take yet for: s03"):
            self.page()
        with images.locked(self.ep) as log:
            log["picks"]["shots"]["s03"] = "episodes/01/takes/s03_take1.mp4"
        short = self.ep / "short.mp4"
        staged.run("-i", self.film, "-t", "3", short)
        for film, words in ((short, "the film is 3 s long and the plan 4 s"), (self.ep / "gone.mp4", "put the picked takes together first")):
            with self.assertRaisesRegex(images.Refused, words):
                board.take_page(self.show, self.ep, film)

    def test_the_command_writes_it(self):
        out = self.ep / "takes.html"
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(takes, "picked", return_value={}):
            self.assertEqual(board.main(["board.py", "motion", str(self.show), str(self.ep), str(self.film), str(out)]), 0)
            self.assertEqual(board.main(["board.py", "motion", str(self.show), str(self.ep), str(out)]), 2)
        self.assertIn("the takes</h1>", out.read_text())


class ToTheEye(unittest.TestCase):
    """No check can see dust, so whoever checks a picture is told where to look for it."""

    def test_the_checks_say_what_should_show_on_them(self):
        show, ep = staged.show(self)
        plan, lay, _ = staged.fresh()
        plan["beats"][1]["state"].update(hero="dust on his back", child="out of breath")
        staged.write(ep, episode=plan)
        self.assertEqual([takes.to_show(show, lay, plan, sid) for sid in ("s01", "s02", "s03")], [
            ["s01: should show on the hero: nothing yet, then dust on his back", "s01: should show on the child: nothing yet, then out of breath"],
            ["s02: should show on the hero: dust on his back", "s02: should show on the child: out of breath"],
            ["s03: should show on the hero: dust on his back"]])
        self.assertEqual(takes.to_show(show, lay, plan, "s02", "end"), ["s02 end: should show on the hero: dust on his back"])
        plan["shots"][2]["dark"] = ["hero"]
        self.assertEqual(takes.to_show(show, lay, plan, "s03"), [])
        staged.picked(show, ep)
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(takes.main(["takes.py", "stills", str(show), str(ep)]), 0)
        self.assertIn("by eye: s01 end: should show on the hero: dust on his back\n", said.getvalue())
        self.assertNotIn("s01 start: should show", said.getvalue())


if __name__ == "__main__":
    unittest.main()
