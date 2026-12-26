"""The layout is what every picture is made from and measured against, so its faults are planted here and must be found."""

import json
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as xml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import board  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import setmap  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402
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

    def draw(self, name):
        out = self.ep / "drawn.jpg"
        view.rough(self.show, self.lay, self.plan, staged.frame_of(self.plan, name), out)
        return pixels(out)


class PlantedFaults(Case):
    def test_a_layout_that_holds_has_no_faults(self):
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])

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

    def test_a_face_is_drawn_before_it_is_needed(self):
        (self.show / "cast" / "faces" / "giant_shocked.png").unlink()
        self.expect("b3: the sheet of giant's face 'shocked' isn't made yet")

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

    def test_a_moment_on_the_way_is_drawn_and_checked_too(self):
        self.plan["shots"][1]["beats"], self.plan["shots"][2]["beats"] = ["b2", "b3", "b4"], ["b4", "b4"]
        staged.write(self.ep, episode=self.plan)
        self.assertIn("the lineup and 7 rough frames", layout.draw(self.show, self.ep)[0])
        self.assertTrue((self.ep / "layout" / "s02_middle.jpg").is_file())
        (self.ep / "layout" / "s02_middle.jpg").unlink()
        self.assertIn("s02 middle: its rough frame isn't drawn yet (layout.py draw)", stage.checks(self.show, self.ep, "layout")["layout"])
        self.plan["beats"][2]["who"]["hero"]["at"] = [-3.3, 40]
        self.expect("s02 middle: hero is only 4% of the picture's height, too small to see on a phone")

    def test_every_picture_of_the_plan_is_drawn(self):
        for file in (self.ep / "layout").iterdir():
            file.unlink()
        self.assertIn("the lineup and 6 rough frames", layout.draw(self.show, self.ep)[0])
        self.assertEqual(len(list((self.ep / "layout").iterdir())), 7)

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


class Light(Case):
    """The sun stands low behind everyone, and cut-outs that are lit from the front looked pasted on."""

    def box(self, who, name="s01"):
        return next(f["box"] for f in view.figures(self.show, self.lay, self.plan, staged.frame_of(self.plan, name)) if f["who"] == who)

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

    def test_a_long_shadow_falls_towards_the_camera(self):
        eye, (x, y) = view.camera(self.yard, "main"), self.yard["spots"]["by the door"]
        lit, flat = self.both()
        for metres, dark in ((1.2, True), (-1.2, False)):  # before him, and behind him
            across = [view.in_picture(eye, view.seen_from(eye, [x - 0.342 * metres + k / 50, y - 0.94 * metres]))[:2] for k in range(-10, 11)]
            self.assertEqual(any(sum(lit(*p)[:3]) < 0.85 * sum(flat(*p)[:3]) for p in across), dark, metres)

    def test_a_dark_shape_keeps_nothing_but_what_glows(self):
        self.plan["shots"][0]["dark"] = ["giant"]
        at, (left, top, wide, tall) = self.draw("s01"), self.box("giant")
        self.assertLess(max(at(left + 0.5 * wide, top + 0.29 * tall)[:3]), 70)
        red, green, blue, _ = at(left + 0.41 * wide, top + 0.12 * tall)
        self.assertTrue(red > 190 and green < 90 and blue < 90, (red, green, blue))  # its eyes

    def test_the_light_is_told_the_way_the_map_has_it(self):
        eye = view.camera(self.yard, "main")
        for turn, up, words in ((20, 8, "The sun stands low behind everyone, a little to the right: every front lies in soft shade, a bright "
                                        "warm edge runs round every figure, brightest on its right side, and long shadows fall over the ground "
                                        "towards the camera and a little to the left."),
                                (-3, 8, "The sun stands low behind everyone: every front lies in soft shade, a bright warm edge runs round "
                                        "every figure, and long shadows fall over the ground towards the camera."),
                                (95, 50, "The sun stands on the right: the right side of everyone is bright and the other in soft shade, and "
                                         "shadows fall over the ground to the left."),
                                (180, 50, "The sun stands behind the camera: every front is fully lit, and shadows fall over the ground away "
                                          "from the camera.")):
            self.assertEqual(view.lit(view.light({**self.yard, "sun": {"from": turn, "up": up}}, eye)), words)
        self.assertTrue(view.lit(view.light(self.yard, eye), ground=False).endswith("brightest on its right side."))
        self.assertIsNone(view.light({"spots": {}}, eye))  # a cellar has no sun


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

    def test_a_step_too_short_for_the_map_gets_no_second_number(self):
        """Two numbers side by side at the same dot read as one: "9" and "4–8" came out as "94–8"."""
        at = self.yard["spots"]["by the door"]
        self.yard["spots"].update({"a step on": [at[0] + 0.1, at[1]], "far from the door": [at[0] + 3, at[1] - 3]})
        self.plan["beats"][2]["who"]["hero"]["at"], self.plan["beats"][3]["who"]["hero"]["at"] = "a step on", "far from the door"
        words = [x.text for x in xml.fromstring(setmap.svg(self.lay, self.plan, "yard")).iter("{http://www.w3.org/2000/svg}text")]
        self.assertTrue({"1–3", "4"} <= set(words), words)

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
