"""Beams, glows, flashes and impact frames that are drawn over a take: each is where and when its file says, and nothing else changes."""

import contextlib
import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import effects  # noqa: E402
import images  # noqa: E402
import staged  # noqa: E402
import view  # noqa: E402

BEAM = {"kind": "beam", "from": 0.25, "to": 1.25, "start": [0.2, 0.5], "end": [0.8, 0.5], "colour": "#20e040", "wide": 0.08, "grow": 0.25}
GLOW = {"kind": "glow", "from": 0.25, "to": 1.25, "at": [[0.25, 0.3, 0.5], [1.25, 0.7, 0.5]], "size": 0.1, "colour": "#3060ff"}
HIT = {"kind": "impact", "at": 0.5, "centre": [0.5, 0.5]}
FLASH = {"kind": "flash", "at": 0.5, "centre": [0.5, 0.5], "seconds": 0.4}
PLANS = {"beam": {"dim": 0.4, "effects": [BEAM]}, "glow": {"effects": [GLOW]}, "hit": {"effects": [HIT]}, "flash": {"effects": [FLASH]},
         "dark hit": {"effects": [HIT]}, "bright hit": {"effects": [HIT]}}
GREY = 128


def points(film, n, wide=160, high=90):
    """The n-th frame of a film, as rows of colours."""
    data = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film), "-vf", f"select='eq(n,{n})',scale={wide}:{high}:flags=area,format=rgb24",
                           "-frames:v", "1", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return [[tuple(data[(y * wide + x) * 3:(y * wide + x) * 3 + 3]) for x in range(wide)] for y in range(high)]


def at(picture, x, y):
    return picture[round(y * (len(picture) - 1))][round(x * (len(picture[0]) - 1))]


class Ways(unittest.TestCase):
    def test_what_moves_goes_through_its_places_and_stays_at_the_last(self):
        path = [[0, 0.1, 0.1], [1, 0.5, 0.2], [2, 0.3, 0.9]]
        for t, x, y in path:
            self.assertEqual([round(c, 6) for c in effects.way(path, t)], [x, y])
        self.assertEqual((effects.way(path, -1), effects.way(path, 9)), ([0.1, 0.1], [0.3, 0.9]))
        self.assertTrue(0.1 < effects.way(path, 0.5)[0] < 0.5)
        self.assertEqual(effects.way([0.4, 0.6], 3), [0.4, 0.6])

    def test_it_never_turns_a_corner(self):
        path = [[0, 0, 0], [1, 0.4, 0], [2, 0.5, 0.4]]
        steps = [effects.way(path, t / 24) for t in range(49)]
        moves = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(steps, steps[1:])]
        self.assertLess(max(abs(b[i] - a[i]) for a, b in zip(moves, moves[1:]) for i in (0, 1)), 0.004)

    def test_the_same_file_draws_the_same_and_the_light_never_stands_still(self):
        plan = {"effects": [{**BEAM, "twist": 1}, {**GLOW, "rays": 9, "sparks": 40}, {**FLASH, "sparks": 30}]}
        self.assertEqual(effects.drawn(plan, 15).shapes, effects.drawn(copy.deepcopy(plan), 15).shapes)
        self.assertNotEqual(effects.drawn(plan, 15).shapes, effects.drawn(plan, 16).shapes)

    def test_a_point_with_a_name_stands_for_its_way(self):
        path = [[0, 0.1, 0.1], [1, 0.5, 0.2]]
        plan = {"points": {"the mouth": path, "the wall": [0.5, 0.6]}, "effects": [
            {**BEAM, "start": "the mouth", "end": "the wall", "what": "the green beam"}, {**HIT, "at": 1, "centre": "the mouth"}]}
        self.assertEqual(effects.problems(plan, 1.5), [])
        beam, hit = effects.named(plan)["effects"]
        self.assertEqual((beam["start"], beam["end"]), (path, [0.5, 0.6]))
        self.assertEqual([round(c, 6) for c in hit["centre"]], [0.5, 0.2])  # a blow has one place: where the mouth is then
        self.assertNotIn("points", effects.named(plan))

    def test_a_light_can_grow_and_a_beam_get_wider_on_its_way(self):
        self.assertEqual([effects.much(0.2, 9)] + [round(effects.much([[1, 0.1], [2, 0.3]], t), 6) for t in (0, 1, 1.5, 2, 9)],
                         [0.2, 0.1, 0.1, 0.2, 0.3, 0.3])

        def width(plan, x):
            at = [y for _, points, _ in effects.drawn({"effects": [plan]}, 18).shapes for u, y in points if abs(u - x * 16 / 9) < 0.06]
            return max(at) - min(at)
        wider = {**BEAM, "wide": 0.02, "end_wide": 0.16}
        self.assertGreater(width(wider, 0.75), 3 * width(wider, 0.25))
        self.assertLess(width(BEAM, 0.75), 1.6 * width(BEAM, 0.25))

    def test_sparks_burn_out(self):
        plan = {"effects": [{**FLASH, "sparks": 30}]}
        count = [len(effects.drawn(plan, n).shapes) for n in (11, 14, 31)]
        self.assertEqual((count[0], count[1] > 30, count[2]), (0, True, 0))


class PlantedFaults(unittest.TestCase):
    def wrong(self, *some, **plan):
        return effects.problems({"effects": list(some), **plan}, 1.5)

    def test_a_good_file_has_none(self):
        for name, plan in PLANS.items():
            with self.subTest(name):
                self.assertEqual(effects.problems(plan, 1.5), [])

    def test_every_fault_is_found(self):
        for says, one in {
                "its 'kind' must be one of beam, glow, flash, impact, not \"laser\"": {**BEAM, "kind": "laser"},
                "the beam: lacks 'end'": {k: v for k, v in BEAM.items() if k != "end"},
                "has 'width', which means nothing here": {**BEAM, "width": 0.1},
                "'start' must be a place": {**BEAM, "start": [0.2]},
                "'end' is far outside the picture": {**BEAM, "end": [640, 360]},
                "the times of 'at' must go up": {**GLOW, "at": [[1, 0.3, 0.5], [0.5, 0.7, 0.5]]},
                "'centre' must be a place": {**HIT, "centre": [[0, 0.5, 0.5], [1, 0.6, 0.5]]},
                "comes at 1.25 to 0.25 s": {**BEAM, "from": 1.25, "to": 0.25},
                "comes at 1.7 s, and the take lasts 1.50": {**FLASH, "at": 1.7},
                "'green' is no colour": {**BEAM, "colour": "green"},
                "'colours' must be a list of its ink, and a paper": {**HIT, "colours": ["#101010"]},
                "'frames' must be a whole number from 1 to 3, not 5": {**HIT, "frames": 5},
                "'rays' must be a whole number from 0 to 60, not 2.5": {**GLOW, "rays": 2.5},
                "'size' must be a number from 0 to 1, or a list of [seconds, number], not \"big\"": {**GLOW, "size": "big"},
                "'size' must be a number from 0 to 1, or a list of [seconds, number], not [[0, 0.1], [1, 3]]": {**GLOW, "size": [[0, 0.1], [1, 3]]},
                "'end_wide' must be a number from 0 to 0.5": {**BEAM, "end_wide": [[1, 0.1], [0, 0.2]]},
                "'twist' must be a number from 0 to 1, not [[0, 1]]": {**BEAM, "twist": [[0, 1]]},
                "'start' is 'mouth', and there is no such name under \"points\"": {**BEAM, "start": "mouth"},
                "'wide' must be a number from 0 to 0.5, or a list of [seconds, number], not 40": {**BEAM, "wide": 40}}.items():
            with self.subTest(says):
                found = self.wrong(one)
                self.assertEqual(len(found), 1, found)
                self.assertIn(says, found[0])
        self.assertIn("'dim' must be from 0 to 0.8", self.wrong(BEAM, dim=2)[0])
        self.assertIn("it must say", effects.problems({"effects": []}, 1.5)[0])
        self.assertEqual(self.wrong("a beam"), ['effect 1: must be {...}, not "a beam"'])
        self.assertEqual(self.wrong(BEAM, points={"mouth": [[1, 0, 0], [0, 1, 1]]}), ["the points: the times of 'mouth' must go up"])
        self.assertEqual(self.wrong(BEAM, points=[[0, 0]]), ["'points' must be {name: a place or a way}"])

    def test_every_number_has_its_limit(self):
        numbers = {key for taken in effects.TAKES.values() for key in taken} - {"colour", "colours", "frames"} | {"size"}
        self.assertEqual(set(effects.MOST), numbers)

    def test_more_than_three_flashes_in_a_second_are_refused(self):
        def at_times(*times):
            return self.wrong(*({**(HIT if n % 2 else FLASH), "at": t} for n, t in enumerate(times)))
        self.assertEqual(at_times(0.1, 0.3, 0.5, 1.2), [])
        found = at_times(0.1, 0.3, 0.5, 0.9)
        self.assertEqual(len(found), 1)
        self.assertIn("4 flashes in one second, from 0.1 to 0.9 s", found[0])


class Film(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        size = f"s=1280x720:r={effects.FPS}:d=1.5"
        marked = f"color=c=0x{GREY:02x}{GREY:02x}{GREY:02x}:{size},drawbox=x=160:y=80:w=80:h=80:color=black:t=fill"
        for name, source in {"take": marked, "dark": f"color=c=black:{size},geq=lum='20+40*X/W':cb=128:cr=128",
                             "bright": f"color=c=black:{size},geq=lum='150+80*X/W':cb=128:cr=128"}.items():
            staged.run("-f", "lavfi", "-i", source, "-f", "lavfi", "-i", "sine=f=300:d=1.5", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", cls.dir / f"{name}.mp4")

        def make(name):
            take = cls.dir / f"{name.split()[0] if ' ' in name else 'take'}.mp4"
            return effects.laid(take, PLANS[name], cls.dir / f"{name}_out.mp4")
        with ThreadPoolExecutor(4) as pool:
            cls.films = dict(zip(PLANS, pool.map(make, PLANS)))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def near(self, colour, other, by=6):
        self.assertTrue(all(abs(a - b) <= by for a, b in zip(colour, other)), f"{colour} is not {other}")

    def test_before_it_comes_and_after_it_has_gone_the_take_is_as_it_was(self):
        for name, frames in {"beam": (3, 33), "glow": (3, 33), "hit": (10, 26), "flash": (10, 26)}.items():
            for n in frames:
                with self.subTest(name, frame=n):
                    was, now = points(self.dir / "take.mp4", n), points(self.films[name], n)
                    self.assertLess(max(abs(a - b) for one, other in zip(was, now) for p, q in zip(one, other) for a, b in zip(p, q)), 14)
                    for x, y in ((0.05, 0.9), (0.5, 0.5), (0.95, 0.1)):
                        self.near(at(now, x, y), at(was, x, y), 3)

    def test_a_beam_is_white_inside_and_has_its_colour_at_the_edge(self):
        now = points(self.films["beam"], 20, 320, 180)
        self.assertGreater(min(at(now, 0.5, 0.5)), 225)
        r, g, b = at(now, 0.5, 0.5 + 0.038)
        self.assertTrue(g > r + 60 and g > b + 40, (r, g, b))

    def test_it_shoots_from_its_start_to_its_end(self):
        now = points(self.films["beam"], 9)  # 0.375 s: it is half way
        self.assertGreater(at(now, 0.3, 0.5)[1], 200)
        self.assertLess(at(now, 0.75, 0.5)[1], GREY + 5)

    def test_it_shines_on_what_is_near_and_the_rest_is_dimmed(self):
        now = points(self.films["beam"], 20)
        near, far = at(now, 0.5, 0.65), at(now, 0.98, 0.98)
        self.assertGreater(near[1], near[0] + 15)
        self.near(far, [GREY * 0.6] * 3, 14)

    def test_a_glow_goes_where_its_way_goes(self):
        for n in (12, 18, 26):
            row = [min(p) for p in points(self.films["glow"], n)[round(0.5 * 89)]]
            white = [x / 159 for x, bright in enumerate(row) if bright > 200]
            self.assertAlmostEqual(sum(white) / len(white), effects.way(GLOW["at"], n / effects.FPS)[0], delta=0.01)

    def test_an_impact_is_ink_and_paper_for_two_frames(self):
        ink, *papers = (effects.view.rgb(c) for c in effects.INKS)
        for take in ("dark hit", "bright hit"):
            for n, paper in ((12, papers[0]), (13, papers[1])):
                with self.subTest(take, frame=n):
                    now = [p for row in points(self.films[take], n) for p in row]
                    on = sum(all(abs(a - b) < 40 for a, b in zip(p, paper)) for p in now) / len(now)
                    off = sum(all(abs(a - b) < 40 for a, b in zip(p, ink)) for p in now) / len(now)
                    self.assertTrue(0.2 < on < 0.75 and 0.2 < off < 0.75, (on, off))
            self.assertLess(max(abs(p[0] - p[2]) for row in points(self.films[take], 14) for p in row), 25)

    def test_the_camera_jolts_after_it_and_is_still_again(self):
        def moved(n):
            rows = points(self.films["hit"], n, 640, 360)
            dark = [(x, y) for y in range(0, 110) for x in range(0, 200) if max(rows[y][x]) < 60]
            return max(abs(sum(x for x, _ in dark) / len(dark) - 99.5), abs(sum(y for _, y in dark) / len(dark) - 59.5))
        shifts = [moved(n) for n in (10, 14, 26)]
        self.assertLess(shifts[0], 0.6)
        self.assertGreater(shifts[1], 2)
        self.assertLess(shifts[2], 0.6)

    def test_a_flash_lights_up_the_whole_picture_and_is_gone(self):
        first, later = points(self.films["flash"], 12), points(self.films["flash"], 24)
        self.assertGreater(min(at(first, 0.5, 0.5)), 240)
        self.assertGreater(min(at(first, 0.98, 0.98)), GREY * 1.25)
        self.near(at(later, 0.5, 0.5), [GREY] * 3)

    def test_the_colours_stay_as_they_were_however_a_take_marks_them(self):
        def said(film):
            return effects.about(film, "v", "color_range", "color_space", "color_transfer", "color_primaries")

        def bars(film):
            data = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film), "-vf", "select='eq(n,2)',scale=4:1:flags=area,format=yuv444p", "-frames:v", "1",
                                   "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
            return [data[k + 4 * i] for k in range(4) for i in range(3)]
        for space in ("bt709", "smpte170m"):
            with self.subTest(space):
                take, out = self.dir / f"{space}.mp4", self.dir / f"{space}_out.mp4"
                inputs = [x for c in ("0xb04030", "0x20a040", "0x3050d0", "0xe0a060") for x in ("-f", "lavfi", "-i", f"color=c={c}:s=320x720:r=24:d=0.5")]
                staged.run(*inputs, "-filter_complex", "[0][1][2][3]hstack=4,format=yuv420p", "-c:v", "libx264", "-crf", "4", "-colorspace", space,
                           "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", take)
                effects.laid(take, {"effects": [{**GLOW, "at": [0.5, 0.5], "from": 0.3, "to": 0.45}]}, out)
                self.assertLessEqual(max(abs(a - b) for a, b in zip(bars(take), bars(out))), 1)
                self.assertEqual(said(out), said(take))

    def test_it_is_as_long_as_the_take_and_keeps_its_sound(self):
        for name in ("beam", "hit"):
            said = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,nb_frames,pix_fmt", "-of", "json", str(self.films[name])],
                                  capture_output=True, text=True, check=True).stdout
            streams = {s["codec_type"]: s for s in json.loads(said)["streams"]}
            self.assertEqual((streams["video"]["nb_frames"], streams["video"]["pix_fmt"], "audio" in streams), ("36", "yuv420p", True))

    def test_a_take_that_is_larger_stays_as_large(self):
        staged.run("-f", "lavfi", "-i", "color=0x808080:s=1920x1080:r=24:d=0.25", "-c:v", "libx264", "-preset", "ultrafast", self.dir / "large.mp4")
        out = effects.laid(self.dir / "large.mp4", {"effects": [{**BEAM, "from": 0, "to": 0.25, "grow": 0}]}, self.dir / "large_out.mp4")
        self.assertEqual(view.picture_size(out), (1920, 1080))
        self.assertGreater(min(at(points(out, 2), 0.5, 0.5)), 200)
        self.assertEqual(view.picture_size(self.films["beam"]), (1280, 720))

    def test_a_still_can_be_lit_too(self):
        staged.run("-f", "lavfi", "-i", "color=0x808080:s=1600x900", "-frames:v", "1", "-update", "1", self.dir / "still.png")
        out = effects.still(self.dir / "still.png", {"effects": [{**GLOW, "from": 0, "to": 2, "at": [0.3, 0.5]}]}, self.dir / "lit" / "still.jpg")
        self.assertEqual(view.picture_size(out), (1600, 900))
        lit = points(out, 0)
        self.assertGreater(min(at(lit, 0.3, 0.5)), 200)
        self.near(at(lit, 0.95, 0.05), (GREY,) * 3, 12)
        with self.assertRaisesRegex(images.Refused, "lacks 'size'"):
            effects.still(self.dir / "still.png", {"effects": [{k: v for k, v in GLOW.items() if k != "size"}]}, out)

    def test_the_command(self):
        def said(*args):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = effects.main(["effects.py", *map(str, args)])
            return code, out.getvalue()
        self.assertEqual(said()[0], 2)
        file, out = self.dir / "effects.json", self.dir / "never.mp4"
        file.write_text(json.dumps({"effects": [{**BEAM, "colour": "green"}]}))
        code, text = said(self.dir / "take.mp4", file, out)
        self.assertEqual((code, out.exists()), (1, False))
        self.assertIn("refused: effect 1, the beam: 'green' is no colour", text)


if __name__ == "__main__":
    unittest.main()
