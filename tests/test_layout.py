"""The layout is what every picture is made from and measured against, so its faults are planted here and must be found."""

import base64
import copy
import json
import math
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as xml
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import animatic  # noqa: E402
import beats  # noqa: E402
import board  # noqa: E402
import budget  # noqa: E402
import episode  # noqa: E402
import images  # noqa: E402
import keyframes  # noqa: E402
import layout  # noqa: E402
import scale  # noqa: E402
import setmap  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402
import takes as takes_  # noqa: E402
import view  # noqa: E402


def pixels(path, wide=1280, high=720):
    """The picture as a function of (across, down), in shares of it, that gives a colour."""
    data = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={wide}:{high}", "-frames:v", "1", "-f", "rawvideo",
                           "-pix_fmt", "rgba", "-"], capture_output=True, check=True).stdout
    return lambda x, y: tuple(data[(round(y * high) * wide + round(x * wide)) * 4:][:4])


class Case(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)
        self.plan, self.lay, self.cast = staged.fresh()
        self.yard = self.lay["places"]["yard"]

    def expect(self, words, find=layout.problems):
        found = find(self.show, self.lay, self.plan, self.cast)
        self.assertTrue(any(words in line for line in found), f"no message with {words!r}: {found}")

    def box(self, who, name="s01"):
        return next(f["box"] for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, name)) if f["who"] == who)

    def draw(self, name):
        out = self.ep / "drawn.jpg"
        view.rough(self.show, self.lay, self.plan, staged.frame_of(self.plan, name), out)
        return pixels(out)


class PlantedFaults(Case):
    def test_a_layout_that_holds_has_no_faults(self):
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])

    def two_places(self):
        """The last shot begins in the yard and ends in a garden, which has a camera of its own."""
        self.lay["places"]["garden"] = {**copy.deepcopy(self.yard), "name": "the garden"}
        self.lay["places"]["garden"]["cameras"]["gate"] = self.lay["places"]["garden"]["cameras"].pop("main")
        self.plan["beats"][3]["place"] = "garden"
        self.plan["shots"][2]["camera"] = ["main", "gate"]

    def test_a_shot_can_end_in_another_place_with_a_camera_of_that_place(self):
        self.two_places()
        self.assertFalse([p for p in layout.problems(self.show, self.lay, self.plan, self.cast) if "there is no camera" in p])
        self.plan["shots"][2]["camera"] = ["main", "low down"]
        self.expect("there is no camera 'low down' in garden")

    def test_the_light_of_another_place_is_not_a_turn_of_the_light(self):
        self.two_places()
        self.plan["beats"][3]["light"] = "cold blue storm light"
        by_id = {b["id"]: b for b in self.plan["beats"]}
        self.assertEqual(layout.turning(self.show, self.lay, self.plan["shots"][2], by_id), [])
        yard, garden = self.yard, self.lay["places"]["garden"]
        self.assertEqual(view.travel(yard, "main", "gate", into=garden), "moves slowly")
        self.assertEqual(view.travel(yard, "main", "main", into=yard), "")

    def test_the_empty_corner_under_a_wing_is_nobody(self):
        wings = view.Layer((600, 600))  # spread wide, high above a thin body
        wings.shape([(0, 0), (1, 0), (1, 0.2), (0, 0.2)], "#7a52b8")
        wings.shape([(0.4, 0.2), (0.6, 0.2), (0.6, 1), (0.4, 1)], "#7a52b8")
        staged.save(wings, self.show / "cast" / "giant_wings.png")
        self.lay["people"]["giant"]["poses"]["wings"] = {"file": "cast/giant_wings.png", "looks": "left"}
        self.yard["cameras"]["under"] = {"crop": "main", "zoom": 3.4, "centre": [0.5, 0.7]}
        shot = self.plan["shots"][2]
        shot.update(cast=["hero"], camera="under", poses={"giant": "wings"})
        self.yard["spots"]["by the door"] = [0, 10]
        line = "s03 end: giant is in the picture but not in the shot's cast"
        self.assertFalse([p for p in layout.problems(self.show, self.lay, self.plan, self.cast) if line in p])
        self.yard["cameras"]["under"]["centre"] = [0.64, 0.7]  # its body, now
        self.expect(line)

    def test_a_head_that_fills_a_close_up_is_in_it(self):
        self.yard["cameras"]["under"] = {"crop": "main", "zoom": 7, "centre": [0.6, 0.7]}  # an eighth of it is the giant
        self.plan["shots"][1]["camera"] = "under"
        giant = next(f for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s02")) if f["who"] == "giant")
        self.assertLess(view.seen(self.show, giant), 0.2)
        self.assertFalse([p for p in layout.problems(self.show, self.lay, self.plan, self.cast) if "s02: giant is in its cast, but in neither" in p])

    def test_everything_a_beat_names_is_in_the_layout(self):
        hero = self.plan["beats"][0]["who"]["hero"]
        for key, wrong, words in (("at", "on the moon", "b1: there is no spot 'on the moon' in yard"), ("pose", "fly", "b1: hero has no pose 'fly'"),
                                  ("faces", "backwards", "b1: hero faces 'backwards'"),
                                  ("face", "bored", "b1: hero's face 'bored' is on no sheet: draw it first")):
            was, hero[key] = hero[key], wrong
            self.expect(words)
            hero[key] = was
        self.plan["beats"][3]["place"] = "moon"
        self.expect("b4: the layout has no place 'moon'")

    def test_a_face_may_wait_for_its_sheet_until_something_is_painted(self):
        """Nothing is paid for before the rough cut is approved, and a sheet is. tools/keyframes.py asks for it before the first still."""
        (self.show / "cast" / "faces" / "giant_shocked.png").unlink()
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])
        self.assertIn("not made yet", board.layout_pack(self.show, self.ep))

    def test_a_thing_has_no_face(self):
        """A tree that falls is in the cast, to be moved like everyone else: its face stood on the list of those to be drawn."""
        for beat in self.plan["beats"]:
            beat["who"]["giant"]["face"] = "none"
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])
        staged.write(self.ep, episode=self.plan)
        page = board.layout_pack(self.show, self.ep)
        self.assertNotIn("face: none", page)
        self.assertNotIn("<b>None</b>", page)

    def test_everyone_has_a_height_and_a_picture(self):
        del self.lay["people"]["hero"]["tall"]
        self.expect("hero: needs a height")
        self.lay["people"]["hero"].update(tall=1.2)
        self.lay["people"]["hero"]["poses"]["crouch"]["file"] = "cast/gone.png"
        self.expect("hero: no picture cast/gone.png for the pose 'crouch'")
        del self.lay["landmark"]["tall"]
        self.expect("the landmark needs its height")

    def test_a_shot_uses_a_camera_that_is_there(self):
        self.plan["shots"][0]["camera"] = "drone"
        self.expect("s01: there is no camera 'drone' in yard")

        self.plan["shots"][0]["camera"] = ["main", "attic"]
        self.expect("s01: there is no camera 'attic' in yard")
        self.plan["shots"][0]["camera"] = ["main", "close"]
        self.assertEqual(layout.misplaced(self.show, self.lay, self.plan, self.cast), [])

    def test_a_pose_holds_what_the_beat_says(self):
        """The flute was in his hands on the continuity sheet and at his waist in the picture: an old pose, seen from behind."""
        poses = self.lay["people"]["hero"]["poses"]
        poses["stand"]["props"] = {"stick": "in his belt"}
        self.expect("s02 end: the hero's pose 'crouch' doesn't say where its picture has the stick")  # once one of them says so, all do
        poses["crouch"]["props"] = {"stick": "in his belt"}
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])
        poses["raise"] = {"file": "cast/hero.png", "looks": "right", "props": {"stick": "in his hand"}}
        self.plan["shots"][1]["poses"] = {"hero": "raise"}
        self.expect("s02 start: the hero has the stick in his hand in the pose 'raise', but in his belt in b2")

    def test_nobody_is_named_who_is_not_in_the_picture(self):
        """Only a monster's shadow was to be seen, and the words had the monster in them: a model paints whatever is named."""
        words = "s01 start: its words name the giant, but it shows nothing of them"
        self.yard["cameras"]["his"] = {"crop": "main", "zoom": 8, "centre": [0.3245, 0.77]}  # the hero and nobody else
        self.plan["shots"][0]["camera"], shows = ["his", "main"], self.plan["shots"][0].setdefault("shows", {})
        found = lambda: "\n".join(layout.problems(self.show, self.lay, self.plan, self.cast))  # noqa: E731
        self.assertIn(words, found())
        shows["start"] = "The hero hears the gate."
        self.assertNotIn("its words name", found())
        shows["start"] = "The giant's shadow falls over the hero."
        self.assertIn(words, found())  # nothing of it is drawn
        self.plan["beats"][0]["effects"] = [{"what": "the giant's shadow", "shape": "shade", "at": "hero", "size": 1.5, "of": "giant"}]
        self.assertNotIn("its words name", found())  # now its shadow is
        self.lay["people"]["giant"]["also"], shows["start"] = ["the monster"], "The Monster comes, and the friends see it."
        self.assertIn("s01 start: its words name the monster, but", found())
        for who in ("hero", "child"):  # one of the two is in the picture, and that will do
            self.lay["people"][who]["also"] = ["the friends"]
        self.assertNotIn("the friends, but", found())
        self.plan["shots"][0]["still_prompt"] = "The child is behind the wall."
        self.assertIn("s01 start: its words name the child and the monster, but it shows nothing of them", found())

    def test_someone_far_off_does_not_seem_to_touch(self):
        """A monster far out over the river was drawn so that its head seemed to touch the hero on his roof."""
        words = "s01 start: the giant is 30 m away and the hero 10 m, but it seems to touch them"
        for at, pose, seems in (([-3.3, 30, 3], {"flies": True}, True), ([12, 30, 3], {"flies": True}, False), ([-3.3, 30], {}, False)):
            self.yard["spots"]["over the hill"] = at  # the last time its feet are on the ground, where anyone can see how far off it is
            self.lay["people"]["giant"]["poses"]["fly"] = {"file": "cast/giant.png", "looks": "left", **pose}
            self.plan["beats"][0]["who"]["giant"].update(at="over the hill", pose="fly")
            found = layout.problems(self.show, self.lay, self.plan, self.cast)
            self.assertEqual(any(words in line for line in found), seems, (at, found))

    def test_whoever_is_in_a_picture_is_in_the_shots_cast(self):
        self.plan["shots"][0]["cast"].remove("child")
        self.expect("s01 start: child is in the picture but not in the shot's cast, so their sheet won't be sent")
        self.plan["shots"][2]["cast"].append("child")
        self.expect("s03: child is in its cast, but in neither of its pictures")

    def test_a_contact_touches(self):
        self.yard["spots"]["in front of the gate"] = [1.5, 10.6]
        self.expect("s01 end: giant.hand and hero touch in b2, but they are apart in the picture")

    def test_nobody_is_too_small_to_see(self):
        self.lay["people"]["hero"]["tall"] = 0.4
        self.expect("s01 start: hero is only 5% of the picture's height, too small to see on a phone")

    def test_something_of_the_threat_is_in_a_picture_of_every_shot_of_a_fight(self):
        """A plan said "its dark beam, straining against his", and the picture had no beam in it."""
        shot, beat = self.plan["shots"][1], self.plan["beats"][2]
        self.yard["cameras"]["tight"] = {"crop": "main", "zoom": 4, "centre": [0.32, 0.77]}
        self.yard["spots"]["in front of the gate"] = [9, 12]
        shot.update(cast=["hero"], camera="tight", threat_seen="its shadow falls over him")
        words = "s02: it should show 'its shadow falls over him', but nothing of the giant is in either of its pictures"
        self.expect(words)
        beat["effects"] = [{"what": "its shadow", "shape": "shade", "at": [9, 12], "size": 2, "colour": "#000000", "of": "giant"}]
        self.expect(words)  # drawn, but out of the picture
        beat["effects"][0].update(at=[-9, 30], size=1)
        self.expect(words)  # in the picture, but a speck
        beat["effects"][0].update(at="by the door", size=2)
        self.assertEqual([line for line in layout.problems(self.show, self.lay, self.plan, self.cast) if "either of its pictures" in line], [])
        beat["effects"][0].pop("of")  # a shadow of nobody's
        self.expect(words)

    def test_each_side_of_a_fight_keeps_its_side(self):
        self.yard["spots"]["by the door"] = [4, 10]
        self.expect("s01 start: hero belongs on the left of giant, and is on the right")

    def test_a_cut_at_one_moment_changes_the_view(self):
        self.yard["cameras"]["close"]["zoom"] = 1.1
        self.expect("s02 start: nearly the same view of the same moment as the shot before")

    def test_the_first_view_of_a_place_shows_everyone_in_it(self):
        self.yard["cameras"]["main"] = {**self.yard["cameras"]["main"], "crop": "all", "zoom": 1.9, "centre": [0.75, 0.55]}
        self.yard["cameras"]["all"] = staged.fresh()[1]["places"]["yard"]["cameras"]["main"]
        words = "s01: opens on yard without child, so the viewer won't know where they are"
        self.expect(words)
        self.plan["shots"][1]["link"] = "The giant's shadow passes over the child."
        self.assertFalse(any(words in line for line in layout.problems(self.show, self.lay, self.plan, self.cast)))

    def test_there_is_room_for_an_upright_cut(self):
        self.lay["upright"] = 0.45
        self.expect("s01 start: hero stands 32% across the picture, so an upright cut has no room round them")

    def test_the_command_refuses_a_plan_with_faults_of_its_own(self):
        self.plan["beats"][0].pop("light")
        staged.write(self.ep, episode=self.plan)
        self.assertEqual(layout.main(["layout.py", "check", str(self.show), str(self.ep)]), 1)
        with self.assertRaises(images.Refused):
            layout.opened(self.show, self.ep)


class Upright(Case):
    """A Short is cut from the middle of the pictures, 9:16. In four pictures of a fight the boy stood outside it, and only an old rule, that he
    stay a quarter of the width from the edges, had looked: a vertical crop lost him."""

    def setUp(self):
        super().setUp()
        self.lay["upright"] = 0.25
        self.yard["cameras"]["wide"] = {"at": [0, 0, 1.4], "heading": 0, "lens": 0.9, "horizon": 0.6}

    def found(self):
        return [line for line in layout.problems(self.show, self.lay, self.plan, self.cast) if "upright" in line]

    def wider(self):
        self.yard["cameras"]["close"]["centre"] = [0.4, 0.62]
        for shot in self.plan["shots"]:
            shot["camera"] = "wide" if shot["camera"] == "main" else shot["camera"]

    def test_whoever_a_picture_is_about_is_in_it(self):
        words = "an upright cut would lose the hero: keep them between 34% and 66% across the picture, or bring the camera round behind them"
        self.assertEqual([line for line in self.found() if "s01" in line or "s03" in line][:2], [f"s01 start: {words}", f"s01 end: {words}"])
        self.wider()
        self.assertEqual(self.found(), [])
        del self.lay["upright"]
        self.plan["shots"][0]["camera"] = "main"
        self.assertEqual(self.found(), [])  # nobody will cut one

    def test_half_of_someone_is_not_enough(self):
        self.wider()
        for x, whole in ((-2.75, True), (-3.1, False)):  # his middle is inside the cut both times
            self.yard["spots"]["by the door"] = [x, 10]
            self.assertEqual("s01 start: an upright cut would keep only" not in "\n".join(self.found()), whole, (x, self.box("hero")))

    def test_someone_broader_than_the_cut_is_in_it_with_their_face(self):
        self.wider()
        self.plan["shots"][2]["cast"] = ["giant", "hero"]
        self.yard["cameras"]["near"] = {"crop": "wide", "zoom": 2.6, "centre": [0.65, 0.45]}
        self.plan["shots"][2]["camera"] = "near"
        broad = next(f["box"][2] for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s03_end")) if f["who"] == "giant")
        self.assertGreater(broad, 9 / 16 / view.ASPECT)
        for face, inside in (([0.5, 0.12], True), ([0.02, 0.12], False)):
            self.lay["people"]["giant"]["poses"]["stand"]["points"]["face"] = face
            self.assertEqual("s03 end: an upright cut would lose the giant" not in "\n".join(self.found()), inside, face)

    def test_a_camera_that_goes_from_one_to_another_says_whom_each_picture_is_about(self):
        self.wider()
        self.yard["cameras"]["his"] = {"crop": "wide", "zoom": 1.6, "centre": [0.6, 0.6]}  # the giant's half of the yard
        self.plan["shots"][2]["camera"] = ["wide", "his"]
        self.assertEqual({line.partition(":")[0] for line in self.found()}, {"s03 end"})
        self.plan["shots"][2]["about"] = {"end": "giant"}
        self.assertEqual(self.found(), [])
        self.plan["shots"][2]["about"] = {"finish": "giant", "end": "nobody"}
        faults = "\n".join(beats.problems(self.plan))
        self.assertIn("s03: 'about' says whom 'finish' is about, which is no picture of it", faults)
        self.assertIn("s03: 'about' names nobody, who is not in the shot", faults)

    def test_two_who_touch_do_it_in_the_cut(self):
        self.wider()
        self.lay["people"]["giant"]["poses"]["bend"]["points"]["hand"] = [0.96, 0.5]
        self.plan["beats"][1]["contact"] = [["giant.hand", "giant"]]
        self.assertIn("s02 start: giant.hand and giant touch in b2, but outside the upright cut", "\n".join(self.found()))

    def test_each_side_of_a_fight_shows_its_face_in_the_cut(self):
        self.wider()
        self.yard["spots"]["by the gate"], self.yard["spots"]["in front of the gate"] = [6, 11], [6, 11]
        self.assertIn("s01: the giant's face is in its pictures, but in no upright cut of them", "\n".join(self.found()))

    def test_something_of_the_threat_is_in_the_cut_of_every_shot(self):
        self.wider()
        self.yard["cameras"]["tight"] = {"crop": "wide", "zoom": 4, "centre": [0.3785, 0.68]}  # the hero alone
        self.yard["spots"]["in front of the gate"] = [9, 12]
        shot, beat = self.plan["shots"][1], self.plan["beats"][2]
        shot.update(cast=["hero"], camera="tight")
        beat["effects"] = [{"what": "its shadow", "shape": "shade", "at": [-1.1, 10], "size": 1, "colour": "#000000", "of": "giant"}]
        self.lay["people"]["giant"]["name"] = "the ogre"
        words = "s02: an upright cut would show nothing of the ogre in either of its pictures"
        self.assertIn(words, "\n".join(self.found()))
        beat["effects"][0]["at"] = "by the door"
        self.assertNotIn(words, "\n".join(self.found()))

    def test_the_thumbnail_works_upright_too(self):
        self.wider()
        self.yard["cameras"]["poster"] = {"crop": "wide", "zoom": 1.9, "centre": [0.42, 0.6]}
        self.plan["thumbnail"] = {"beat": "b4", "camera": "poster", "cast": ["hero", "giant"], "shows": "The hero stands up to the giant."}
        self.assertIn("the thumbnail: the giant's face is in it, but not in its upright cut", "\n".join(self.found()))
        self.yard["spots"]["by the gate"] = [-1.2, 14]  # behind him, so it towers over him
        self.assertNotIn("the thumbnail", "\n".join(self.found()))


class Sizes(Case):
    """Everyone's size follows from their height, their distance and the lens, on every camera."""

    def figure(self, name, who):
        return next(f for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, name)) if f["who"] == who)

    def test_a_size_is_height_times_lens_over_distance(self):
        self.assertAlmostEqual(self.figure("s01", "hero")["box"][3], 1.2 * 1.3 / 10)
        self.assertAlmostEqual(self.figure("s01", "giant")["box"][3], 6 * 1.3 / 11)

    def test_a_crouch_is_smaller_than_standing(self):
        self.assertAlmostEqual(self.figure("s03", "hero")["box"][3], 0.6 * 1.2 * 1.3 / 10)

    def test_a_closer_view_makes_everyone_bigger_alike(self):
        for who in ("hero", "child", "giant"):
            self.assertAlmostEqual(self.figure("s02", who)["box"][3] / self.figure("s01_end", who)["box"][3], 1.5)

    def test_a_figure_turns_the_way_the_beat_says(self):
        self.assertFalse(self.figure("s01", "hero")["turned"])
        self.plan["beats"][0]["who"]["hero"]["faces"] = "left"
        self.assertTrue(self.figure("s01", "hero")["turned"])
        self.plan["beats"][0]["who"]["hero"]["faces"] = "giant"  # towards someone: here, to the right
        self.assertFalse(self.figure("s01", "hero")["turned"])

    def test_whoever_is_behind_the_camera_is_not_in_the_picture(self):
        self.yard["spots"]["by the door"] = [0, -2]
        self.assertNotIn("hero", [f["who"] for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s01"))])

    def test_the_lineup_keeps_everyones_height(self):
        placed = {who: tall for who, _, _, tall in view.lineup(self.show, self.lay, self.ep / "row.jpg")}
        self.assertAlmostEqual(placed["giant"] / placed["hero"], 5)
        self.assertAlmostEqual(placed[None] / placed["child"], 1.8)


class Drawing(Case):
    def test_an_effect_that_ends_behind_the_camera_is_not_drawn(self):
        people = view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s01"))
        eye = view.camera(self.yard, "main")
        beam = {"what": "a beam", "shape": "beam", "from": [-1, 10, 1], "to": [1, 10, 1], "size": 0.3, "colour": "#30ff30"}

        def seen(**way):
            return any(view.drawn_effect({**beam, **way}, self.yard, eye, people)[0].data[3::4])
        self.assertTrue(seen())
        self.assertTrue(seen(to="giant.hand"))
        self.assertFalse(seen(to=[0, -5, 1]))
        people = [f for f in people if f["who"] != "giant"]  # it is behind the camera
        self.assertFalse(seen(to="giant.hand"))

    def test_people_and_effects_are_where_the_beat_has_them(self):
        del self.yard["sun"]  # or everyone's front lies in shade (Light)
        at, box = self.draw("s01"), next(f["box"] for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s01"))
                                         if f["who"] == "giant")
        red, green, blue, _ = at(box[0] + 0.5 * box[2], box[1] + 0.26 * box[3])
        self.assertTrue(blue > 150 and blue > red > green, (red, green, blue))
        glow = self.draw("s03_end")(box[0] + 0.5 * box[2], box[1] + 0.5 * box[3])
        self.assertTrue(min(glow[:3]) > 180, glow)  # the light on its chest

    def test_a_door_is_open_when_the_beat_says_so(self):
        eye = view.camera(self.yard, "main")
        door = view.in_picture(eye, view.seen_from(eye, [-3.65, 10.5, 1.4]))
        self.assertTrue(max(self.draw("s01")(*door[:2])[:3]) < 60)
        self.assertTrue(max(self.draw("s03")(*door[:2])[:3]) > 80)

    def test_a_camera_without_a_picture_gets_plain_shapes(self):
        self.plan["shots"][0]["camera"] = "low"
        at = self.draw("s01")
        self.assertTrue(at(0.95, 0.02)[2] > at(0.95, 0.95)[2])  # sky above, ground below

    def test_a_palm_has_a_bare_trunk_and_its_leaves_at_the_top(self):
        eye = {"at": [0, 0, 1.5], "heading": 0, "lens": 1, "horizon": 0.8, "middle": 0.5}

        def leaves(kind, high):  # the colour of the leaves at that height, a metre to the side of the trunk
            thing = {"kind": kind, "at": [0, 15], "trunk": 0.4, "tall": 10, "crown": 4, "colour": "#00ff00"}
            layer = view.backdrop(eye, {"things": [thing]}, (320, 180))
            x, y, _ = view.in_picture(eye, view.seen_from(eye, [1, 15, high]))
            return bytes(layer.data[(round(y * 180) * 320 + round(x * 320)) * 4:][:3]) == bytes((0, 255, 0))
        self.assertEqual([leaves(kind, high) for kind in ("tree", "palm") for high in (5, 8.4)], [True, True, False, True])
        dark = {"kind": "palm", "at": [0, 15], "trunk": 0.6, "tall": 10, "crown": 4, "bark": "#101820"}  # by night
        self.assertEqual(bytes(view.backdrop(eye, {"things": [dark]}, (320, 180)).data[(120 * 320 + 160) * 4:][:3]), bytes((16, 24, 32)))
        self.yard["things"].append({"kind": "palm", "name": "the tall palm", "at": [1, 14], "trunk": 0.4, "tall": 10, "crown": 4})
        self.assertIn("the tall palm", setmap.svg(self.lay, self.plan, "yard"))

    def test_a_grip_goes_round_whoever_it_holds(self):
        """The hero stands nearer than the giant, so he was drawn over the very hand that holds him."""
        x, y = next(f["points"]["hand"] for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s01_end"))
                    if f["who"] == "giant")
        hand = x + 0.002, y - 0.007  # just inside its edge
        self.lay["people"]["hero"]["poses"]["stand"]["file"] = "cast/child.png"  # any other colour: who is on top?
        del self.yard["sun"]
        red, _, blue, _ = self.draw("s01_end")(*hand)
        self.assertGreater(red, blue)
        self.lay["people"]["giant"]["poses"]["bend"]["front"] = [[0, 0.8], [0.3, 0.8], [0.3, 1], [0, 1]]
        red, _, blue, _ = self.draw("s01_end")(*hand)
        self.assertGreater(blue, red)

    def test_a_shadow_has_the_shape_of_whoever_casts_it(self):
        """It was a soft oval that made the whole picture a little darker, and nobody saw that it was a shadow."""
        plain, eye = self.draw("s01"), view.camera(self.yard, "main")
        x, y, per = view.in_picture(eye, view.seen_from(eye, [0.6, 9, 1.6]))
        shade = {"what": "the giant's shadow", "shape": "shade", "as": "giant.stand", "of": "giant", "at": [0.6, 9, 1.6], "size": 1.6, "flat": 1}
        self.plan["beats"][0]["effects"] = [shade]
        now, high = self.draw("s01"), 3.2 * per  # as wide as its size, and as tall as the pose makes it

        def darker(across, down, pictures=(now, plain)):
            here = x + across * high / 2 / view.ASPECT, y + down * high
            return sum(pictures[0](*here)[:3]) / sum(pictures[1](*here)[:3])
        self.assertLess(darker(0, -0.1), 0.75)  # its body
        self.assertGreater(darker(0.01, 0.42), 0.95)  # between its legs
        self.assertGreater(darker(-0.4, -0.35), 0.95)  # beside its head
        self.assertLess(darker(-0.13, 0.4), 0.75)  # a leg: narrow, and still a clear dark shape
        shade["turn"] = 180  # upside down, as something may fly over
        self.assertGreater(darker(0, -0.42, (self.draw("s01"), plain)), 0.95)

    def test_a_shadow_right_at_the_camera_can_be_drawn(self):
        place, eye = self.lay["places"]["yard"], view.camera(self.lay["places"]["yard"], "main")
        shade = {"what": "the giant's shadow", "shape": "shade", "path": str(self.show / "cast" / "giant.png"), "at": [0, 0.31, 1.2], "size": 40}
        layer, _ = view.drawn_effect(shade, place, eye, [])
        self.assertGreater(max(layer.data[3::4]), 0)

    def test_a_shadow_over_someone_leaves_their_face_and_lies_on_the_grass_too(self):
        plain = self.draw("s01")
        self.plan["beats"][0]["effects"] = [{"what": "the giant's shadow", "shape": "shade", "as": "giant.stand", "of": "giant",
                                             "at": self.plan["beats"][0]["who"]["hero"]["at"], "size": 5, "on": ["hero"]}]
        now, (left, top, wide, tall) = self.draw("s01"), self.box("hero")
        body, grass = (left + 0.5 * wide, top + 0.6 * tall), (left - 0.3 * wide, top + tall)
        for at, least in ((body, 0.4), (grass, 0.3)):
            self.assertTrue(least < sum(now(*at)[:3]) / sum(plain(*at)[:3]) < 0.8, (at, now(*at), plain(*at)))

    def test_a_light_out_of_a_face_does_not_hide_it(self):
        self.plan["beats"][0]["effects"] = [{"what": "the glow", "shape": "glow", "at": "hero.face", "size": 2, "colour": "#ffc94d"}]
        eye = view.camera(self.yard, "main")
        people = view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s01"))
        layer, _ = view.drawn_effect(self.plan["beats"][0]["effects"][0], self.yard, eye, people)
        self.assertLess(max(layer.data[3::4]), 130)

    def test_a_shadow_that_must_be_seen_has_a_clear_edge(self):
        """Its edge was so soft that nobody could make out the wing it was meant to be."""
        plain, (left, top, wide, tall) = self.draw("s01"), self.box("giant")
        self.plan["beats"][0]["effects"] = [{"what": "a shadow", "shape": "shade", "as": "giant.stand", "of": "giant", "at": [0.6, 9, 1.6],
                                             "size": 1.6}]
        now, eye = self.draw("s01"), view.camera(self.yard, "main")
        x, y, per = view.in_picture(eye, view.seen_from(eye, [0.6, 9, 1.6]))
        across = [sum(now(at / 1280, y - 0.1 * 3.2 * per)[:3]) / sum(plain(at / 1280, y - 0.1 * 3.2 * per)[:3])
                  for at in range(round((x - 0.8 * per) * 1280), round(x * 1280))]
        self.assertLess(min(across), 0.45, "a clear dark shape")
        self.assertLess(sum(0.5 < share < 0.9 for share in across), 5, "with an edge a few points wide")

    def test_a_slanting_edge_of_a_shadow_has_no_steps(self):
        """A wing's shadow across a roof, seen from close by, came out as a flight of stairs."""
        wing = view.Layer((400, 400))
        wing.shape([(0, 0), (1, 1), (0, 1)], "#7a52b8")
        staged.save(wing, self.show / "cast" / "wing.png")
        shadow = {"what": "a shadow", "shape": "shade", "path": str(self.show / "cast" / "wing.png"), "at": [0, 10, 1.4], "size": 9}
        drawn, _ = view.drawn_effect(shadow, self.yard, view.camera(self.yard, "main"), [])
        wide, high = drawn.size
        ends = [max(x for x in range(wide) if drawn.data[(y * wide + x) * 4 + 3]) for y in range(high // 2 - 40, high // 2 + 40)]
        self.assertLess(max(b - a for a, b in zip(ends, ends[1:])), 3)

    def test_bits_can_be_sparks_or_feathers(self):
        """Sparks round a child came out as long as its arm."""
        eye, bits = view.camera(self.yard, "main"), {"what": "sparks", "shape": "bits", "at": [0, 10, 1.4], "size": 3, "many": 1, "colour": "#ffd45e"}
        def across(effect):
            drawn, _ = view.drawn_effect(effect, self.yard, eye, [])
            wide, high = drawn.size
            return sum(any(drawn.data[(y * wide + x) * 4 + 3] for y in range(high)) for x in range(wide)) / high / (1.3 / 10)  # in metres
        self.assertGreater(across(bits), 0.2)
        self.assertLess(across({**bits, "each": 0.06}), 0.09)

    def test_an_effect_can_lie_behind_everyone(self):
        """Smoke that somebody stands in front of lay over them, and hid whoever the picture was about."""
        plain, (left, top, wide, tall) = self.draw("s01"), self.box("giant")
        smoke = {"what": "dark smoke", "shape": "puff", "at": "giant", "size": 7, "colour": "#1c1824"}
        self.plan["beats"][0]["effects"] = [smoke]
        body, beside = (left + 0.5 * wide, top + 0.29 * tall), (left - 0.12 * wide, top + 0.4 * tall)
        for behind in (False, True):
            smoke["behind"] = behind
            now = self.draw("s01")
            self.assertEqual(sum(now(*body)[:3]) > 0.9 * sum(plain(*body)[:3]), behind)
            self.assertLess(sum(now(*beside)[:3]), 0.8 * sum(plain(*beside)[:3]))

    def test_a_shadow_falls_on_what_it_is_said_to_fall_on(self):
        plain = self.draw("s01")
        self.plan["beats"][0]["effects"] = [{"what": "the giant's shadow", "shape": "shade", "of": "giant", "at": [-3, 10, 1.5], "size": 9, "flat": 1,
                                             "on": ["the house", "hero"]}]
        now = self.draw("s01")
        (left, top, wide, tall), eye = self.box("hero"), view.camera(self.yard, "main")
        house = view.in_picture(eye, view.seen_from(eye, [-3.5, 11, 0.6]))[:2]
        for at, dark in ((house, True), ((left + 0.5 * wide, top + 0.6 * tall), True), ((left + 1.3 * wide, top + 0.5 * tall), False),
                         ((0.3, 0.97), False)):
            self.assertEqual(sum(now(*at)[:3]) < 0.8 * sum(plain(*at)[:3]), dark, at)
        self.plan["beats"][0]["effects"][0]["on"] = ["the barn"]
        self.expect("b1: the giant's shadow falls on 'the barn', but there is no such thing or person there")
        self.plan["beats"][0]["effects"][0].update({"on": ["hero"], "as": "giant.asleep"})
        self.expect("b1: the giant's shadow has the shape of 'giant.asleep', but there is no such pose")

    def test_a_shadow_falls_on_a_sheet_in_the_air(self):
        """A painted roof ended further out than the plain one on the map, and the light lay on it right beside the shadow."""
        self.yard["things"].append({"kind": "flat", "name": "the awning", "shape": [[0, 9, 2], [2, 9, 2], [2, 9.5, 2.5], [0, 9.5, 2.5]]})
        plain = self.draw("s01")
        self.plan["beats"][0]["effects"] = [{"what": "a shadow", "shape": "shade", "of": "giant", "at": [1, 9, 1.5], "size": 9, "flat": 1,
                                             "on": ["the awning"]}]
        now, eye = self.draw("s01"), view.camera(self.yard, "main")
        for spot, dark in (([1, 9.25, 2.25], True), ([1, 9.25, 0], False), ([1, 9, 1.7], False)):
            at = view.in_picture(eye, view.seen_from(eye, spot))[:2]
            self.assertEqual(sum(now(*at)[:3]) < 0.8 * sum(plain(*at)[:3]), dark, spot)

    def test_a_sheet_in_the_air_hides_only_what_is_behind_it(self):
        """Drawn as plain shapes, whatever is flat lay behind everything else, like water."""
        self.yard["things"].append({"kind": "flat", "name": "the awning", "colour": "#ff00ff",
                                    "shape": [[-5, 8.6, 2], [-4, 8.6, 2], [-4, 8.8, 2.4], [-5, 8.8, 2.4]]})  # in front of the house
        eye = view.camera(self.yard, "main")
        drawn, (x, y) = view.backdrop(eye, self.yard, (640, 360)), view.in_picture(eye, view.seen_from(eye, [-4.5, 8.7, 2.2]))[:2]
        at = (int(y * 360) * 640 + int(x * 640)) * 4
        self.assertEqual(tuple(drawn.data[at:at + 3]), (255, 0, 255))

    def test_the_light_does_not_jump_at_a_cut(self):
        """From one shot to the next the sky went from orange to blue, in the middle of one swallow."""
        def jumps():
            return [line for line in layout.problems(self.show, self.lay, self.plan, self.cast) if "the light jumps" in line]
        there, back = (f"s0{n} start: the light jumps at the cut, from '{a}' to '{b}': " for n, a, b in (
            (2, "morning sun, low, from the right", "deep orange light"), (3, "deep orange light", "morning sun, low, from the right")))
        self.yard["cameras"]["close"]["light"] = "deep orange light"
        self.assertEqual([line[:len(words)] for line, words in zip(jumps(), (there, back))], [there, back])
        self.plan["shots"][2]["transition"] = "flash"
        self.assertEqual(len(jumps()), 1)
        self.yard["cameras"]["dusk"] = {"crop": "main", "zoom": 1, "centre": [0.5, 0.5], "light": "deep orange light"}
        self.plan["shots"][0]["camera"] = ["main", "dusk"]  # it turns in the picture
        self.assertEqual(jumps(), [])

    def test_a_shot_in_the_light_after_a_grade_starts_through_another_camera(self):
        """It can't go on from the picture before, which has another light until the look is on it."""
        self.plan, self.lay = staged.dusk(self.show, self.ep)
        self.plan["shots"][1]["camera"] = "dusk"
        self.expect("s02 start: nearly the same view of the same moment as the shot before, so the cut will look like a jump: go closer")

    def test_a_moment_on_the_way_is_drawn_and_checked_too(self):
        self.plan["shots"][1]["beats"], self.plan["shots"][2]["beats"] = ["b2", "b3", "b4"], ["b4", "b4"]
        staged.write(self.ep, episode=self.plan)
        self.assertIn("the lineup and 10 rough frames", layout.draw(self.show, self.ep)[0])  # three of them have light, so they are drawn twice
        self.assertTrue((self.ep / "layout" / "s02_middle.jpg").is_file())
        (self.ep / "layout" / "s02_middle.jpg").unlink()
        self.assertIn("s02 middle: its rough frame isn't drawn yet (layout.py draw)", stage.checks(self.show, self.ep, "layout")["layout"])
        self.plan["beats"][2]["who"]["hero"]["at"] = [-3.3, 40]
        self.expect("s02 middle: hero is only 4% of the picture's height, too small to see on a phone")

    def test_every_picture_of_the_plan_is_drawn(self):
        for file in (self.ep / "layout").iterdir():
            file.unlink()
        self.assertIn("the lineup and 7 rough frames", layout.draw(self.show, self.ep)[0])  # the last one as it is painted, too
        self.assertEqual(len(list((self.ep / "layout").glob("*.jpg"))), 8)

    def test_a_pose_is_cut_off_its_sheet(self):
        sheet = view.Layer((300, 200))
        sheet.shape([(0, 0), (1, 0), (1, 1), (0, 1)], "#d8d8d8")
        sheet.oval(0.5, 0.5, 0.5, 0.8, "#3f7fd8")
        sheet.oval(0.5, 0.5, 0.1, 0.2, "#d8d8d8")  # a light patch inside stays
        staged.save(sheet, self.show / "sheet.png")
        view.cut(self.show / "sheet.png", (50, 0, 250, 200), self.show / "pose.webp")
        at = pixels(self.show / "pose.webp", 200, 200)
        self.assertEqual([at(x, 0.5)[3] for x in (0.02, 0.3, 0.5)], [0, 255, 255])
        staged.run("-i", self.show / "sheet.png", "-pix_fmt", "yuvj420p", "-q:v", 2, self.show / "sheet.jpg")  # which knows only even places
        view.cut(self.show / "sheet.jpg", (51, 1, 250, 200), self.show / "odd.webp")
        self.assertEqual(view.picture_size(self.show / "odd.webp"), (199, 199))
        self.assertEqual(layout.main(["layout.py", "cut", *map(str, (self.show / "sheet.png", 50, 0, 250, 200, self.show / "held.webp")), "150,100"]), 0)
        at = pixels(self.show / "held.webp", 200, 200)  # what can be seen between two legs is no part of them
        self.assertEqual([at(x, 0.5)[3] for x in (0.02, 0.3, 0.5)], [0, 255, 0])


class Held(Case):
    """Everyone is a flat board that faces the camera, so one spot on the map can't be in a hand in every picture: seen from the front the
    hero hung in it, and from the side he hung beside it."""

    def setUp(self):
        super().setUp()
        self.hero = self.plan["beats"][1]["who"]["hero"]
        self.hero["held"] = "giant.hand"
        self.lay["people"]["hero"]["poses"]["stand"]["held"] = [0.5, 0.4]  # by the waist

    def test_someone_held_is_in_the_hand_in_every_picture(self):
        for camera in ("main", "close", "low"):
            self.plan["shots"][0]["camera"] = camera
            row = view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s01_end"))
            people = {f["who"]: f for f in row}
            (left, top, wide, tall), hand = people["hero"]["box"], people["giant"]["points"]["hand"]
            self.assertAlmostEqual(left + 0.5 * wide, hand[0], msg=camera)
            self.assertAlmostEqual(top + 0.4 * tall, hand[1], msg=camera)
            self.assertAlmostEqual(tall / people["giant"]["box"][3], 1.2 / (6 * 0.75), msg=camera)  # as far off as the hand, at his true size
            names = [f["who"] for f in row]
            self.assertEqual(names.index("hero"), names.index("giant") + 1)  # drawn over the one who holds him
            self.assertIsNone(people["hero"]["stands"])  # he stands on nothing, so there is no shadow at his feet
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])

    def test_there_is_a_hand_to_hold_them(self):
        for wrong in ("giant.claw", "ghost.hand", "giant", "hero.hand"):
            self.hero["held"] = wrong
            self.expect(f"b2: hero is held by '{wrong}', but nobody else there has such a point in their pose")


class Light(Case):
    """The sun stands low behind everyone, and cut-outs that are lit from the front looked pasted on."""

    def both(self, name="s01"):
        """The picture with its sun, and as it would be without."""
        lit, sun = self.draw(name), self.yard.pop("sun")
        flat = self.draw(name)
        self.yard["sun"] = sun
        return lit, flat

    def test_a_front_is_in_shade_and_its_edge_is_bright(self):
        lit, flat = self.both()
        left, top, wide, tall = self.box("giant")
        middle = left + 0.5 * wide, top + 0.29 * tall
        self.assertLess(sum(lit(*middle)[:3]), 0.85 * sum(flat(*middle)[:3]))
        leg = [(left + k * wide / 100, top + 0.9 * tall) for k in range(50, 80)]  # across its right leg
        self.assertGreater(max(min(lit(*p)[:3]) for p in leg[:-4]), max(min(flat(*p)[:3]) for p in leg if flat(*p)[2] > flat(*p)[1] + 30) + 40)

    def test_a_thin_leg_keeps_its_own_colour_inside_a_thin_edge(self):
        bird = view.Layer((240, 600))  # a broad body on one thin leg
        bird.shape([(0.1, 0.05), (0.9, 0.05), (0.9, 0.5), (0.1, 0.5)], "#40306a")
        bird.shape([(0.47, 0.5), (0.53, 0.5), (0.53, 1), (0.47, 1)], "#40306a")
        staged.save(bird, self.show / "cast" / "giant.png")
        at, (left, top, wide, tall) = self.draw("s01"), self.box("giant")
        across = [sum(at(left + k * wide / 400, top + 0.8 * tall)[:3]) for k in range(182, 222)]
        self.assertLess(sum(light < 330 for light in across), 36)
        self.assertGreater(sum(light < 330 for light in across), 12, across)  # it was a pale leg, all edge

    def test_an_edge_is_light_on_their_own_colours(self):
        """It was one pale line round everyone, the same on skin, hair and cloth, and they still looked pasted on."""
        staged.figure(self.show / "cast" / "giant.png", (330, 660), "#7a52b8", "#c89a1e")  # with a yellow skirt
        lit, flat = self.both()
        left, top, wide, tall = self.box("giant")

        def edge(at, down, right):  # the brightest of it, just inside its right side
            return max((at(left + (right - k / 400) * wide, top + down * tall)[:3] for k in range(2, 24)), key=sum)
        cloth, leg = edge(lit, 0.66, 0.767), edge(lit, 0.92, 0.716)
        self.assertGreater(sum(cloth), sum(edge(flat, 0.66, 0.767)) + 60)
        self.assertGreater(sum(leg), sum(edge(flat, 0.92, 0.716)) + 60)
        self.assertGreater(cloth[1], cloth[2] + 80, "the cloth is still yellow")
        self.assertGreater(leg[2], leg[1] + 10, "the leg is still purple")

    def test_no_light_falls_on_the_side_away_from_the_sun(self):
        """It ran all the way round: along the far side, and under the hem, where no light can come. That is a drawn line, not light."""
        staged.figure(self.show / "cast" / "giant.png", (330, 660), "#7a52b8", "#c89a1e")
        lit, flat = self.both()
        left, top, wide, tall = self.box("giant")

        def lightest(points):  # how much of its own colour is left, at most, from two points inside its outline on
            return max([sum(lit(*p)[:3]) / sum(flat(*p)[:3]) for p in points if sum(flat(*p)[:3]) < 410][2:])
        side = [(left + (0.225 + k / 400) * wide, top + 0.66 * tall) for k in range(24)]
        hem = [(left + 0.5 * wide, top + (0.725 - k / 400) * tall) for k in range(16)]
        self.assertLess(lightest(side), 0.85, "its left side: the sun stands to the right")
        self.assertLess(lightest(hem), 0.85, "the hem of its skirt: the sun stands above it")

    def test_a_long_shadow_falls_towards_the_camera(self):
        eye, (x, y) = view.camera(self.yard, "main"), self.yard["spots"]["by the door"]
        lit, flat = self.both()
        for metres, dark in ((1.2, True), (-1.2, False)):  # before him, and behind him
            across = [view.in_picture(eye, view.seen_from(eye, [x - 0.342 * metres + k / 50, y - 0.94 * metres]))[:2] for k in range(-10, 11)]
            self.assertEqual(any(sum(lit(*p)[:3]) < 0.85 * sum(flat(*p)[:3]) for p in across), dark, metres)

    def test_the_shadow_at_the_feet_lies_flat(self):
        """From near the ground it stood up round the giant's feet like smoke: it had one shape for every camera."""
        for camera, up, away in (("main", 1.5, 14), ("low", 0.4, 7)):
            self.yard["cameras"][camera]["at"][2] = up
            eye = view.camera(self.yard, camera)
            beat = {"place": "yard", "who": {"giant": {"at": [eye["at"][0], eye["at"][1] + away], "faces": "left"}}}
            turned = {**eye, "heading": 0}
            _, _, across, down = view.figure(self.show, self.lay, self.yard, turned, beat, "giant")["stands"]
            self.assertAlmostEqual(down / across, up / away, 5)

    def test_a_dark_shape_keeps_nothing_but_what_glows(self):
        self.plan["shots"][0]["dark"] = ["giant"]
        at, (left, top, wide, tall) = self.draw("s01"), self.box("giant")
        self.assertLess(max(at(left + 0.5 * wide, top + 0.29 * tall)[:3]), 70)
        red, green, blue, _ = at(left + 0.41 * wide, top + 0.12 * tall)
        self.assertTrue(red > 190 and green < 90 and blue < 90, (red, green, blue))  # its eyes
        giant = [f for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s01")) if f["who"] == "giant"]
        view.compose(self.show, view.Layer(), giant, [], self.ep / "alone.jpg", sun={"turn": 0, "up": 8})  # in front of nothing but black
        at = pixels(self.ep / "alone.jpg")
        for side in (-1, 1):
            line = [sum(at(left + (0.5 + side * (0.25 - k / 256)) * wide, top + 0.5 * tall)[:3]) for k in range(24)]  # from outside to well inside
            edge = next(k for k, light in enumerate(line) if light > 100)
            self.assertGreater(max(line[edge:edge + 4]), 330, f"a bright edge on both sides, for the sun is right behind it: {line}")
            self.assertLess(max(line[edge + 7:]), 200, f"a thin one: {line}")

    def sun_behind(self, across, down):
        """Move the sun until it stands right behind this point of the giant."""
        eye, (left, top, wide, tall) = view.camera(self.yard, "main"), self.box("giant")
        turn = math.atan((left + across * wide - eye["middle"]) * view.ASPECT / eye["lens"])
        up = math.atan((eye["horizon"] - top - down * tall) * math.cos(turn) / eye["lens"])
        self.yard["sun"] = {"from": eye["heading"] + math.degrees(turn), "up": math.degrees(up), "wide": 0.06}

    def test_someone_right_in_front_of_the_sun_may_be_dark_without_being_black(self):
        """A giant with the sun behind its head was lit from the front. Dark, it stands out against the sky, and the hero's lit face against it."""
        self.plan["shots"][0]["dark"] = ["giant"]
        self.sun_behind(0.5, 0.29)
        self.assertEqual([p for p in layout.problems(self.show, self.lay, self.plan, self.cast) if "s01 start: giant is a dark shape" in p], [])
        lit = self.draw("s01")
        self.plan["shots"][0].pop("dark")
        flat = self.both()[1]
        self.plan["shots"][0]["dark"] = ["giant"]
        left, top, wide, tall = self.box("giant")
        front = left + 0.5 * wide, top + 0.5 * tall
        self.assertTrue(0.25 < sum(lit(*front)[:3]) / sum(flat(*front)[:3]) < 0.5, "its colours can just be made out")
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        layout.draw(self.show, self.ep)
        prompt, pictures = keyframes.request(self.show, self.ep, "s01")
        self.assertIn("The giant: as dark as in the first picture, nearly black against the bright sky, because the sun stands right behind: the "
                      "colours can only just be made out, with a thin bright edge along the head and the back, and feet as dark as the ground they "
                      "stand on; angry.", prompt)
        self.assertNotIn("only a dark shape against the light", prompt)
        for lit_from_the_front in ("giant.png", "giant_angry.png"):  # a painter takes the light of a sheet along with its colours
            self.assertNotIn(lit_from_the_front, [p.name for p in pictures])
        self.assertIn("hero.png", [p.name for p in pictures])
        self.sun_behind(2.5, 0.29)
        self.expect("s01 start: giant is a dark shape, but the place around it is lit as usual, so it looks painted black")

    def test_whoever_is_made_of_light_is_neither_shaded_nor_throws_a_shadow(self):
        """A figure of pure light came out as dull as clay, with a long shadow."""
        lit, flat = self.both()
        left, top, wide, tall = self.box("giant")
        body, (x, y) = (left + 0.5 * wide, top + 0.29 * tall), self.yard["spots"]["by the gate"]
        eye = view.camera(self.yard, "main")
        before = [view.in_picture(eye, view.seen_from(eye, [x - 0.342 * 1.2 + k / 50, y - 0.94 * 1.2]))[:2] for k in range(-10, 11)]
        self.lay["people"]["giant"]["poses"]["stand"]["shines"] = True
        now = self.draw("s01")
        self.assertLess(sum(lit(*body)[:3]), 0.85 * sum(flat(*body)[:3]))
        self.assertLess(max(abs(a - b) for a, b in zip(now(*body)[:3], flat(*body)[:3])), 12)
        self.assertGreater(min(sum(now(*p)[:3]) / sum(flat(*p)[:3]) for p in before), 0.95, "and no shadow falls towards the camera")

    def test_the_light_round_a_dark_shape_ends_above_its_feet(self):
        """A pale line ran round its feet as well, and it seemed to float over the ground."""
        self.sunward()
        frame, (left, top, wide, tall) = staged.frame_of(self.plan, "s01"), self.box("giant")

        def edges(at, downs):
            return [max(sum(at(left + k * wide / 400, top + down * tall)[:3]) for k in range(280, 300)) for down in downs]
        for flies in (False, True):
            self.lay["people"]["giant"]["poses"]["stand"]["flies"] = flies
            giant = [f for f in view.figures(self.show, self.lay, self.plan, frame) if f["who"] == "giant"]
            view.compose(self.show, view.Layer(), giant, [], self.ep / "alone.jpg", sun={"turn": 0, "up": 8})  # in front of nothing but black
            at = pixels(self.ep / "alone.jpg")
            self.assertGreater(min(edges(at, (0.78, 0.8))), 330, "its leg has its bright edge")
            foot = edges(at, (0.955, 0.97, 0.985))
            self.assertTrue(min(foot) > 330 if flies else max(foot) < 120, (flies, foot))

    def sunward(self, **more):
        """Shot s01 through a camera that looks into the sun."""
        self.yard["cameras"]["sunward"] = {**self.yard["cameras"]["main"], "picture": None, "against": True, **more}
        self.plan["shots"][0]["camera"] = "sunward"

    def test_against_the_light_the_place_is_dark_too(self):
        """Only the giant was painted black. The house, the tree and the grass stayed lit from the front, so it read as a black giant."""
        self.sunward()
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])
        at = self.draw("s01")
        for who in ("hero", "child", "giant"):
            left, top, wide, tall = self.box(who)
            self.assertLess(max(at(left + 0.5 * wide, top + 0.29 * tall)[:3]), 70, who)
        for thing in ((0.08, 0.7), (0.462, 0.5), (0.5, 0.97)):  # the house, the tree, the ground
            self.assertLess(max(at(*thing)[:3]), 70, thing)
        self.assertGreater(min(at(0.1, 0.1)[:3]), 180)  # and the sky
        self.assertTrue(all(f["dark"] for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, "s01"))))

    def test_a_dark_shape_in_a_place_lit_as_usual_is_found(self):
        self.plan["shots"][0]["dark"] = ["giant"]
        self.expect("s01 start: giant is a dark shape, but the place around it is lit as usual, so it looks painted black")
        self.yard["spots"]["by the gate"] = [20, 62]  # far off, against the sky, it is only what a low sun does
        self.assertFalse([p for p in layout.problems(self.show, self.lay, self.plan, self.cast) if "s01 start: giant is a dark shape" in p])

    def test_a_camera_against_the_light_has_the_sun_and_the_dark_in_its_picture(self):
        self.sunward(heading=60)
        self.expect("s01 start: its camera looks against the light, but the sun isn't in its picture")
        self.sunward(picture="cast/yard.jpg")
        self.expect("s01 start: its camera looks against the light, but its picture of the place is lit from the front")
        dark = view.backdrop(view.camera({**self.yard, "cameras": {"main": {**self.yard["cameras"]["main"], "against": True}}}, "main"), self.yard)
        staged.save(dark, self.show / "cast" / "yard_dark.jpg")
        self.sunward(picture="cast/yard_dark.jpg")
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])

    def test_a_still_against_the_light_is_dark(self):
        """Nobody has colours to measure there, so a still that came back lit from the front would have passed every check."""
        self.sunward()
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        layout.draw(self.show, self.ep)
        frame, dark = staged.frame_of(self.plan, "s01"), layout.picture(self.ep, staged.frame_of(self.plan, "s01")).relative_to(self.show)
        self.assertEqual(takes_.in_still(self.show, self.ep, frame, dark), [])
        staged.picked(self.show, self.ep, lambda name, plan, lay: True)  # the same moment, lit as usual
        found = takes_.in_still(self.show, self.ep, frame, "episodes/01/stills/s01_try1.jpg")
        self.assertTrue(any("s01 start: the place and everyone in it should be dark shapes against the sun" in line for line in found), found)
        wrong, by_eye = scale.in_one(self.show, self.lay, self.plan, self.cast, frame, dark)
        self.assertEqual(wrong, [])
        self.assertTrue(any("the hero, the child, the giant: a dark shape has no colours" in line for line in by_eye), by_eye)

    def test_the_painter_is_told_that_the_whole_picture_is_dark(self):
        self.sunward()
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        prompt = keyframes.request(self.show, self.ep, "s01")[0]
        self.assertIn("The camera looks straight into the low sun, which stands in the picture behind everyone. So the whole picture is in shade", prompt)
        self.assertIn("The small blue boy: only a dark shape against the light, with a bright edge, and feet as dark as the ground they stand on.",
                      prompt)
        self.assertNotIn("The sun stands", prompt)

    def test_a_camera_can_have_a_light_of_its_own(self):
        """Four shots of one move had a sky that went from orange to blue and back: the pictures of the place had two lights, and the words one."""
        usual, orange = "The light: morning sun, low, from the right.", "The light: deep orange light, from a low sun."
        self.assertIn(usual, self.asked("s01")[0])
        for camera, whose in (("main", "main"), ("close", "main"), ("close", "close")):  # a crop has the light of the camera it is cut from
            self.plan["shots"][0]["camera"] = camera
            self.yard["cameras"][whose]["light"] = "deep orange light, from a low sun"
            prompt = self.asked("s01")[0]
            self.assertIn(orange, prompt, (camera, whose))
            self.assertNotIn(usual, prompt)
            self.yard["cameras"][whose].pop("light")
        self.plan["shots"][0]["camera"], self.plan["shots"][1]["camera"] = "main", "close"
        self.assertIn("the same moment seen from another side: the same light", self.asked("s02", rough=True)[0])
        self.yard["cameras"]["close"]["light"] = "deep orange light, from a low sun"  # and the shot before shows the same moment as ever
        self.assertIn("in another light: take from it only what they do and what they wear", self.asked("s02", rough=True)[0])

    def asked(self, name, **more):
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        layout.draw(self.show, self.ep)
        return keyframes.request(self.show, self.ep, name, **more)

    def test_the_light_is_told_the_way_the_map_has_it(self):
        eye = view.camera(self.yard, "main")
        wraps = (" wraps softly round their hair, their shoulders and their clothes. Where it falls, their own colours turn warm and bright, and "
                 "fade gently into the shade.")
        for turn, up, words in ((20, 8, "The sun stands low behind everyone, a little to the right: every front lies in soft shade, and long shadows "
                                        "fall over the ground towards the camera and a little to the left. Its light falls on everyone from behind, "
                                        "most of all on their right side, and" + wraps),
                                (-3, 8, "The sun stands low behind everyone: every front lies in soft shade, and long shadows fall over the ground "
                                        "towards the camera. Its light falls on everyone from behind, and" + wraps),
                                (95, 50, "The sun stands on the right: the right side of everyone is bright and the other in soft shade, and "
                                         "shadows fall over the ground to the left."),
                                (180, 50, "The sun stands behind the camera: every front is fully lit, and shadows fall over the ground away "
                                          "from the camera.")):
            self.assertEqual(view.lit(view.light({**self.yard, "sun": {"from": turn, "up": up}}, eye)), words)
        close = view.lit(view.light(self.yard, eye), ground=False)
        self.assertTrue(close.startswith("The sun stands low behind everyone, a little to the right: every front lies in soft shade. Its light"), close)
        self.assertNotIn("edge", close)  # asked for a bright edge, a model draws a line round everyone, and they look cut out
        self.assertIsNone(view.light({"spots": {}}, eye))  # a cellar has no sun

    def test_a_camera_can_have_the_sun_where_it_needs_it(self):
        """Films cheat it: from near the ground, a low sun stood behind the giant's ankles, and it was to stand behind its head."""
        cameras = self.yard["cameras"]
        cameras["low"]["sun"] = {"up": 30}
        cameras["lower"] = {"crop": "low", "zoom": 1.2, "centre": [0.5, 0.4]}
        cameras["other"] = {"crop": "main", "zoom": 1.2, "centre": [0.5, 0.5], "sun": {"from": -40, "up": 12}}
        suns = {name: view.light(self.yard, view.camera(self.yard, name)) for name in ("main", "low", "lower", "other")}
        self.assertEqual(suns, {"main": {"turn": 20, "up": 8}, "low": {"turn": 14, "up": 30}, "lower": {"turn": 14, "up": 30},
                                "other": {"turn": -40, "up": 12}})
        found = []
        for name in ("low", "main"):  # the disc is drawn there, and the shadows are as long as it makes them
            eye = {**view.camera(self.yard, name), "horizon": 0.9, "lens": 0.8}
            light = suns[name]
            across, down = eye["middle"] + 0.8 * math.tan(math.radians(light["turn"])) / view.ASPECT, (
                0.9 - 0.8 * math.tan(math.radians(light["up"])) / math.cos(math.radians(light["turn"])))
            back = view.backdrop(eye, {**self.yard, "things": []})
            at = (round(down * back.size[1]) * back.size[0] + round(across * back.size[0])) * 4
            found.append("#{:02x}{:02x}{:02x}".format(*back.data[at:at + 3]))
        self.assertEqual(found, ["#fff6d8"] * 2)


class DrawnLight(Case):
    """The edit draws the light, so a picture that has some is drawn twice: as the film shows it, and bare, as it is painted."""

    def setUp(self):
        super().setUp()
        self.beat, self.end = self.plan["beats"][3], staged.frame_of(self.plan, "s03_end")

    def test_a_light_needs_its_places_its_size_and_its_colour(self):
        ray = {"what": "the ray", "shape": "beam", "from": "giant.hand", "to": "by the door", "size": 0.3, "colour": "#30e050"}
        hit = {"what": "the hit", "shape": "impact", "at": "hero"}
        self.beat["effects"] = [ray, hit]
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])
        nowhere = "but there is no such spot, and nobody there with such a point in their pose"
        for light, key, value, says in ((ray, "size", None, "b4: the ray is a beam, so it needs 'size'"),
                                        (hit, "at", None, "b4: the hit is an impact, so it needs 'at'"),
                                        (ray, "to", "the moon", f"b4: the ray is to 'the moon', {nowhere}"),
                                        (ray, "from", "giant.tail", f"b4: the ray is from 'giant.tail', {nowhere}"),
                                        (hit, "at", "child", f"b4: the hit is at 'child', {nowhere}")):  # the child is in the house by then
            with self.subTest(says):
                wrong = {k: v for k, v in {**light, key: value}.items() if v is not None}
                self.beat["effects"] = [wrong if one is light else one for one in (ray, hit)]
                self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [says])

    def test_it_is_drawn_as_the_film_shows_it_and_as_it_is_painted(self):
        x, y, _ = view.where("giant", self.yard, view.camera(self.yard, "main"), view.figures(self.show, self.lay, self.plan, self.end))
        lit, bare = (pixels(self.ep / "layout" / f"s03_end{name}.jpg")(x, y) for name in ("", "_filmed"))
        self.assertGreater(min(lit[:3]), min(bare[:3]) + 60)
        (self.ep / "layout" / "s03_end_filmed.jpg").unlink()
        self.assertEqual(stage.checks(self.show, self.ep, "layout")["layout"], ["s03 end: its rough frame isn't drawn yet (layout.py draw)"])

    def test_only_what_is_painted_makes_the_bare_one_old(self):
        def sums():
            return {layout.picture(self.ep, f).name: layout.drawn_from(self.show, self.lay, self.plan, f) for f in layout.drawn(self.plan)}

        def changed(change):
            before = sums()
            change()
            now = sums()
            return {name for name in now if now[name] != before[name]}
        self.assertEqual(changed(lambda: self.beat["effects"][0].update(size=2)), {"s03_end.jpg"})
        self.assertEqual(changed(lambda: self.beat["effects"].append({"what": "the hit", "shape": "impact", "at": "hero"})), set())  # it is in neither
        self.assertEqual(changed(lambda: self.beat["who"]["hero"].update(at=[-1, 9])), {"s03_end.jpg", "s03_end_filmed.jpg"})

    def test_a_still_is_measured_where_its_light_will_be(self):
        self.assertTrue(scale.magic(self.show, self.lay, self.plan, self.end))
        self.assertFalse(scale.magic(self.show, self.lay, self.plan, beats.as_filmed(self.end)))


class Grades(Case):
    """The light turns in the middle of a shot. Asked of a video model that is a risk, so the edit does it, with a look."""

    def setUp(self):
        super().setUp()
        self.plan, self.lay = staged.dusk(self.show, self.ep)
        self.yard, self.shot = self.lay["places"]["yard"], self.plan["shots"][0]

    def test_a_light_that_turns_in_a_take_is_found(self):
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])
        del self.shot["grade"]
        self.expect("s01: its light turns, from 'morning sun, low, from the right' to 'deep orange light, from a low sun', and a video model "
                    "changes the place along with it: let the edit turn it, with a 'grade'")
        self.shot["camera"] = ["main", "close"]  # the camera goes to where the light is another: that is no turning light
        self.assertFalse([line for line in layout.problems(self.show, self.lay, self.plan, self.cast) if "its light turns" in line])

    def test_a_grade_is_from_one_light_to_another_in_one_view(self):
        for camera in ("main", ["main", "main"], ["main", "close"]):
            self.shot["camera"] = camera
            self.expect("s01: its grade needs two cameras with the same view, the second one in the light that the look gives it")
        self.shot["camera"] = ["main", "dusk"]
        (self.show / staged.LOOK).unlink()
        self.expect(f"s01: there is no look {staged.LOOK}")

    def test_its_end_is_drawn_as_it_is_seen_and_as_it_is_filmed(self):
        sky = {name: pixels(self.ep / "layout" / f"s01_{name}.jpg")(0.9, 0.1) for name in ("start", "end", "end_filmed")}
        for a, b in zip(sky["end_filmed"], sky["start"]):
            self.assertAlmostEqual(a, b, delta=3)
        self.assertLess(sky["end"][2], 0.6 * sky["start"][2])  # half of the blue is gone
        (self.ep / "layout" / "s01_end_filmed.jpg").unlink()
        self.assertEqual(stage.checks(self.show, self.ep, "layout")["layout"], ["s01 end: its rough frame isn't drawn yet (layout.py draw)"])

    def test_the_boards_show_it_in_the_light_of_the_film(self):
        page = board.layout_pack(self.show, self.ep)
        self.assertEqual(page.count("data:image/jpeg"), 6 + 1 + 5)
        self.assertIn("the camera stays where it is, and the light turns", page)
        staged.picked(self.show, self.ep, plan=self.plan)
        for upright in (None, 0.25):
            self.lay["upright"] = upright
            staged.write(self.ep, layout=self.lay)
            page, part = board.keyframe_board(self.show, self.ep), self.ep / "part.jpg"
            shown = re.findall(r'data:image/jpeg;base64,([^"]+)', page)
            for end in (shown[1], shown[7] if upright else shown[1]):
                part.write_bytes(base64.b64decode(end))
                self.assertLess(pixels(part)(0.9, 0.1)[2], 150)
            part.write_bytes(base64.b64decode(shown[0]))
            self.assertGreater(pixels(part)(0.9, 0.1)[2], 180)

    def test_stills_and_takes_are_checked_in_the_light_they_are_made_in(self):
        """The last camera looks into the sun, where all is dark: the take doesn't yet."""
        self.plan, self.lay = staged.dusk(self.show, self.ep, against=True)
        staged.picked(self.show, self.ep, plan=self.plan)
        self.assertEqual([line for line in sum(scale.seen(self.show, self.ep), []) if line.startswith("s01")], [])
        self.assertEqual(scale.by_eye(self.show, self.ep, "s01"), [])
        self.assertEqual([line for line in takes_.colours_of_stills(self.show, self.ep) if line.startswith("s01")], [])
        take = staged.film(self.show, self.ep, "s01")
        self.assertEqual(takes_.checked(self.show, self.ep, "s01", take), {"settle": [], "scale": [], "colour": [], "smear": []})


class Thumbnail(Case):
    """People choose a film by one picture. Ours was the still of a shot, and showed them the hero's back."""

    def setUp(self):
        super().setUp()
        self.yard["cameras"]["poster"] = {"at": [-2.6, 7.2, 0.5], "heading": 30, "lens": 1.3, "horizon": 0.75}
        self.plan["thumbnail"] = {"beat": "b1", "camera": "poster", "cast": ["hero", "giant", "child"], "shows": "The hero stands up to the giant."}

    def save(self):
        staged.write(self.ep, episode=self.plan, layout=self.lay)

    def request(self):
        prompt, pictures = keyframes.request(self.show, self.ep, "thumbnail")
        return prompt, [p.relative_to(self.show).as_posix() for p in pictures]

    def test_it_can_be_a_still_of_its_own(self):
        self.assertEqual(episode.problems(self.plan) + layout.problems(self.show, self.lay, self.plan, self.cast), [])
        film, last = beats.stills(self.plan)[:-1], beats.stills(self.plan)[-1]
        self.assertEqual(film, beats.frames(self.plan))  # the film itself has no such picture
        self.assertEqual((last["shot"], last["which"], last["beat"], last["camera"], last["same"]), ("thumbnail", "start", "b1", "poster", None))
        price = images.read(budget.PRICES)
        words = [next(w for step, _, _, w in budget.estimate(staged.PRODUCTION, p, price) if step == "stills") for p in (self.plan, staged.PLAN)]
        self.assertEqual([w.partition("(")[2][:12] for w in words], ["7 keyframes,", "6 keyframes,"])

    def test_it_shows_the_leads_face(self):
        self.lay["people"]["hero"]["poses"]["behind"] = {"file": "cast/hero.png", "looks": "away"}
        self.plan["thumbnail"]["poses"] = {"hero": "behind"}
        self.expect("thumbnail start: people choose the film by this picture, and it doesn't show the hero's face")
        self.plan["shots"][1]["poses"], self.plan["thumbnail"] = {"hero": "behind"}, "s02"  # the still of a shot has to as well
        self.expect("s02 start: people choose the film by this picture, and it doesn't show the hero's face")

    def test_its_lead_is_big_enough_for_a_phone(self):
        self.plan["thumbnail"]["camera"] = "main"
        self.expect("thumbnail start: people choose the film by this picture, and the hero is only 16% of its height")

    def test_everyone_it_was_made_for_is_in_it(self):
        self.yard["cameras"]["poster"]["heading"] = -20
        self.expect("thumbnail: giant is in its cast, but not in its picture")

    def test_it_needs_a_beat_a_camera_and_a_cast(self):
        for wrong in ({"beat": "b9"}, {"camera": ["main", "low"]}, {"cast": []}):
            thumbnail = {**self.plan["thumbnail"], **wrong}
            self.assertIn("the thumbnail needs its 'beat', its 'camera' and its 'cast', the one whose face it shows first",
                          episode.problems({**self.plan, "thumbnail": thumbnail}))
        self.assertIn("the thumbnail: 'ghost' is not in the cast", episode.problems({**self.plan, "thumbnail": {
            **self.plan["thumbnail"], "cast": ["hero", "ghost"]}}))
        self.plan["thumbnail"]["camera"] = "attic"
        self.expect("the thumbnail: there is no camera 'attic' in yard")

    def test_it_is_asked_for_like_any_still(self):
        self.save()
        layout.draw(self.show, self.ep)
        prompt, pictures = self.request()
        self.assertEqual(pictures[0], "episodes/01/layout/thumbnail_start.jpg")
        self.assertIn("Paint everyone anew, sharp and whole, as a part of this place, in its air and in its light. The light:", prompt)
        self.assertNotIn("edges", prompt)  # to name a thing is to ask for it
        self.assertIn("The moment: The small blue boy stands up to the giant. Whoever stands on the ground", prompt)
        self.assertNotIn("the same moment", prompt)
        staged.picked(self.show, self.ep)
        prompt, pictures = self.request()  # the film's own picture of that moment goes with it, now that there is one
        self.assertEqual(pictures[1], "episodes/01/stills/s01_try1.jpg")
        self.assertIn("picture 2 is the same moment in the film", prompt)

    def test_the_boards_show_it_after_the_shots(self):
        self.save()
        layout.draw(self.show, self.ep)
        page = board.layout_pack(self.show, self.ep)
        self.assertEqual(page.count("data:image/jpeg"), 6 + 1 + 1 + 5)
        self.assertLess(page.index("It backs away."), page.index("<h2>The thumbnail</h2>"))
        self.assertIn("The hero stands up to the giant.", page)
        staged.picked(self.show, self.ep)
        with self.assertRaises(images.Refused) as e:
            board.keyframe_board(self.show, self.ep)
        self.assertIn("no picked still yet for: thumbnail start", str(e.exception))
        self.assertIn("thumbnail start: no picked still yet", scale.stills(self.show, self.ep))
        with images.locked(self.ep) as takes:
            takes["picks"]["stills"]["thumbnail"] = "episodes/01/layout/thumbnail_start.jpg"
        self.assertEqual(scale.stills(self.show, self.ep) + takes_.colours_of_stills(self.show, self.ep), [])
        self.assertIn("<h2>The thumbnail</h2>", board.keyframe_board(self.show, self.ep))
        self.assertNotIn("thumbnail", animatic.slides(self.show, self.ep, self.plan, images.load_takes(self.ep))[0])

    def test_it_is_part_of_what_is_approved(self):
        def seals():
            self.save()
            return [stage.seal(self.show, self.ep, s) for s in ("beats", "layout", "keyframes")]
        before = seals()
        self.plan["thumbnail"]["shows"] = "The hero hides."
        self.assertEqual([a == b for a, b in zip(before, seals())], [False, True, True])
        self.plan["thumbnail"].update(shows="The hero stands up to the giant.", camera="low")
        self.assertEqual([a == b for a, b in zip(before, seals())], [True, False, True])
        self.plan["thumbnail"]["camera"] = "poster"
        with images.locked(self.ep) as takes:
            takes["picks"] = {"stills": {"thumbnail": "cast/yard.jpg"}, "ends": {}}
        self.assertEqual([a == b for a, b in zip(before, seals())], [True, True, False])


class Pages(Case):
    def test_the_map_marks_everyone_and_names_every_thing(self):
        whole = xml.fromstring(setmap.svg(self.lay, self.plan, "yard"))
        words = [t.text for t in whole.iter("{http://www.w3.org/2000/svg}text")]
        self.assertTrue({"the house", "the tree", "sun"} <= set(words), words)
        self.assertIn("1–4", words)  # the hero stays by the door through all four
        beat = xml.fromstring(setmap.svg(self.lay, self.plan, "yard", self.plan["beats"][2]))
        fills = [c.get("fill") for c in beat.iter("{http://www.w3.org/2000/svg}circle")]
        self.assertIn("#2f7fd0", fills)
        self.assertNotIn("#d04f9a", fills)  # the child is inside the house

    def test_a_sheet_in_the_air_is_not_on_the_map(self):
        """The edge of a roof, traced off a picture for a shadow to fall on, was named in the middle of the map."""
        self.yard["things"].append({"kind": "flat", "name": "the awning", "shape": [[0, 9, 2], [2, 9, 2], [2, 9.5, 2.5], [0, 9.5, 2.5]]})
        self.assertIn("#a9c7cf", setmap.svg(self.lay, self.plan, "yard"))  # the pond, in its own colour
        drawn = setmap.svg(self.lay, self.plan, "yard", people=False)
        self.assertIn("the pond", drawn)
        self.assertNotIn("the awning", drawn)

    def test_a_step_too_short_for_the_map_gets_no_second_number(self):
        """Two numbers side by side at the same dot read as one: "9" and "4–8" came out as "94–8"."""
        at = self.yard["spots"]["by the door"]
        self.yard["spots"].update({"a step on": [at[0] + 0.1, at[1]], "far from the door": [at[0] + 3, at[1] - 3]})
        self.plan["beats"][2]["who"]["hero"]["at"], self.plan["beats"][3]["who"]["hero"]["at"] = "a step on", "far from the door"
        words = [x.text for x in xml.fromstring(setmap.svg(self.lay, self.plan, "yard")).iter("{http://www.w3.org/2000/svg}text")]
        self.assertTrue({"1–3", "4"} <= set(words), words)

    def test_a_place_in_numbers_is_called_after_the_nearest_spot_that_has_a_name(self):
        """Somebody whose places in a fight were all numbers stood on the map once, at the first of them, and no page said where they were."""
        door, hero = self.yard["spots"]["by the door"], [beat["who"]["hero"] for beat in self.plan["beats"]]
        self.yard["spots"]["far from the door"] = [door[0] + 4, door[1] - 4]
        for now, step in zip(hero[1:], ((0.3, 0.2), (3.9, -3.8), (4.2, -4.1))):
            now["at"] = [door[0] + step[0], door[1] + step[1]]
        words = [x.text for x in xml.fromstring(setmap.svg(self.lay, self.plan, "yard")).iter("{http://www.w3.org/2000/svg}text")]
        self.assertTrue({"1–2", "3–4"} <= set(words), words)
        self.assertIn("by the door (1–2); far from the door (3–4)", "".join(board.journeys(self.lay, self.plan, "yard")))
        self.assertEqual("".join(board.continuity(self.lay, self.plan)).count("far from the door; faces"), 2)

    def test_a_long_fight_has_a_map_for_every_few_shots(self):
        """Sixty beats of a fight in one place were one heap of numbers on its map."""
        ids, first = [f"b{n}" for n in range(1, 32)], self.plan["beats"][0]
        fight = {**self.plan, "beats": [{**first, "id": one} for one in ids],
                 "shots": [{"id": f"s{n}", "beats": ids[2 * n - 2:2 * n + 1]} for n in range(1, 16)]}
        parts = board.stretches(fight, "yard")
        self.assertEqual([(part["beats"][0]["id"], part["beats"][-1]["id"]) for part in parts], [("b1", "b11"), ("b11", "b21"), ("b21", "b31")])
        self.assertEqual([[shot["id"] for shot in part["shots"]][::4] for part in parts], [["s1", "s5"], ["s6", "s10"], ["s11", "s15"]])
        few = self.pack()
        with mock.patch.object(board, "ON_A_MAP", 2):
            many = self.pack()
        self.assertEqual(many.count("<svg"), few.count("<svg") + 1)
        self.assertNotIn("Shots 1 to 2", few)
        for words in ("Shots 1 to 2, beats 1–3", "Shot 3, beats 3–4"):
            self.assertIn(words, many)

    def test_someone_far_off_is_drawn_at_the_edge(self):
        self.yard["spots"]["by the gate"] = [60, 90]
        m = setmap.Map(self.lay, "yard", False)
        x, y, r = m.dot(self.lay["people"]["giant"], (60, 90))
        self.assertTrue(r < x < m.wide - r and r < y < m.deep - r)

    def pack(self):
        staged.write(self.ep, layout=self.lay)
        return board.layout_pack(self.show, self.ep)

    def test_the_pack_shows_what_the_person_decides(self):
        self.lay.update(ask=["Is the giant too tall?"], answers={"Same size": "shot 2"})
        page = self.pack()
        for words in ("Is the giant too tall?", "Same size:", "The set map: the yard", "The sizes", "The shots, start and end", "The faces",
                      "The continuity sheet", "out of sight: inside the house", "stick in his belt", "The automatic checks pass"):
            self.assertIn(words, page)
        self.assertEqual(page.count("data:image/jpeg"), 6 + 1 + 5)  # the frames, the lineup, the faces: all inside the file
        self.assertFalse(re.search(r'(src|href)="(?!data:)', page))

    def test_the_pack_says_how_the_camera_moves_and_what_comes_on_the_way(self):
        self.plan["shots"] = self.plan["shots"][:2]
        self.plan["shots"][0].update(camera=["main", "close"], seconds=2)
        self.plan["shots"][1].update(beats=["b2", "b3", "b4"], seconds=2)
        self.plan["shots"][1]["shows"] = {"start": "The hand is on him."}
        self.plan["fight"]["to"], self.plan["thumbnail"] = "s02", "s02"
        staged.write(self.ep, episode=self.plan)
        layout.draw(self.show, self.ep)
        page = self.pack()
        self.assertEqual(page.count("data:image/jpeg"), 5 + 1 + 5)
        for words in ("s01 · 2 s · the camera moves slowly closer", "<b>Middle</b> The hero ducks under the hand.", "This picture is the thumbnail.",
                      "<b>Start</b> The hand is on him.",
                      "Straight on, through the same camera.", "The sun stands low behind everyone, a little to the right: every front lies in"):
            self.assertIn(words, page)
        self.assertEqual(page.count("This picture is the thumbnail."), 1)  # the shot's start, not its middle as well

    def test_the_continuity_sheet_says_where_the_light_is_another(self):
        """It said that the light was the same all through, while the sky was orange for seven beats."""
        self.assertIn("The light is the same all through: morning sun, low, from the right.", self.pack())
        self.yard["cameras"]["close"]["light"] = "deep orange light"
        del self.plan["beats"][3]["effects"], self.plan["beats"][3]["filmed"]  # or its new picture would have to be drawn twice
        for shot, them in zip(self.plan["shots"], (["b1", "b1"], ["b2", "b3"], ["b4", "b4"])):
            shot.update(beats=them, gap="A little later.")
        staged.write(self.ep, episode=self.plan)
        page = self.pack()
        self.assertNotIn("the same all through", page)
        self.assertIn("<b>Beats 1 and 4</b>: morning sun, low, from the right", page)
        self.assertIn("<b>Beats 2–3</b>: deep orange light", page)

    def test_the_pack_says_what_the_checks_found(self):
        self.lay["places"]["yard"]["spots"]["in front of the gate"] = [1.5, 10.6]
        self.assertIn("they are apart in the picture", self.pack())

    def test_the_pack_needs_its_pictures(self):
        (self.ep / "layout" / "s02_end.jpg").unlink()
        with self.assertRaises(images.Refused) as e:
            self.pack()
        self.assertIn("draw the pictures first", str(e.exception))

    def test_the_keyframe_board_shows_the_picked_stills_in_order(self):
        with self.assertRaises(images.Refused) as e:
            board.keyframe_board(self.show, self.ep)
        self.assertIn("no picked still yet for: s01 start, s01 end", str(e.exception))
        staged.picked(self.show, self.ep)
        page = board.keyframe_board(self.show, self.ep)
        self.assertEqual(page.count("data:image/jpeg"), 6)
        self.assertLess(page.index("The giant reaches for the hero."), page.index("Closer: he ducks."))
        self.assertIn("Cut: the same moment, seen another way.", page)
        self.assertIn("The automatic checks pass", page)
        self.assertNotIn("Judge these by eye", page)

    def test_the_keyframe_board_lists_what_should_show_on_them(self):
        """Dust was in the story and in no picture, and nobody who looked at the board could know that it was missing."""
        staged.picked(self.show, self.ep)
        page = board.keyframe_board(self.show, self.ep)
        self.assertNotIn("Should show", page)
        self.assertIn("The plan puts no dust, damage or tiredness on anybody.", page)  # and there is a fight in it
        self.plan["beats"][1]["state"]["hero"] = "dust on his back"
        self.plan["beats"][3]["state"].update(hero="dust on his back & a torn skirt", giant="out of breath")
        self.plan["shots"][2]["dark"] = ["giant"]
        staged.write(self.ep, episode=self.plan)
        layout.draw(self.show, self.ep)
        staged.picked(self.show, self.ep, plan=self.plan)
        page = board.keyframe_board(self.show, self.ep)
        self.assertNotIn("The plan puts no dust", page)
        self.assertIn("<b>The hero</b>: dust on his back, from the end of s01 on; dust on his back &amp; a torn skirt, from the end of s03 on.", page)
        said = re.findall(r"<b>(Start|End)</b> .*?</figcaption>", page), re.findall(r"<b>Should show</b> (.*?)</figcaption>", page)
        self.assertEqual(len(said[0]), 6)
        self.assertEqual(said[1], ["The hero: dust on his back."] * 4 + ["The hero: dust on his back &amp; a torn skirt."])  # and no dark shape shows any
        self.assertNotIn("Should show", self.pack())  # a rough frame is a cut-out: it can't

    def test_the_continuity_sheet_says_what_is_on_them_with_the_rest_of_them(self):
        self.plan["beats"][1]["state"]["hero"] = "dust on his back"
        sheet = board.continuity(self.lay, self.plan)[1:]
        self.assertEqual(["dust on his back" in beat for beat in sheet], [False, True, True, True])
        self.assertIn("stick in his belt; on them: dust on his back</dd>", sheet[1])
        self.assertIn("<dt>Also</dt><dd>door open</dd>", sheet[1])

    def test_a_picture_that_waits_for_its_approval_stands_there_in_rough(self):
        """One picture of the layout isn't approved yet. The others can be painted without it, and looked at in order."""
        for s in ("beats", "layout"):
            stage.approve(self.show, self.ep, s, "Yes to all but the end of s02.", leave=["s02_end"])
        staged.picked(self.show, self.ep)
        with images.locked(self.ep) as takes:  # not to be made yet: that one, the next start, which is the same moment, and the end made from it
            del takes["picks"]["ends"]["s02"], takes["picks"]["stills"]["s03"], takes["picks"]["ends"]["s03"]
        page = board.keyframe_board(self.show, self.ep)
        self.assertEqual(page.count("data:image/jpeg"), 6)
        self.assertEqual(page.count("Not painted yet: this is its rough frame."), 3)
        self.assertIn("<b>End</b> <b>Not painted yet: this is its rough frame.</b> The hero ducks under the hand.", page)
        self.assertIn("3 pictures are not painted yet, so their rough frames stand in for them: s02 end, s03 start and s03 end. "
                      "s02_end isn&#x27;t approved yet", page)
        self.assertIn("The automatic checks pass", page)
        self.assertNotIn("no picked still yet", page)
        staged.write(self.ep, layout={**self.lay, "upright": 0.25})
        self.assertIn("<figcaption>s03 end, rough</figcaption>", board.keyframe_board(self.show, self.ep))
        with images.locked(self.ep) as takes:
            del takes["picks"]["ends"]["s01"]  # this one was approved, so it is only missing
        with self.assertRaises(images.Refused) as e:
            board.keyframe_board(self.show, self.ep)
        self.assertIn("no picked still yet for: s01 end", str(e.exception))
        self.assertNotIn("s02", str(e.exception))

    def test_the_verdict_names_the_upright_cut_if_there_will_be_one(self):
        for upright, says in ((0.25, True), (None, False)):
            words = board.verdict([], "All is well.", {"upright": upright})
            self.assertEqual("An upright cut still shows whoever each picture is about." in words, says)

    def test_the_boards_show_what_an_upright_cut_keeps(self):
        """The person saw the wide pictures only, and had to cut them upright themselves to find that the hero was gone."""
        staged.picked(self.show, self.ep)
        self.plan["thumbnail"] = {"beat": "b1", "camera": "main", "cast": ["giant", "hero", "child"], "shows": "The giant towers over them."}
        staged.write(self.ep, episode=self.plan)
        layout.draw(self.show, self.ep)
        with images.locked(self.ep) as takes:
            takes["picks"]["stills"]["thumbnail"] = "episodes/01/layout/thumbnail_start.jpg"
        for name, make in (("the pack", self.pack), ("the keyframe board", lambda: board.keyframe_board(self.show, self.ep))):
            pages = []
            for upright in (None, 0.25):
                self.lay["upright"] = upright
                staged.write(self.ep, layout=self.lay)
                pages.append(make())
            self.assertNotIn("As a Short", pages[0], name)
            self.assertEqual(pages[1].count("data:image/jpeg") - pages[0].count("data:image/jpeg"), 7, name)  # six of the shots, and the thumbnail
            part = pages[1][pages[1].index("As a Short"):]
            self.assertTrue(all(f"<figcaption>{words}</figcaption>" in part for words in ("s01 start", "s03 end", "The thumbnail")), name)
            cut = self.ep / "cut.jpg"
            cut.write_bytes(base64.b64decode(re.search(r'data:image/jpeg;base64,([^"]+)', part).group(1)))
            wide, high = view.picture_size(cut)
            self.assertAlmostEqual(wide / high, 9 / 16, 2)
            whole, middle = pixels(layout.picture(self.ep, staged.frame_of(self.plan, "s01"))), pixels(cut)
            for x, y in ((0.2, 0.3), (0.8, 0.9)):  # the middle of the picture, not squeezed and not its left
                there = whole(view.MIDDLE[0] + x * view.UPRIGHT, y)
                self.assertLess(max(abs(a - b) for a, b in zip(middle(x, y), there)), 40, name)

    def test_the_keyframe_board_says_what_both_checks_found_and_what_they_cannot_measure(self):
        self.cast["child"].pop("key")
        self.cast["child"]["unkeyed"] = "their coat is the colour of the wall"
        staged.write(self.show, cast={"cast": list(self.cast.values())})
        staged.figure(self.show / "cast" / "giant_dull.png", (330, 660), "#7a52b8", eyes="#101010")

        def spoil(name, _, lay):
            lay["people"]["giant"]["poses"]["stand"]["file"] = "cast/giant_dull.png"
            return name == "s03_end"
        staged.picked(self.show, self.ep, spoil)
        page = board.keyframe_board(self.show, self.ep)
        self.assertNotIn("The automatic checks pass", page)
        self.assertIn("s03 end: the giant has lost the red eyes", page)
        eye = page.index("Judge these by eye")
        self.assertIn("the child can&#x27;t be measured: their coat is the colour of the wall", page[eye:])


if __name__ == "__main__":
    unittest.main()
