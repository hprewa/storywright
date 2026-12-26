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


class PlantedFaults(Case):
    def test_a_layout_that_holds_has_no_faults(self):
        self.assertEqual(layout.problems(self.show, self.lay, self.plan, self.cast), [])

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
    def draw(self, name):
        out = self.ep / "drawn.jpg"
        view.rough(self.show, self.lay, self.plan, staged.frame_of(self.plan, name), out)
        return pixels(out)

    def test_people_and_effects_are_where_the_beat_has_them(self):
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
