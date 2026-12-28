"""A look puts another light on a picture, and it can be tried on one before it is used."""

import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import grade  # noqa: E402
import images  # noqa: E402
import staged  # noqa: E402
import view  # noqa: E402


class Grade(unittest.TestCase):
    def setUp(self):
        self.show = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.show)
        self.look, self.still = self.show / "dusk.cube", self.show / "still.png"
        staged.look(self.look, 1, 0.8, 0.5)
        staged.run("-f", "lavfi", "-i", "color=0xc0a080:s=322x182,format=rgb24", "-frames:v", "1", "-update", "1", self.still)

    def main(self, *args):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            return grade.main(["grade.py", *map(str, args)]), said.getvalue()

    def is_graded(self, path):
        for now, meant in zip(staged.colour_at(path, (0.5, 0.5)), (0xc0, 0.8 * 0xa0, 0.5 * 0x80)):
            self.assertAlmostEqual(now, meant, delta=2)

    def test_a_look_is_tried_on_a_picture(self):
        out = self.show / "tried" / "still.jpg"
        code, said = self.main(self.still, self.look, out)
        self.assertEqual((code, said), (0, f"wrote {out}\n"))
        self.assertEqual(view.picture_size(out), (322, 182))
        self.is_graded(out)

    def test_a_still_is_shown_as_the_film_shows_it(self):
        self.assertEqual(grade.shown(self.show, {"look": None}, "still.png"), self.still)
        out = grade.shown(self.show, {"look": "dusk.cube"}, "still.png")
        self.assertEqual(out, self.show / "still_graded.jpg")
        self.is_graded(out)
        self.assertEqual({p.name for p in self.show.iterdir()}, {"dusk.cube", "still.png", "still_graded.jpg"})  # and nothing else is left behind

    def test_what_is_no_look_is_refused(self):
        self.look.write_text("this is no table of colours")
        code, said = self.main(self.still, self.look, self.show / "out.jpg")
        self.assertEqual(code, 1)
        self.assertIn("refused: the look dusk.cube can't be put on still.png", said)
        with self.assertRaises(images.Refused) as e:
            grade.shown(self.show, {"look": "none.cube"}, "still.png")
        self.assertIn("there is no look none.cube", str(e.exception))
        self.assertFalse((self.show / "out.jpg").exists() or (self.show / "still_graded.jpg").exists())
        self.assertEqual(self.main("one")[0], 2)


if __name__ == "__main__":
    unittest.main()
