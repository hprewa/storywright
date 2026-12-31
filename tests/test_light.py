"""The light that the edit draws: it lies where and when the plan has it, over the take that is picked, and no cut is made without it."""

import contextlib
import io
import json
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import animatic  # noqa: E402
import assemble  # noqa: E402
import beats  # noqa: E402
import board  # noqa: E402
import effects  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import light  # noqa: E402
import moves  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402
import view  # noqa: E402

RAY = {"what": "the green ray", "shape": "beam", "from": "giant.hand", "to": "by the door", "size": 0.4, "colour": "#30e050"}
HIT, BURST = {"what": "the blow", "shape": "impact", "at": "hero"}, {"what": "the burst", "shape": "flash", "at": "hero", "seconds": 0.5}


class Case(unittest.TestCase):
    """The show, with a take of its last shot: it is one second long, and lies in the middle second of a take of three."""

    def setUp(self):
        self.show, self.ep = staged.show(self)
        self.plan, self.lay, _ = staged.fresh()
        self.beat = {b["id"]: b for b in self.plan["beats"]}
        self.shots = {s["id"]: s for s in self.plan["shots"]}

    def write(self):
        staged.write(self.ep, episode=self.plan, layout=self.lay)

    def plain(self, sid="s03", seconds=3, name="take1"):
        """A take that is one grey picture, so that only the light can be seen in it."""
        out = self.ep / "takes" / f"{sid}_{name}.mp4"
        out.parent.mkdir(exist_ok=True)
        staged.run("-f", "lavfi", "-i", f"color=0x606060:s=1280x720:r=24:d={seconds}", "-c:v", "libx264", "-preset", "ultrafast", out)
        return out.relative_to(self.show).as_posix()

    def pick(self, trims=None, cuts=None, **shots):
        """Pick these takes, and have the plan in its file."""
        self.write()
        staged.write(self.ep, takes={"calls": [], "picks": {"shots": shots, **({"trims": trims} if trims else {}), **({"cuts": cuts} if cuts else {})}})

    def draft(self, file, *shots):
        self.write()
        return light.draft(self.show, self.ep, self.lay, self.plan, [self.shots[s] for s in shots or ("s03",)], images.load_takes(self.ep), file)

    def seen(self, sid, moment, at):
        """(across, down, picture heights to a metre) of a point, as the plan has it at a moment of a shot."""
        way = moves.Way(self.lay, self.plan, self.shots[sid])
        return view.where(at, way.places[way.nearest(moment)], way.eye(moment), way.people(self.show, moment))


class Drafts(Case):
    def test_a_light_lies_where_and_when_the_plan_has_it(self):
        drawn = self.draft(self.plain())
        self.assertEqual([(e["kind"], e["what"], e["from"], e["to"]) for e in drawn["effects"]], [("glow", "the light", 1.5, 2.25)])
        path = drawn["points"][drawn["effects"][0]["at"]]
        for t, moment in ((1.0, 0), (1.75, 0.75), (2.0, 1)):
            x, y, per = self.seen("s03", moment, "giant")
            for ours, theirs in zip(effects.way(path, t), (x, y)):
                self.assertAlmostEqual(ours, theirs, delta=0.01)
        self.assertAlmostEqual(effects.much(drawn["effects"][0]["size"], 2.0), light.CORE["glow"] * 1.2 * per, delta=0.003)
        self.assertEqual(effects.problems(drawn, 3), [])

    def test_a_light_begins_at_the_moment_at_which_its_beat_takes_over(self):
        """With these times the tool stopped with an error, and the edit could never have been approved."""
        self.shots["s03"].update(seconds=1.5, beat_times=[0.2, 1.1])
        glow, = self.draft(self.plain(seconds=3.5))["effects"]
        self.assertEqual((glow["from"], light.wanted(self.show, self.lay, self.plan, self.shots["s03"])), (1.65, ["the light"]))

    def test_a_light_in_the_beat_of_a_blow_begins_just_before_the_blow(self):
        """As in the rough cut, where nothing of such a beat is seen any earlier."""
        self.beat["b4"]["effects"].append(HIT)
        glow, blow = self.draft(self.plain())["effects"]
        self.assertEqual((glow["from"], blow["at"]), (1.8, round(2 - 2 / 24, 3)))
        way = moves.Way(self.lay, self.plan, self.shots["s03"])
        self.assertEqual([[e["what"] for e in way.effects(self.show, t)] for t in (0.79, 0.81)], [[], ["the light"]])

    def test_lights_from_one_point_share_its_way(self):
        self.beat["b4"]["effects"].append(RAY)
        drawn = self.draft(self.plain())
        glow, ray = drawn["effects"]
        self.assertEqual((ray["start"], ray["end"]), ("giant.hand", "the end of the green ray"))
        self.assertEqual(set(drawn["points"]), {"giant", "giant.hand", "the end of the green ray"})
        self.assertIsInstance(drawn["points"]["the end of the green ray"][0], float)  # the door and the camera stand still
        self.assertGreater(len(drawn["points"]["giant.hand"]), 4)  # and the giant walks

    def test_a_light_that_burns_when_the_shot_begins_came_before_the_cut(self):
        for bid in ("b3", "b4"):
            self.beat[bid].update(filmed="The giant holds its chest.", effects=[RAY])
        ray, = self.draft(self.plain())["effects"]
        self.assertLess(ray["from"] + 0.12, 1)
        self.assertGreater(ray["to"] - 0.15, 2)
        # a take that begins right at the cut has no room for that: then it is there at once
        self.pick(trims={"s03": {"from": 0, "to": 1}}, s03=self.plain(seconds=1))
        ray, = self.draft(self.plain(seconds=1))["effects"]
        self.assertEqual((ray["from"], ray["grow"], ray["to"], ray["fade"]), (0, 0, 1, 0))
        self.assertEqual(effects.problems(self.draft(self.plain(seconds=1)), 1), [])

    def test_a_blow_comes_when_the_shot_reaches_it_and_its_flash_goes_on_after_the_cut(self):
        self.beat["b3"]["effects"] = [HIT, BURST]
        blow, = self.draft(self.plain("s02", 3.5), "s02")["effects"]
        self.assertEqual((blow["kind"], blow["at"]), ("impact", round(1 + 1.5 - 2 / 24, 3)))
        burst = self.draft(self.plain())["effects"][-1]
        self.assertEqual((burst["kind"], burst["at"], burst["seconds"]), ("flash", 1, 0.5))
        for ours, theirs in zip(self.draft(self.plain())["points"]["hero"][0][1:], self.seen("s03", 0, "hero")):
            self.assertAlmostEqual(ours, theirs, delta=0.01)

    def test_an_exchange_has_its_light_where_its_pieces_lie_in_the_take(self):
        self.shots["s03"].update(seconds=0.8, cuts=[{"to": 0.4}, {"from": 0.6, "to": 1, "on": "giant", "zoom": 1.5}])
        file = self.plain()
        self.pick(cuts={"s03": [{"from": 0.5, "to": 0.9}, {"from": 2.0, "to": 2.4}]}, s03=file)
        glow, = self.draft(file)["effects"]
        self.assertEqual(glow["from"], 2.0)  # it comes at 0.5, which the film leaves out, so it is there when the film goes on
        self.assertAlmostEqual(effects.way(self.draft(file)["points"]["giant"], 2.4)[0], self.seen("s03", 1, "giant")[0], delta=0.01)

    def test_only_what_the_film_shows_is_wanted(self):
        self.assertEqual([light.wanted(self.show, self.lay, self.plan, s) for s in self.plan["shots"]], [[], [], ["the light"]])
        self.beat["b3"].update(filmed="The hero ducks.", effects=self.beat["b4"].pop("effects"))
        self.shots["s03"].update(seconds=0.4, beats=["b2", "b3", "b4"], cuts=[{"to": 0.2}, {"from": 0.8, "to": 1}])
        self.assertEqual(light.wanted(self.show, self.lay, self.plan, self.shots["s03"]), [])  # it burns while the film is elsewhere
        self.shots["s03"].update(seconds=0.5, cuts=[{"to": 0.3}, {"from": 0.8, "to": 1}])
        self.assertEqual(light.wanted(self.show, self.lay, self.plan, self.shots["s03"]), ["the light"])

    def test_light_that_is_painted_is_not_drawn(self):
        for change in ({"filmed": None}, {"effects": [{**self.beat["b4"]["effects"][0], "painted": "he walks in front of it"}]}):
            with self.subTest(change):
                before = dict(self.beat["b4"])
                self.beat["b4"].update(change)
                self.assertEqual(light.wanted(self.show, self.lay, self.plan, self.shots["s03"]), [])
                self.beat["b4"].update(before)

    def test_a_light_behind_the_camera_is_no_light(self):
        self.lay["places"]["yard"]["spots"]["behind us"] = [0, -5]
        self.beat["b4"]["effects"] = [{**RAY, "to": "behind us"}]
        self.assertEqual(light.wanted(self.show, self.lay, self.plan, self.shots["s03"]), [])


class Films(Case):
    """Here the take is as short as its shot, since every frame has to be drawn."""

    def setUp(self):
        super().setUp()
        self.file = self.plain(seconds=1)
        self.pick(trims={"s03": {"from": 0, "to": 1}}, s03=self.file)

    def make(self, *more, sid="s03"):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = light.main(["light.py", str(self.show), str(self.ep), sid, *more])
        self.assertEqual(code, 0, said.getvalue())
        return said.getvalue()

    def brightness(self, seconds, film=None):
        return min(staged.colour_at(film or self.ep / "light" / "s03_take1.mp4", self.seen("s03", seconds, "giant")[:2], seconds))

    def test_it_is_drawn_over_the_take_and_the_take_stays_as_it_is(self):
        self.assertIn("a draft from the plan", self.make())
        self.assertGreater(self.brightness(0.9), 150)
        self.assertLess(self.brightness(0.4), 110)
        self.assertLess(self.brightness(0.9, self.show / self.file), 110)

    def test_what_a_person_put_right_stays_until_another_draft_is_asked_for(self):
        self.make()
        spec = self.ep / "light" / "s03_take1.json"
        plan = json.loads(spec.read_text())
        plan["points"]["giant"] = [0.1, 0.1]
        spec.write_text(json.dumps(plan))
        self.assertNotIn("draft", self.make())
        self.assertGreater(min(staged.colour_at(self.ep / "light" / "s03_take1.mp4", (0.1, 0.1), 0.9)), 150)
        self.make("--new")
        self.assertGreater(self.brightness(0.9), 150)

    def test_the_cut_takes_the_film_with_the_light_and_stops_without_it(self):
        def cut(review=False):
            return assemble.cutting_list(self.show, {**self.plan, "shots": [self.shots["s03"]]}, images.load_takes(self.ep), images.cast_of(self.show),
                                         "en", review, self.ep)[0]["take"]
        with self.assertRaisesRegex(images.Refused, "the plan has the light, and nothing is drawn over s03_take1.mp4 yet"):
            cut()
        self.assertEqual(cut(review=True), self.file)
        self.make()
        self.assertEqual(cut(), "episodes/01/light/s03_take1.mp4")
        self.assertTrue((self.show / cut()).is_file())
        # the light is changed, but not drawn again
        spec = self.ep / "light" / "s03_take1.json"
        spec.write_text(spec.read_text() + "\n")
        with self.assertRaisesRegex(images.Refused, "was drawn before its light changed"):
            cut()
        self.assertEqual(cut(review=True), self.file)
        self.make()
        self.assertEqual(cut(), "episodes/01/light/s03_take1.mp4")
        shutil.copy(self.show / self.plain(seconds=1.2, name="other"), self.show / self.file)
        with self.assertRaisesRegex(images.Refused, "was drawn before the take changed"):
            cut()

    def test_the_gate_of_the_edit_finds_light_that_is_missing(self):
        self.assertRegex("; ".join(light.problems(self.show, self.ep)), "s03: the plan has the light, and nothing is drawn over")
        self.make()
        self.assertEqual(light.problems(self.show, self.ep), [])
        self.beat["b4"]["effects"].append(RAY)
        self.write()
        self.assertRegex("; ".join(light.problems(self.show, self.ep)), "s03: the plan has the green ray, and s03_take1.json doesn't")

    def test_an_earlier_take_in_the_place_of_a_shot_has_its_light_in_it(self):
        self.assertTrue(light.problems(self.show, self.ep))
        with images.locked(self.ep) as takes:
            takes["picks"]["instead"] = [{"shots": ["s03"], "show": [{"id": "x1", "take": self.file, "from": 0, "to": 1}], "why": "Better."}]
        self.assertEqual(light.problems(self.show, self.ep), [])
        lines, wrong = light.told(self.show, self.ep)
        self.assertFalse(wrong)
        self.assertNotIn("s03", " ".join(lines))

    def test_the_light_is_part_of_what_is_approved_in_the_edit(self):
        before = stage.content(self.show, self.ep, "edit")
        self.make()
        drawn = stage.content(self.show, self.ep, "edit")
        self.assertEqual(drawn[:len(before)], before)
        self.assertIn("s03", drawn[-1]["light"])
        plan = images.read(self.ep / "light" / "s03_take1.json")
        plan["effects"][0]["from"] = 0.7
        staged.write(self.ep / "light", s03_take1=plan)
        self.assertNotEqual(stage.content(self.show, self.ep, "edit"), drawn)

    def test_two_shots_in_one_take_share_its_light(self):
        self.beat["b3"].update(filmed="The hero ducks.", effects=[{**RAY, "what": "the red ray", "colour": "#ff3020"}])
        self.shots["s03"]["continues"] = True
        both = self.plain("s02", 2.5)
        self.pick(trims={"s02": {"from": 0, "to": 1.5}, "s03": {"from": 1.5, "to": 2.5}}, s02=both, s03=both)
        self.make(sid="s03")
        drawn = images.read(self.ep / "light" / "s02_take1.json")
        self.assertEqual(sorted({e["what"] for e in drawn["effects"]}), ["the light", "the red ray"])
        self.assertEqual(light.problems(self.show, self.ep), [])

    def test_the_list_says_what_is_still_to_do(self):
        def told():
            with contextlib.redirect_stdout(io.StringIO()) as said:
                code = light.main(["light.py", str(self.show), str(self.ep)])
            return code, said.getvalue().strip()
        self.assertEqual(told(), (1, "s03: the light: nothing is drawn over s03_take1.mp4 yet"))
        self.make()
        self.assertEqual(told(), (0, "s03: the light: drawn over s03_take1.mp4"))
        del self.beat["b4"]["effects"], self.beat["b4"]["filmed"]
        self.write()
        self.assertEqual(told(), (0, "the plan has no light that the edit draws"))

    def test_a_sheet_to_read_the_places_off(self):
        out = self.ep / "look.jpg"
        self.assertIn("12 moments of s03_take1.mp4, from 0.00 to 0.96 s", self.make("--look", str(out)))
        self.assertEqual(view.picture_size(out), (3 * 640 + 2 * 6, 4 * 360 + 3 * 6))
        x, y, _ = self.seen("s03", 0.96, "giant")
        last = ((2 + x) / 3, (3 + y) / 4)
        before = staged.colour_at(out, last)
        self.make()
        self.make("--look", str(out))  # with the light on now
        self.assertGreater(min(staged.colour_at(out, last)), max(before) + 20)

    def test_what_cannot_be_drawn_is_refused_in_words(self):
        for args, says in ((("s01",), "s01: no picked take"), (("s09",), "s09"), (("thumbnail",), "no picked still for the thumbnail")):
            with self.subTest(args), contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(light.main(["light.py", str(self.show), str(self.ep), *args]), 1)
                self.assertRegex(said.getvalue(), says)
        self.pick(s01=self.plain("s01", 1.5))
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(light.main(["light.py", str(self.show), str(self.ep), "s01"]), 1)
        self.assertIn("s01: the plan has no light in it that the film shows", said.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(light.main(["light.py", str(self.show)]), 2)


class Stills(Case):
    """The stills are painted without the light, and shown with it."""

    def setUp(self):
        super().setUp()
        staged.picked(self.show, self.ep)
        self.end = next(f for f in beats.stills(self.plan) if (f["shot"], f["which"]) == ("s03", "end"))

    def test_a_still_gets_its_light_and_the_others_stay_as_they_are(self):
        takes = images.load_takes(self.ep)
        for frame in beats.stills(self.plan):
            file = images.keyframe(takes, frame)
            shown = light.still(self.show, self.ep, self.lay, self.plan, frame, file)
            if frame["lit"]:
                x, y, _ = self.seen("s03", 1, "giant")
                self.assertGreater(min(staged.colour_at(shown, (x, y))), 150)
                self.assertLess(min(staged.colour_at(self.show / file, (x, y))), 120)
            else:
                self.assertEqual(Path(self.show) / shown, self.show / file)
        self.assertTrue(self.end["lit"])

    def test_the_animatic_and_the_board_show_it(self):
        found, missing = animatic.slides(self.show, self.ep, self.plan, images.load_takes(self.ep))
        self.assertEqual((missing, [p.parent.name for p in found["s03"]]), ([], ["stills", "light"]))
        rough, _ = animatic.slides(self.show, self.ep, self.plan, {"calls": []}, rough=True)
        self.assertEqual(rough["s03"][1], layout.picture(self.ep, self.end))  # the rough frame that has the light in it
        board.keyframe_board(self.show, self.ep)
        self.assertTrue((self.ep / "light" / "s03_end_try1_b4.jpg").is_file())

    def test_the_thumbnail_is_lit_last(self):
        self.plan["thumbnail"] = "s03_end"
        self.write()
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(light.main(["light.py", str(self.show), str(self.ep), "thumbnail"]), 0)
        self.assertIn("s03_end_try1_b4.jpg", said.getvalue())


if __name__ == "__main__":
    unittest.main()
