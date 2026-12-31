"""A film made upright, 9:16, from the start: its pictures are drawn and measured in that shape, and what YouTube lays over a Short stays free."""

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import assemble  # noqa: E402
import board  # noqa: E402
import cuts  # noqa: E402
import layout  # noqa: E402
import moves  # noqa: E402
import roughcut  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402
import view  # noqa: E402


def tall(plan, lay):
    """The small episode, upright: the giant stands behind the two others, further off and nearer the middle."""
    plan["settings"] = {"aspect": "9:16"}
    yard = lay["places"]["yard"]
    yard["cameras"]["main"]["shape"] = "16:9"  # as it was painted
    yard["cameras"].update({"up": {"crop": "main", "zoom": 1.3, "centre": [0.4, 0.61]},
                            "close": {"crop": "main", "zoom": 1.75, "centre": [0.395, 0.66]}})
    yard["spots"].update({"by the gate": [-0.6, 11], "in front of the gate": [0, 10.4], "by the door": [-1.9, 10], "in the doorway": [-2.5, 9.9],
                          "on the path": [-1.3, 10]})
    for man, face in (("hero", [0.5, 0.13]), ("child", [0.5, 0.13]), ("giant", [0.5, 0.13])):
        for name, pose in lay["people"][man]["poses"].items():
            pose["points"] = {**pose.get("points", {}), "face": [0.3, 0.13] if name == "bend" else face}
    for shot in plan["shots"]:
        shot["camera"] = shot["camera"].replace("main", "up")


class Case(unittest.TestCase):
    def setUp(self):
        self.addCleanup(view.shape, {})
        self.show, self.ep = staged.show(self)
        self.plan, self.lay, self.cast = staged.fresh()
        tall(self.plan, self.lay)
        self.yard = self.lay["places"]["yard"]

    def found(self):
        return layout.problems(self.show, self.lay, self.plan, self.cast)

    def expect(self, words):
        found = self.found()
        self.assertTrue(any(words in line for line in found), f"no message with {words!r}: {found}")

    def figure(self, who, name="s01"):
        return next(f for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, name)) if f["who"] == who)


class Shape(Case):
    def test_an_upright_layout_that_holds_has_no_faults(self):
        self.assertEqual(self.found(), [])

    def test_everyone_keeps_their_proportions(self):
        for aspect in ("16:9", "9:16"):
            self.plan["settings"]["aspect"] = aspect
            view.shape(self.plan)
            _, _, broad, high = self.figure("hero")["box"]
            wide, down = view.SIZE
            self.assertAlmostEqual(broad * wide / (high * down), 0.5, places=3)  # as in the hero's file, 200 by 400

    def test_the_plan_says_the_shape_whatever_was_drawn_before(self):
        view.shape({})
        self.assertEqual(view.SIZE, (1280, 720))
        self.figure("hero")
        self.assertEqual(view.SIZE, (720, 1280))
        with self.assertRaisesRegex(view.Refused, "shape"):
            view.shape({"settings": {"aspect": "4:3"}})

    def test_the_rough_frames_are_upright(self):
        out = self.ep / "drawn.jpg"
        view.rough(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s01"), out)
        self.assertEqual(view.picture_size(out), (720, 1280))
        view.lineup(self.show, self.lay, out)  # everyone in a row: that one stays wide
        self.assertEqual(view.picture_size(out), (1280, 720))

    def test_an_upright_view_of_a_picture_painted_wide_fits_it(self):
        view.shape(self.plan)
        plain = json.loads(json.dumps(self.lay))
        plain["places"]["yard"]["cameras"]["main"]["picture"] = None
        for camera in ("up", "close"):
            eye, picture = view.camera(self.yard, camera), self.ep / f"{camera}.jpg"
            view.compose(self.show, (self.show / eye["picture"], eye["part"], eye["narrow"]), [], [], picture)
            view.compose(self.show, view.backdrop(view.camera(plain["places"]["yard"], camera), self.yard), [], [], self.ep / "plain.jpg")
            for at in ((0.2, 0.3), (0.8, 0.5), (0.5, 0.75), (0.15, 0.6), (0.9, 0.9)):
                for a, b in zip(staged.colour_at(picture, at), staged.colour_at(self.ep / "plain.jpg", at)):
                    self.assertAlmostEqual(a, b, delta=14, msg=f"{camera} at {at}")

    def test_a_picture_painted_wide_is_only_seen_in_part(self):
        self.plan["shots"][0]["camera"] = "main"
        self.expect("'main' in yard has the shape 16:9: see it through a crop")

    def test_a_crop_stays_inside_the_picture(self):
        self.yard["cameras"]["up"]["centre"] = [0.05, 0.5]
        self.expect("'up' in yard looks past the edge of its picture")

    def test_an_upright_film_needs_no_upright_cut(self):
        self.lay["upright"] = 0.25
        self.expect("is made upright, so nothing is cut from its middle")

    def test_another_shape_makes_a_rough_frame_old(self):
        frame = staged.frame_of(self.plan, "s01")
        now = layout.drawn_from(self.show, self.lay, self.plan, frame)
        self.plan["settings"]["aspect"] = "16:9"
        self.assertNotEqual(now, layout.drawn_from(self.show, self.lay, self.plan, frame))


class Clear(Case):
    def test_a_face_stays_out_of_what_lies_over_a_short(self):
        self.yard["cameras"]["up"].update(zoom=1.4, centre=[0.42, 0.37])  # up: everyone sinks to the lower edge
        self.expect("the hero's face lies in the bottom 25%")
        self.yard["cameras"]["up"].update(zoom=1, centre=[0.24, 0.5])
        self.expect("face lies in the last 15% at the right")

    def test_a_blow_stays_out_of_it_too(self):
        self.lay["clear"] = {"below": 0.4, "right": 0}
        self.expect("giant.hand and hero touch in b2, but in the bottom 40%")

    def test_a_show_can_say_how_much_is_covered(self):
        self.yard["cameras"]["up"].update(zoom=1.4, centre=[0.42, 0.37])
        self.lay["clear"] = {"below": 0, "right": 0}
        self.assertFalse([line for line in self.found() if "lies in" in line])

    def test_a_wide_film_has_nothing_over_it(self):
        self.plan["settings"] = {}
        for camera in self.yard["cameras"].values():
            camera.pop("shape", None)
        self.lay["clear"] = {"below": 0.9, "right": 0.9}
        self.assertFalse([line for line in self.found() if "lies in" in line])


class Rough(Case):
    """The rough cut of an upright film."""

    def setUp(self):
        super().setUp()
        self.addCleanup(roughcut.shape, {})
        self.out = self.ep / "rough.mp4"

    def make(self):
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        return roughcut.make(self.show, self.ep, "en", self.out)

    def colours(self, at, points):
        """The colour of the film at a moment, at some points of it, in shares."""
        run = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{at:.3f}", "-i", str(self.out), "-frames:v", "1", "-vf", "scale=360:640",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        return [tuple(run[k:k + 3]) for k in (3 * (int(y * 640) * 360 + int(x * 360)) for x, y in points)]

    def test_everyone_is_where_the_layout_has_them(self):
        self.assertEqual(self.make()[0], [])
        self.assertEqual(view.picture_size(self.out), (720, 1280))
        view.shape(self.plan)
        way = moves.Way(self.lay, self.plan, self.plan["shots"][0])
        box = {f["who"]: f["box"] for f in way.people(self.show, 0)}
        points = [(box[who][0] + box[who][2] / 2, box[who][1] + box[who][3] * 0.4) for who in ("hero", "giant")]
        blue, purple = self.colours(0.05, points)
        self.assertTrue(blue[2] > blue[1] + 30, blue)
        self.assertTrue(purple[2] > purple[1] + 25 and purple[0] > purple[1] + 5, purple)

    def test_a_painted_place_lies_as_it_does_in_the_layout(self):
        """The yard was painted wide, and an upright camera looks through it. Its picture in the rough cut is the one of the layout."""
        picture = self.show / self.yard["cameras"]["main"]["picture"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "gradients=s=1280x720:c0=red:c1=blue:x0=0:y0=0:x1=1279:y1=0:d=1",
                        "-frames:v", "1", str(picture)], check=True)
        self.make()
        view.shape(self.plan)
        left, _, share = view.camera(self.yard, "up")["part"]
        wide = share * view.camera(self.yard, "up")["narrow"]
        for x, seen in zip((0.02, 0.98), self.colours(0.05, [(0.02, 0.2), (0.98, 0.2)])):
            self.assertAlmostEqual(seen[2] / (seen[0] + seen[2]), left + x * wide, delta=0.05)

    def test_its_words_stay_inside(self):
        self.plan["beats"][0]["hear"]["sounds"] = ["a very long creak of a very old gate that nobody has oiled since the last great flood"]
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        roughcut.shape(self.plan)
        shot = self.plan["shots"][0]
        way = moves.Way(self.lay, self.plan, shot)
        written = roughcut.texts(self.show, way, 0, 36, "He says a line that is quite a lot longer than an upright picture is wide")
        self.assertGreater(len(written), 5)
        for text, size, *_ in written:
            self.assertLess(len(text) * size * roughcut.LETTER, 540, text)
        heard = [(at, first, last) for _, size, _, at, first, last in written if size == 20]
        self.assertEqual(len(heard), len(set(heard)))  # nothing is written over something else

    def test_a_wide_rough_cut_is_as_it_was(self):
        roughcut.shape(self.plan)
        roughcut.shape({})
        self.assertEqual((roughcut.WIDE, roughcut.HIGH, roughcut.PLAIN, roughcut.SOFT), (960, 540, (480, 270), (320, 180)))
        self.assertEqual((assemble.WIDTH, assemble.HEIGHT), (1280, 720))


class Pack(Case):
    def test_the_pack_marks_what_lies_over_a_short(self):
        self.lay["more"] = [{"title": "The sign", "says": "It stands at the end.", "file": "cast/door.png"}]
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        layout.draw(self.show, self.ep)
        page = board.layout_pack(self.show, self.ep)
        self.assertIn('class="covered" style="--below:25%;--right:15%"', page)
        self.assertIn("No face and no blow lies where", page)
        self.assertNotIn("As a Short, 9:16", page)
        self.assertRegex(page, re.compile("<h2>The sign</h2>.*It stands at the end.", re.S))

    def test_a_wide_pack_is_as_it_was(self):
        page = board.layout_pack(self.show, self.ep)  # the files are still those of the wide film
        self.assertNotIn('class="covered"', page)



class Finished(unittest.TestCase):
    def test_the_sound_and_the_finished_film_are_checked_in_the_films_own_shape(self):
        """Whatever shape was made before: an upright film inside an upright film fits, and in a wide one it doesn't."""
        show, ep = staged.show(self)
        self.addCleanup(assemble.shape, {})
        staged.run("-f", "lavfi", "-i", "color=red:s=180x320:r=24:d=2", str(show / "up.mp4"))
        plan = {"episode": "1", "title": "T", "languages": ["en"], "settings": {"aspect": "9:16"}, "beats": [],
                "shots": [{"id": "s01", "seconds": 2, "picture": "p", "made_in": "edit", "film": {"file": "up.mp4"}}]}
        for name in ("sound", "final"):
            with self.subTest(name), mock.patch.object(cuts, "checks", return_value={"cuts": [], "settle": [], "jump": []}), \
                    mock.patch.object(assemble, "faults", side_effect=lambda *_: [(assemble.WIDTH, assemble.HEIGHT)]):
                staged.write(ep, episode=plan)
                assemble.shape({})
                self.assertEqual(stage.checks(show, ep, name, show / "up.mp4")["file"], [(1080, 1920)])
                staged.write(ep, episode={**plan, "settings": {"aspect": "16:9"}})
                with self.assertRaisesRegex(assemble.Refused, "another shape than this film"):
                    stage.checks(show, ep, name, show / "up.mp4")


if __name__ == "__main__":
    unittest.main()
