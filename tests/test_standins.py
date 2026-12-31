"""An episode is laid out and played before anything is paid for, so whoever has no sheet yet is drawn here; and nothing is ever painted from it."""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import board  # noqa: E402
import images  # noqa: E402
import keyframes  # noqa: E402
import layout  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402
import standins  # noqa: E402
import view  # noqa: E402

BENT = {"wide": 1.04, "parts": [["shape", [0.28, 0.2], [0.42, 0.2], [0.72, 0.68], [0.34, 0.68]], ["line", 0.12, [0.4, 0.6], [0.38, 1]],
                                ["line", 0.12, [0.62, 0.6], [0.64, 1]], ["line", 0.05, [0.34, 0.33], [0.04, 0.92]], ["oval", 0.3, 0.13, 0.22, 0.25],
                                ["oval", 0.25, 0.12, 0.05, 0.05, "#ff1414"]]}


def dot(path, x, y):
    """(red, green, blue, alpha) of a picture at a point, in shares of it."""
    wide, high = view.picture_size(path)
    data = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                          capture_output=True, check=True).stdout
    at = 4 * (min(high - 1, int(y * high)) * wide + min(wide - 1, int(x * wide)))
    return tuple(data[at:at + 4])


class StandIns(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)
        self.plan, self.lay, self.cast = staged.fresh()
        self.giant = self.lay["people"]["giant"]["poses"]

    def sketch(self):
        """The giant has no sheet yet, and none of its faces is drawn."""
        self.giant["stand"] = {"stand_in": "person", "looks": "left", "points": {"hand": [0.1, 0.55]}}
        self.giant["bend"] = {"stand_in": BENT, "looks": "left", "tall": 0.75, "points": {"hand": [0.04, 0.92]}}
        for name in ("angry", "shocked"):
            (self.show / "cast" / "faces" / f"giant_{name}.png").rename(self.show / f"{name}.png")
        self.save()
        layout.draw(self.show, self.ep)

    def paint(self):
        """Its sheets are made, and the poses cut out of them."""
        for pose, file in (("stand", "giant"), ("bend", "giant_bend")):
            del self.giant[pose]["stand_in"]
            self.giant[pose]["file"] = f"cast/{file}.png"
        for name in ("angry", "shocked"):
            (self.show / f"{name}.png").rename(self.show / "cast" / "faces" / f"giant_{name}.png")
        self.save()

    def save(self):
        staged.write(self.ep, layout=self.lay)

    def approve(self, *stages):
        for s in stages:
            stage.approve(self.show, self.ep, s, "Fine.", staged.rough(self.show, self.ep) if s == "roughcut" else None)

    def refuses(self, words, what, *args, **kw):
        with self.assertRaises(images.Refused) as e:
            what(*args, **kw)
        self.assertIn(words, str(e.exception))

    def test_a_drawing_stands_in_for_a_cut_out(self):
        lay = standins.put_in({"landmark": {"name": "the gate", "tall": 2, "stand_in": "door"}, "people": {
            "ox": {"tall": 2, "colour": "#884422", "poses": {"stand": {"stand_in": "beast", "looks": "left", "tall": 1.1}}},
            "owl": {"tall": 1, "poses": {"stand": {"file": "cast/owl.png"}}}}})
        pose = lay["people"]["ox"]["poses"]["stand"]
        self.assertEqual((pose["waits"], pose["tall"], pose["looks"]), (True, 1.1, "right"))
        self.assertIn("mouth", pose["points"])
        self.assertEqual(dot(pose["file"], 0.43, 0.44), (0x88, 0x44, 0x22, 255))  # its body, in its own colour, and nothing round it
        self.assertEqual(dot(pose["file"], 0.02, 0.05)[3], 0)
        self.assertEqual(lay["people"]["owl"]["poses"]["stand"], {"file": "cast/owl.png"})
        self.assertTrue(Path(lay["landmark"]["file"]).is_file())
        self.assertFalse(Path(pose["file"]).is_relative_to(ROOT))  # no pictures in the repo

    def test_one_of_its_own_is_drawn_part_by_part(self):
        file = standins.drawn(BENT, "left", "#6b45a0")
        self.assertEqual(view.picture_size(file), (624, 600))
        self.assertEqual((dot(file, 0.5, 0.5), dot(file, 0.25, 0.12)), ((0x6b, 0x45, 0xa0, 255), (0xff, 0x14, 0x14, 255)))
        self.assertEqual((standins.drawn(BENT, "left", "#6b45a0"), standins.drawn(BENT, "left", "#000000") == file), (file, False))

    def test_one_can_borrow_a_picture_that_is_there(self):
        """The hero hangs by his knees, before anyone has painted that: upside down, with some air under his head, and one arm more."""
        hangs = {"from": "cast/hero.png", "turn": 180, "room": [0, 0, 0, 0.25], "parts": [["line", 0.05, [0.5, 0.5], [0.5, 0.97]]],
                 "under": [["oval", 0.5, 0.9, 1, 0.1, "#ffffff"]]}
        file = standins.drawn(hangs, "us", "#00ff00", self.show)
        self.assertEqual(view.picture_size(file), (240, 600))  # 200 by 400, and a quarter more below
        hero = dot(self.show / "cast" / "hero.png", 0.31, 0.63)
        for at, (x, y) in {"his skirt": (0.69, 0.37 * 0.8)}.items():
            for a, b in zip(dot(file, x, y), hero):
                self.assertAlmostEqual(a, b, delta=4, msg=at)
        self.assertEqual((dot(file, 0.5, 0.95), dot(file, 0.1, 0.9), dot(file, 0.02, 0.02)[3]), ((0, 255, 0, 255), (255, 255, 255, 255), 0))
        self.lay["people"]["hero"]["poses"]["hang"] = {"stand_in": hangs, "looks": "us", "flies": True}
        self.save()
        self.assertTrue(layout.load(self.ep)["people"]["hero"]["poses"]["hang"]["waits"])
        with self.assertRaisesRegex(ValueError, "borrows cast/nobody.png"):
            standins.drawn({**hangs, "from": "cast/nobody.png"}, "us", "#00ff00", self.show)

    def test_whoever_looks_away_has_no_face(self):
        eye = tuple(int(standins.EYE[k:k + 2], 16) for k in (1, 3, 5)) + (255,)
        self.assertEqual([dot(standins.drawn("person", looks, "#aabbcc"), 0.62, 0.1) == eye for looks in ("us", "away")], [True, False])

    def test_an_unknown_one_is_refused(self):
        for spec in ("dragon", {"parts": [["oval", 0.5, 0.5, 1, 1]]}, {"wide": 1}):
            with self.assertRaises(ValueError):
                standins.drawn(spec, "right", "#000000")

    def test_a_layout_with_stand_ins_is_checked_drawn_and_shown(self):
        self.sketch()
        self.assertEqual(layout.problems(self.show, *layout.opened(self.show, self.ep)), [])
        page = board.layout_pack(self.show, self.ep)
        self.assertIn("Whoever has no sheet yet is a stand-in", page)
        self.assertEqual(page.count("not made yet"), 2)
        giant = next(f for f in view.figures(self.show, layout.load(self.ep), self.plan, staged.frame_of(self.plan, "s01")) if f["who"] == "giant")
        left, top, wide, tall = giant["box"]
        red, green, blue, _ = dot(self.ep / "layout" / "s01_start.jpg", left + 0.5 * wide, top + 0.4 * tall)
        self.assertTrue(red > green + 15 and blue > green + 25, (red, green, blue))  # it stands there, in its own purple

    def test_a_painting_goes_into_an_approved_layout(self):
        """The person approved where everyone is and how big, with a sketch. The painting may replace it, and nothing else may change."""
        self.sketch()
        self.approve("beats", "layout", "roughcut")
        waits = stage.where(self.show, self.ep)["approved"]["layout"]["unpainted"]
        self.assertEqual((waits["poses"], waits["faces"]), ([["giant", "stand"], ["giant", "bend"]], [["giant", "angry"], ["giant", "shocked"]]))
        self.paint()
        self.refuses("s01 start: its rough frame was drawn before the layout changed (layout.py draw)", stage.need, self.show, self.ep, "keyframes")
        layout.draw(self.show, self.ep)
        stage.need(self.show, self.ep, "keyframes")
        self.lay["people"]["giant"]["tall"] = 5
        self.save()
        self.refuses("the layout changed after it was approved", stage.need, self.show, self.ep, "keyframes")

    def test_a_painting_that_does_not_fit_is_refused_before_anything_is_made_from_it(self):
        self.sketch()
        self.approve("beats", "layout", "roughcut")
        self.paint()
        self.giant["bend"]["points"]["hand"] = [0.9, 0.1]  # the painted hand is somewhere else than the sketched one
        self.save()
        layout.draw(self.show, self.ep)
        self.refuses("its checks don't pass with what is painted since: s01 end: giant.hand and hero touch in b2, but they are apart",
                     stage.need, self.show, self.ep, "keyframes")

    def test_a_place_and_a_door_may_wait_too(self):
        for camera in self.lay["places"]["yard"]["cameras"].values():
            camera.pop("picture", None)
        del self.lay["places"]["yard"]["pictures"]
        self.lay["landmark"] = {"name": "the door", "tall": 1.8, "stand_in": "door"}
        self.save()
        layout.draw(self.show, self.ep)
        self.approve("beats", "layout", "roughcut")
        self.lay["places"]["yard"].update(pictures=["cast/yard.jpg"])
        self.lay["places"]["yard"]["cameras"]["main"]["picture"] = "cast/yard.jpg"
        self.lay["landmark"] = {"name": "the door", "tall": 1.8, "file": "cast/door.png"}
        self.save()
        layout.draw(self.show, self.ep)
        stage.need(self.show, self.ep, "keyframes")
        self.lay["places"]["yard"]["cameras"]["main"]["lens"] = 1.2
        self.save()
        self.refuses("the layout changed", stage.need, self.show, self.ep, "keyframes")

    def test_nothing_is_painted_from_a_stand_in(self):
        self.sketch()
        self.refuses("s01: the giant is only a stand-in in it: have the sheet made", keyframes.request, self.show, self.ep, "s01")
        prompt, _ = keyframes.request(self.show, self.ep, "s01", rough=True)  # to read it costs nothing
        self.assertIn("The giant", prompt)

    def test_a_face_is_on_its_sheet_before_a_still_is_made(self):
        (self.show / "cast" / "faces" / "giant_angry.png").unlink()
        self.refuses("s01: not made yet, and it is sent along: cast/faces/giant_angry.png", keyframes.request, self.show, self.ep, "s01")


if __name__ == "__main__":
    unittest.main()
