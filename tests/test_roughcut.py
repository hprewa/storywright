"""The rough cut is what a person judges the story by, so it has to show what the plan says: who is where and when, how long each shot is,
and in words whatever can't be seen yet."""

import contextlib
import io
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import assemble  # noqa: E402
import beats  # noqa: E402
import board  # noqa: E402
import images  # noqa: E402
import moves  # noqa: E402
import roughcut  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402
import view  # noqa: E402
import voices  # noqa: E402


def worth(expression, on):
    """What an expression of ffmpeg's comes to at a frame."""
    names = {"iff": lambda yes, a, b: a if yes else b, "lt": lambda a, b: a < b, "on": on}
    return eval(expression.replace("if(", "iff("), {"__builtins__": {}}, names)


class Case(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)
        self.plan, self.lay, _ = staged.fresh()
        self.shots, self.out = self.plan["shots"], self.ep / "rough.mp4"
        self.yard = self.lay["places"]["yard"]

    def silent(self):
        """Nothing is written at the top right, for a test that measures the picture there."""
        for beat in self.plan["beats"]:
            del beat["hear"]

    def make(self, lang="en"):
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        return roughcut.make(self.show, self.ep, lang, self.out)

    def way(self, n=0):
        return moves.Way(self.lay, self.plan, self.shots[n])

    def at(self, n, who, t, across=0.5, down=0.4):
        """The colour of the film where someone's drawing is at a moment of shot n: at a point of it, in shares."""
        left, top, wide, tall = next(f for f in self.way(n).people(self.show, t) if f["who"] == who)["box"]
        return self.colour(sum(s["seconds"] for s in self.shots[:n]) + t, left + across * wide, top + down * tall)

    def colour(self, seconds, x, y):
        """The colour of a small spot of the film: some of them are small in it."""
        run = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{seconds:.3f}", "-i", str(self.out), "-frames:v", "1", "-vf",
                              f"crop=6:6:iw*{x:.4f}-3:ih*{y:.4f}-3,scale=1:1:flags=area,format=rgb24", "-f", "rawvideo", "-"],
                             capture_output=True, check=True)
        return tuple(run.stdout[:3])

    def assertPurple(self, colour):
        self.assertTrue(colour[2] > colour[1] + 25 and colour[0] > colour[1] + 5, colour)

    def assertBlue(self, colour):
        self.assertTrue(colour[2] > colour[1] + 30 > colour[0] + 30, colour)


class TheFilm(Case):
    def test_it_plays_the_plan_at_its_true_length(self):
        wrong, later = self.make()
        self.assertEqual((wrong, later), ([], ["no music yet"]))
        self.assertAlmostEqual(assemble.seconds_of(self.out), 4, delta=0.1)
        self.assertEqual(roughcut.problems(self.show, self.ep, self.out), [])
        # everyone is where the layout has them, and on their way in between
        for t in (0.05, 0.75, 1.45):
            self.assertPurple(self.at(0, "giant", t))
        self.assertBlue(self.at(0, "hero", 0.05))
        self.assertGreater(self.at(1, "child", 0.05)[0], 150)  # pink, in the doorway
        there = next(f for f in self.way(1).people(self.show, 0) if f["who"] == "child")["box"]
        self.assertLess(self.colour(1.5 + 1.4, there[0] + there[2] / 2, there[1] + there[3] * 0.4)[0], 140)  # and inside by then

    def test_it_is_out_of_date_once_the_plan_or_the_layout_changes(self):
        self.make()
        self.shots[1]["does"]["giant"] = "swings and misses by a hair"
        staged.write(self.ep, episode=self.plan)
        self.assertEqual(roughcut.problems(self.show, self.ep, self.out), ["it was made before s02 changed: make it again"])
        self.shots[1]["does"]["giant"] = "swings its hand and misses"
        self.lay["people"]["hero"]["poses"]["crouch"]["tall"] = 0.5
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        self.assertEqual(roughcut.problems(self.show, self.ep, self.out), ["it was made before s02, s03 changed: make it again"])
        self.shots[0]["picture"] = "The giant grabs at the hero."  # words that nobody sees in it
        self.shots[2]["seconds"], self.lay["people"]["hero"]["poses"]["crouch"]["tall"] = 2, 0.6
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        self.assertEqual(roughcut.problems(self.show, self.ep, self.out),
                         ["it was made before s03 changed: make it again", "it is 4.0 s long; the plan says 5 s"])
        self.assertIn("has no other.mp4.json beside it", roughcut.problems(self.show, self.ep, self.ep / "other.mp4")[0])
        self.shots[2]["seconds"], self.plan["beats"][1]["effects"] = 1, [{"what": "the hit", "shape": "impact", "at": "hero"}]
        staged.write(self.ep, episode=self.plan)
        self.assertEqual(roughcut.problems(self.show, self.ep, self.out)[0], "it was made before s01, s02 changed: make it again")

    def test_another_language_leaves_it_as_it_is(self):
        film = staged.rough(self.show, self.ep)
        for line, wrong in (({"en": "He ducked."}, ["it was made before s02 changed: make it again"]), ({"en": "", "hi": "वह झुक गया।"}, [])):
            self.plan["languages"], self.shots[1]["narration"] = ["en", "hi"], line
            staged.write(self.ep, episode=self.plan)
            self.assertEqual(roughcut.problems(self.show, self.ep, film), wrong)

    def test_shots_melt_into_each_other_as_planned(self):
        self.shots[1].update(transition="dissolve", transition_seconds=0.5)
        self.shots[2].update(transition="dip", transition_seconds=0.5)
        self.assertEqual(self.make()[0], [])
        self.assertAlmostEqual(assemble.seconds_of(self.out), 4, delta=0.1)
        self.assertEqual([roughcut.melts(self.plan, n) for n in range(3)], [(0, 6), (6, 0), (0, 0)])
        self.assertLess(sum(self.colour(3, 0.9, 0.1)), 40)

    def test_an_effect_is_there_when_its_beat_is(self):
        self.make()
        self.assertPurple(self.at(0, "giant", 0.05, down=0.5))
        self.assertGreater(min(self.at(2, "giant", 0.95, down=0.5)[:2]), 190)  # the light on its chest

    def sky(self, n):
        """The points of the sky on the right, from 0 to 255, in the n-th frame of the film."""
        run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(self.out), "-frames:v", "1", "-vf",
                              f"select='eq(n,{n})',crop=iw*0.2:ih*0.4:iw*0.8:ih*0.05,scale=96:54:flags=area,format=gray", "-f", "rawvideo", "-"],
                             capture_output=True, check=True)
        self.assertEqual(len(run.stdout), 96 * 54)
        return run.stdout

    def test_a_blow_is_ink_and_paper_and_its_flash_goes_on_after_the_cut(self):
        self.silent()
        self.plan["beats"][1]["effects"] = [{"what": "the hit", "shape": "impact", "at": "hero"},
                                            {"what": "the burst", "shape": "flash", "at": "hero", "seconds": 0.5, "colour": "#ffffff"}]
        self.assertEqual(self.make()[0], [])
        dark = [sum(point < 60 for point in self.sky(n)) for n in range(33, 37)]
        self.assertEqual((dark[0], dark[3]), (0, 0))
        self.assertTrue(min(dark[1:3]) > 300, dark)  # both frames have the lines that rush at it, the last one of the shot too
        first, later, gone = (sum(self.sky(n)) / 96 / 54 for n in (36, 40, 50))
        self.assertGreater(first, 250)
        self.assertTrue(first > later + 8 > gone + 16, (first, later, gone))

    def test_whoever_comes_nearer_passes_in_front(self):
        self.shots[0].update(beats=["b1", "b2"], beat_times=[0.3, 1.2])
        for n, hero in enumerate(([0, 14], [0, 8])):
            for who, at in (("hero", hero), ("giant", [0.33, 11])):  # one of its legs is right in front of the camera
                self.plan["beats"][n]["who"][who].update(at=at, pose="stand")
            del self.plan["beats"][n]["who"]["child"]
            self.plan["beats"][n].pop("contact", None)
        self.plan["beats"][2]["who"].pop("child")
        self.plan["beats"][3]["who"].pop("child")
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        way, tmp = self.way(), self.ep / "clip.mp4"
        clip = roughcut.Clip(self.show, way, 0, 0, self.ep)
        shadow = self.ep / "shadow.raw"
        shadow.write_bytes(roughcut.shaded())
        clip.make([("s01", 18, "white", "x=0:y=0", 0, clip.long)], shadow, tmp)
        self.out = tmp
        self.assertPurple(self.at(0, "hero", 0.05, 0.5, 0.5))
        self.assertBlue(self.at(0, "hero", 1.45, 0.5, 0.5))

    def test_the_light_turns_in_it_as_in_the_film(self):
        self.plan, self.lay = staged.dusk(self.show, self.ep)
        self.silent()
        self.assertEqual(self.make()[0], [])
        blue = [self.colour(at, 0.9, 0.1)[2] for at in (0.1, 0.45, 1.2, 1.45)]
        self.assertAlmostEqual(blue[0], blue[1], delta=4)
        for now in blue[2:]:
            self.assertAlmostEqual(now, blue[0] / 2, delta=8)

    def test_a_layout_that_is_broken_is_no_film(self):
        self.plan["beats"][0]["who"]["hero"]["at"] = "on the moon"
        with self.assertRaises(images.Refused) as e:
            self.make()
        self.assertIn("there is no spot 'on the moon'", str(e.exception))


class TheCamera(Case):
    def test_a_course_is_told_in_straight_pieces(self):
        values = [moves.course((0, 700, 200), (0, 2, 5), n / 24) for n in range(121)]
        told = roughcut.numbers(values, start=30)
        self.assertLessEqual(max(abs(worth(told, n + 31) - v) for n, v in enumerate(values)), roughcut.OFF + 0.06)
        self.assertLess(told.count("if("), 60)
        self.assertEqual((roughcut.numbers([4, 4, 4]), roughcut.numbers([4])), ("4.0", "4.0"))

    def test_it_looks_a_little_past_a_picture_and_then_a_lot(self):
        main = view.camera(self.yard, "main")
        for turn, past in ((0, False), (4, False), (40, True)):
            eyes = [main, {**main, "heading": turn}]
            chain, size, boxes, beyond = roughcut.painted(main, eyes, (1280, 720))
            self.assertEqual((beyond, "mirror" in chain, "geq" in chain), (past, turn == 4, past), turn)
            left, top, right, bottom = boxes[0]
            self.assertTrue(left <= 0.5 and top <= 0.5 and right >= size[0] - 0.5 and bottom >= size[1] - 0.5, boxes[0])

    def test_where_a_place_has_no_picture_its_plain_shapes_are_seen(self):
        self.silent()
        staged.run("-f", "lavfi", "-i", "color=red:s=1280x720", "-frames:v", "1", self.show / "cast" / "yard.jpg")
        self.yard["cameras"]["round"] = {**self.yard["cameras"]["main"], "heading": 75, "picture": None}
        self.shots[0].update(camera=["main", "round"], reacts_to="the giant")
        self.make()
        red = lambda t, x: (lambda c: c[0] > 180 and c[2] < 80)(self.colour(t, x, 0.1))  # noqa: E731
        self.assertEqual([red(0.05, 0.1), red(0.05, 0.9)], [True, True])
        self.assertEqual([red(0.45, 0.05), red(0.45, 0.95)], [True, False])  # it has turned to the right, past the edge of the picture
        self.assertFalse(red(1.45, 0.5))
        sky = view.backdrop(self.way().eye(1.45), self.yard, (32, 18)).data[4 * (2 * 32 + 16):][:3]
        for a, b in zip(self.colour(1.45, 0.52, 0.12), sky):
            self.assertAlmostEqual(a, b, delta=14)


class TheWords(Case):
    def said(self, n=0, news=()):
        return roughcut.captions(self.show, self.way(n), news)

    def test_only_what_cannot_be_seen_is_said(self):
        self.assertEqual(self.said(0), [("the hero: lifts his stick", 0, 1.5)])  # the child runs, and the giant strides and bends
        self.assertEqual(self.said(1), [("the giant: swings its hand and misses", 0, 1.5)])  # he crouches and the child goes in, but its hand stays
        self.assertEqual(self.said(2), [])

    def test_they_take_turns_two_at_a_time(self):
        self.shots[0]["beats"] = ["b1", "b1"]
        self.shots[0]["camera_move"] = "shakes at every step"
        self.assertEqual(self.said(0, ["the giant: a stand-in"]), [
            ("the giant: a stand-in", 0, 0.5), ("the camera: shakes at every step", 0, 0.5), ("the hero: lifts his stick", 0.5, 1),
            ("the child: runs for the doorway", 0.5, 1), ("the giant: strides in and grabs at the hero", 1, 1.5)])

    def test_nobody_is_spoken_of_once_they_are_gone(self):
        self.shots[1]["beats"] = ["b2", "b2"]
        self.yard["cameras"]["gone"] = {**self.yard["cameras"]["main"], "heading": 80, "picture": None}
        self.shots[1]["camera"] = ["main", "gone"]
        said = self.said(1)
        self.assertEqual(len(said), 3)
        self.assertLess(max(end for _, _, end in said), 1.1)

    def test_all_who_are_not_painted_yet_share_one_caption(self):
        self.assertEqual([roughcut.waiting(names) for names in ([], ["the cat"], ["the cat", "the dog"])],
                         [[], ["the cat: a stand-in, not painted yet"], ["stand-ins, not painted yet: the cat, the dog"]])

    def test_the_captions_keep_clear_of_everyone(self):
        """They stood at the bottom left, whatever was there: over the feet of two who had just thrown somebody, and nobody saw them do it."""
        way = self.way(0)
        clip = roughcut.Clip(self.show, way, 0, 0, self.ep)
        written = roughcut.texts(self.show, way, 0, clip.long, "He lifts his stick.")

        def where(*boxes):
            clip.people = [[{"box": box, "points": {}} for box in boxes]] * clip.long
            return next(at for text, _, _, at, *_ in roughcut.over(written, clip, 0) if text.startswith("the hero:"))
        self.assertEqual(where(), "x=16:y=h-th-56")  # above the line that is said
        self.assertEqual(where((0.1, 0.5, 0.1, 0.4)), "x=w-tw-16:y=h-th-56")
        self.assertEqual(where((0.1, 0.5, 0.1, 0.4), (0.8, 0.5, 0.1, 0.4)), "x=16:y=84")  # below the shot's number and the sounds
        self.assertEqual(where((0.1, 0.1, 0.1, 0.8), (0.8, 0.5, 0.1, 0.4)), "x=w-tw-16:y=84")
        self.assertEqual(where((0, 0, 1, 1)), "x=16:y=h-th-56")  # no place is better than another
        everyone = [{"box": (0, 0.6, 1, 0.4), "points": {}}, {"box": (0, 0, 1, 0.6), "points": {"face": [0.1, 0.18]}}]
        clip.people = [everyone] * clip.long
        self.assertEqual(roughcut.over(written, clip, 0)[2][3], "x=w-tw-16:y=84")  # a face counts for more than a sleeve
        self.shots[0]["does"]["hero"] = "lifts his stick high over his head and shakes it at whoever comes in by the gate"
        written = roughcut.texts(self.show, self.way(0), 0, clip.long, "")
        clip.people = [[{"box": (0, 0.6, 1, 0.4), "points": {}}]] * clip.long
        lines = [(at, text) for text, _, colour, at, *_ in roughcut.over(written, clip, 0) if colour == "0xffe08a"]
        self.assertEqual([at for at, _ in sorted(lines)], ["x=16:y=121", "x=16:y=84"])
        self.assertTrue(dict(lines)["x=16:y=84"].startswith("the hero: lifts"))  # its first line is the upper one

    def test_a_line_is_written_and_said_by_a_temporary_voice(self):
        self.plan["languages"] = ["en", "hi"]
        self.shots[1]["narration"] = {"en": "He ducked.", "hi": "वह झुक गया।"}
        self.plan["beats"][2]["hear"]["line"] = "He ducked."
        wrong, later = self.make()
        self.assertEqual(wrong, [])
        if roughcut.speaks():
            self.assertEqual(later, ["no music yet"])
            loud = [self.loudness(at) for at in (0.5, 1.8, 3.4)]
            self.assertGreater(loud[1], -45)
            self.assertLess(max(loud[0], loud[2]), -80)
        self.assertEqual(roughcut.make(self.show, self.ep, "hi", self.out), ([], [
            "s02: there is no temporary voice for its line, so it is only written", "no music yet"]))

    def loudness(self, at):
        log = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(at), "-t", "0.4", "-i", str(self.out), "-af", "volumedetect", "-f", "null", "-"],
                             capture_output=True, text=True).stderr
        return float(re.search(r"max_volume: (-?[\d.]+|-inf) dB", log).group(1))

    @unittest.skipUnless(roughcut.speaks(), "this ffmpeg can't say a line")
    def test_a_voice_that_is_too_slow_speaks_faster(self):
        out = Path(roughcut.said("The giant came down the hill and over the wall.", True, 1.8, self.ep / "line.wav"))
        self.assertTrue(1 < voices.length(out.read_bytes()) <= 1.8)


class ThePage(Case):
    def page(self):
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        return board.rough_page(self.show, self.ep, staged.rough(self.show, self.ep))

    def test_it_asks_plain_questions_beside_the_film(self):
        page = self.page()
        for words in ("Does the story read?", "Does everyone do something in every shot?", "Is anything too long, too short or in the wrong place?",
                      "Does the fight go both ways?", 'type: "video/mp4"', "The automatic checks pass", "3 shots, 4 s",
                      "Spent so far: $0.00 of $15.00", "<dt>The giant</dt><dd>swings its hand and misses</dd>",
                      "<tr><td>s02</td><td>ducks under the hand</td><td>swings its hand and misses</td></tr>"):
            self.assertIn(words, page)
        self.assertEqual(page.count("data:image/jpeg"), 9)
        self.assertEqual(re.findall(r'(?:src|href)="(?!data:)', page), [])  # one file, that needs no other
        self.assertNotIn("Not painted yet", page)

    def test_a_fight_shows_what_each_side_does(self):
        def rows():
            return re.findall(r"<tr>(.*?)</tr>", "".join(board.exchange(self.lay, self.plan)))
        head = "<th></th><th>The hero</th><th>The giant</th>"
        self.assertEqual(rows()[0], head)
        del self.plan["fight"]["sides"]  # it needn't say who is on which side
        self.shots[2].update(cast=["hero"], threat_seen="its shadow")
        del self.shots[2]["does"]
        self.assertEqual([rows()[0], rows()[-1]], [head, "<td>s03</td><td>–</td><td>its shadow</td>"])

    def test_a_fight_shows_who_is_ahead(self):
        for beat, who in zip(self.plan["beats"], ("giant", None, "nobody", "hero")):
            beat.update({"ahead": who} if who else {})
        self.shots[1]["beats"] = ["b2", "b3", "b4"]
        self.shots[2]["beats"] = ["b4", "b4"]
        last = re.findall(r">([^<]*)</t[hd]></tr>", "".join(board.exchange(self.lay, self.plan)))
        self.assertEqual(last, ["Who is ahead", "The giant", "Nobody, then The hero", "The hero"])

    def test_a_friend_who_fights_too_stands_on_the_side_of_the_hero(self):
        """One hero was knocked down and another fought on, and the page had nothing to say of that side for seven shots."""
        for beat, who in zip(self.plan["beats"], ("giant", "child", "child", "hero")):
            beat["ahead"] = who
        rows = re.findall(r"<tr>(.*?)</tr>", "".join(board.exchange(self.lay, self.plan)))
        self.assertEqual([rows[0], rows[2], rows[3]], [
            "<th></th><th>The hero and the child</th><th>The giant</th><th>Who is ahead</th>",
            "<td>s02</td><td>The hero ducks under the hand; the child slips inside</td><td>swings its hand and misses</td><td>The child</td>",
            "<td>s03</td><td>The hero gets up and grins</td><td>stumbles back, holding its chest</td><td>The hero</td>"])

    def test_there_is_one_list_of_questions(self):
        """Two boxes had the same heading, and each its own question 1."""
        self.lay.update(ask=["Is the giant too tall?"], answers={"Same size": "shot 2"})
        page = self.page()
        self.assertEqual(page.count("What you decide"), 1)
        self.assertIn("<li>Does the fight go both ways?</li><li>Is the giant too tall?</li>", page)
        self.assertIn("<b>Same size:</b> shot 2", page)

    def test_what_is_not_painted_is_counted_where_it_is_long(self):
        """A hundred lines, one for every pose and every camera, stood between the questions and the shots."""
        def said():
            staged.write(self.ep, episode=self.plan, layout=self.lay)
            return board.unpainted(self.show, self.ep, self.plan, images.cast_of(self.show))
        self.assertEqual(said(), [])
        poses, cameras = self.lay["people"]["hero"]["poses"], self.lay["places"]["yard"]["cameras"]
        poses.update({f"leap {n}": {"stand_in": "person"} for n in range(3)})
        self.assertEqual(said(), ["The hero, 'leap 0', 'leap 1' and 'leap 2': stand-ins."])
        poses["leap 3"] = {"stand_in": "person"}
        del cameras["main"]["picture"]
        self.assertEqual(said(), ["The hero, 4 poses: stand-ins.", "The yard, seen from 'main': plain shapes."])

    def test_only_a_fight_is_asked_about(self):
        del self.plan["fight"]
        page = self.page()
        self.assertNotIn("Does the fight go both ways?", page)
        self.assertNotIn("The fight, both ways", page)

    def test_it_says_what_is_wrong_and_what_is_not_painted(self):
        del self.shots[2]["does"]
        for pose in self.lay["people"]["giant"]["poses"].values():
            del pose["file"]
            pose["stand_in"] = "person"
        (self.show / "cast" / "faces" / "giant_angry.png").unlink()
        page = self.page()
        self.assertIn("s03: the giant and the hero are in the picture with nothing to do", page)
        self.assertIn("No sheet yet, so a stand-in: the giant.", page)
        self.assertIn("Faces that are on no sheet yet: the giant angry.", page)

    def test_the_command_writes_it(self):
        film, out = staged.rough(self.show, self.ep), self.ep / "rough.html"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(board.main(["board.py", "roughcut", str(self.show), str(self.ep), str(film), str(out)]), 0)
            self.assertEqual(board.main(["board.py", "roughcut", str(self.show), str(self.ep), str(out)]), 2)
            self.assertEqual(board.main(["board.py", "roughcut", str(self.show), str(self.ep), "gone.mp4", str(out)]), 1)
        self.assertIn("the rough cut</h1>", out.read_text())


class TheCommand(Case):
    def test_it_makes_the_film_and_opens_the_way_to_the_stills(self):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(roughcut.main(["roughcut.py", str(self.show), str(self.ep), "en", str(self.out)]), 0)
        self.assertIn("ok: it plays as the plan says, and every move is planned", said.getvalue())
        for name in ("beats", "layout", "roughcut"):
            stage.approve(self.show, self.ep, name, "Fine.", self.out if name == "roughcut" else None)
        stage.need(self.show, self.ep, "keyframes", "s01")
        self.assertEqual(json.loads((self.ep / "takes.json").read_text())["calls"], [])  # and it cost nothing

    def test_it_says_what_the_plan_leaves_out(self):
        del self.shots[1]["does"]
        staged.write(self.ep, episode=self.plan)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(roughcut.main(["roughcut.py", str(self.show), str(self.ep), "en", str(self.out)]), 1)
        self.assertIn("s02: the child, the giant and the hero are in the picture with nothing to do", said.getvalue())
        self.assertEqual(beats.does(self.shots[1], "hero"), "")


if __name__ == "__main__":
    unittest.main()
