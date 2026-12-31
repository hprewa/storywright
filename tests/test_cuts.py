"""Films with every fault a cut can have, made of the test episode's own pictures: each must be found, and a flash let be."""

import contextlib
import io
import math
import sys
import tempfile
import shutil
import unittest
from array import array
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import cuts  # noqa: E402
import staged  # noqa: E402

FRAMES = "episodes/01/layout/"
RIGHT = [("s01_start", 1.5, {}), ("s02_start", 1.5, {}), ("s03_end", 1, {})]  # the plan's three shots, 1.5, 1.5 and 1 s long
QUIET, LOUD = "0.05", "0.12"  # 7.6 dB apart
VOICE = "0.03*sin(2*PI*200*t)+0.4*sin(2*PI*700*t)*lt(mod(t,0.5),0.3)*between(t,1.5,3)"  # words in the second shot, over a steady hum


def film(show, out, parts, clip="", sound=f"{QUIET}*sin(2*PI*300*t)"):
    """A film of pictures that shake as if filmed by hand; {"stops": 1.2} makes one stand still from there, {"from": 1.5} goes on
    with the same shake, {"flip": 1} mirrors it."""
    inputs, graph = [], []
    for n, (picture, seconds, how) in enumerate(parts):
        inputs += ["-loop", "1", "-framerate", "24", "-t", seconds, "-i", show / FRAMES / f"{picture}.jpg"]
        t = f"min(t+{how.get('from', 0)},{how.get('stops', 99)})"
        graph.append(f"[{n}:v]scale=640:360" + (",hflip" if how.get("flip") else "") + f",crop=600:338:x='20+18*sin(9*{t})':y='11+10*cos(11*{t})',"
                     f"scale=640:360,setsar=1,format=yuv420p[v{n}]")
    graph.append("".join(f"[v{n}]" for n in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0{',' + clip if clip else ''}[v]")
    long = sum(seconds for _, seconds, _ in parts)
    staged.run(*inputs, "-f", "lavfi", "-t", long, "-i", f"aevalsrc='{sound}':s=48000", "-filter_complex", ";".join(graph), "-map", "[v]",
               "-map", f"{len(parts)}:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "pcm_s16le", out)


def white(first, last):
    return f"drawbox=color=white:t=fill:enable='between(n,{first},{last})'"


def blow(first):
    """Two frames full of lines, and then a flash that fades, as tools/effects.py draws them."""
    fades = ",".join(f"drawbox=color=white@{(1 - k / 10) ** 2.2:.3f}:t=fill:enable='eq(n,{first + 2 + k})'" for k in range(10))
    return f"drawgrid=w=32:h=32:t=4:color=black:enable='between(n,{first},{first + 1})',{fades}"


PLANTED = {
    "right": (RIGHT, {}),
    "stops": ([("s01_start", 1.5, {"stops": 1.1}), *RIGHT[1:]], {}),
    "same picture": ([RIGHT[0], ("s01_start", 1.5, {"from": 1.5}), RIGHT[2]], {}),
    "cut inside": ([("s01_start", 0.7, {}), ("s02_start", 0.8, {}), ("s03_end", 1.5, {}), ("s01_end", 1, {})], {}),
    "mirrored": ([("s01_start", 1.5, {}), ("s01_start", 1.5, {"flip": 1}), RIGHT[2]], {}),
    "flash inside": (RIGHT, {"clip": white(16, 19)}),
    "flash at the cut": (RIGHT, {"clip": white(34, 37)}),
    "same picture with a flash": ([RIGHT[0], ("s01_start", 1.5, {"from": 1.5}), RIGHT[2]], {"clip": white(34, 37)}),
    "two takes in a flash": ([RIGHT[0], ("s02_start", 0.7, {}), ("s01_end", 0.8, {}), RIGHT[2]], {"clip": white(51, 54)}),
    "cut to black": (RIGHT, {"clip": "drawbox=color=black:t=fill:enable='gte(n,72)'"}),
    "sweep": (RIGHT, {"clip": "scroll=horizontal=0.1:enable='between(n,48,57)'"}),  # ten frames, once all the way round
    "blow": (RIGHT, {"clip": blow(62)}),
    "sound jumps": (RIGHT, {"sound": f"if(lt(t,1.5),{QUIET},{LOUD})*sin(2*PI*300*t)"}),
    "voice starts": (RIGHT, {"sound": VOICE})}


class Films(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.folder)
        show = staged.template()

        def make(name):
            film(show, cls.folder / f"{name}.mkv", PLANTED[name][0], **PLANTED[name][1])
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(make, PLANTED))

    def check(self, name, drawn=(), **shot):
        """What is found in a film; `shot` changes the plan's second shot, and `drawn` are effects of the beat that it ends on."""
        plan = staged.fresh()[0]
        plan["shots"][1].update(shot)
        plan["beats"][2]["effects"] = [{"what": f"the {shape}", "shape": shape, "at": "hero"} for shape in drawn]
        return cuts.checks(self.folder / f"{name}.mkv", plan)

    def test_a_film_cut_as_planned_has_no_faults(self):
        self.assertEqual(self.check("right"), {"cuts": [], "settle": [], "jump": []})

    def test_a_cut_on_a_picture_that_stopped_is_found(self):
        found = self.check("stops")
        self.assertEqual(len(found["settle"]), 1, found)
        self.assertIn("s01: the picture has almost stopped at the cut to s02, at 1.50 s", found["settle"][0])

    def test_a_shot_that_means_to_end_still_is_let_be(self):
        plan = staged.fresh()[0]
        plan["shots"][0]["holds"] = "he freezes"
        self.assertEqual(cuts.checks(self.folder / "stops.mkv", plan)["settle"], [])

    def test_a_cut_nobody_can_see_is_found(self):
        self.assertIn("s02: the picture hardly changes at the cut to it, at 1.50 s", self.check("same picture")["cuts"][0])

    def test_a_cut_to_black_is_seen(self):
        self.assertEqual(self.check("cut to black")["cuts"], [])

    def test_a_continuous_join_is_not_seen(self):
        """No cut there is right. One that shows is a fault, and a picture that is seen to go on is none."""
        joined = {"continuous": "smoke fills the picture"}
        self.assertEqual(self.check("same picture", **joined)["cuts"], [])
        self.assertEqual(self.check("right", **joined)["cuts"], ["s02: the join to it is meant to be continuous, but a cut shows at 1.50 s"])

    def test_a_continuous_join_may_lie_in_the_dark_or_in_a_flash(self):
        self.assertEqual(self.check("flash at the cut", continuous="light fills the picture")["cuts"], [])

    def test_a_shot_of_two_takes_joined_in_a_flash_says_so(self):
        self.assertRegex(self.check("two takes in a flash")["cuts"][0], r"s02: there is a cut inside it, at 2\.\d+ s, that the plan doesn't have")
        self.assertEqual(self.check("two takes in a flash", joined="the beams meet")["cuts"], [])
        self.assertEqual(len(self.check("cut inside", joined="the beams meet")["cuts"]), 1)  # nothing hides that one

    def test_a_cut_the_plan_does_not_have_is_found(self):
        found = self.check("cut inside")["cuts"]
        self.assertEqual(len(found), 1, found)
        self.assertRegex(found[0], r"s01: there is a cut inside it, at 0\.\d+ s, that the plan doesn't have")

    def test_the_cuts_of_a_finished_film_in_a_shot_are_its_own(self):
        """The plan says where they are, in the film's own seconds, and one that isn't there is found as well."""
        plan = staged.fresh()[0]
        plan["shots"][0]["film"] = {"file": "f.mp4", "from": 2, "cuts": [2.7]}
        self.assertEqual(cuts.checks(self.folder / "cut inside.mkv", plan)["cuts"], [])
        plan["shots"][0]["film"]["cuts"] = [2.7, 3]
        self.assertEqual(cuts.checks(self.folder / "cut inside.mkv", plan)["cuts"],
                         ["s01: the finished film it shows should have a cut at 3 s, 1.00 s into this one, and none is seen"])
        plan["shots"][0]["film"]["cuts"] = []
        self.assertIn("there is a cut inside it", cuts.checks(self.folder / "cut inside.mkv", plan)["cuts"][0])

    def test_the_cuts_of_earlier_takes_lie_where_the_edit_has_them(self):
        ep = self.folder / "earlier"
        ep.mkdir()
        show = [{"id": "x1", "take": "a.mp4", "from": 0, "to": 0.7}, {"id": "x2", "take": "b.mp4", "from": 1, "to": 1.8}]
        staged.write(ep, episode=staged.fresh()[0], takes={"calls": [], "picks": {"instead": [{"shots": ["s01"], "show": show, "why": "Better."}]}})

        def said():
            with contextlib.redirect_stdout(io.StringIO()) as out:
                cuts.main(["cuts.py", str(self.folder / "cut inside.mkv"), str(ep)])
            return out.getvalue()
        self.assertIn("4 shots", said())
        self.assertIn("cuts: ok", said())
        staged.write(ep, takes={"calls": []})
        self.assertIn("s01: there is a cut inside it, at 0.71 s, that the plan doesn't have", said())

    def test_something_that_sweeps_past_the_camera_is_no_cut(self):
        """Its outlines are elsewhere on every frame. A cut is one change, between two pictures that go on as they were."""
        self.assertEqual(self.check("sweep")["cuts"], [])

    def test_a_cut_between_pictures_of_the_same_colours_is_seen(self):
        """The second is the first in a mirror: the same colours in the same amounts, and every shape somewhere else."""
        self.assertEqual(self.check("mirrored")["cuts"], [])

    def test_a_flash_is_no_cut_unless_the_picture_is_another_after_it(self):
        self.assertEqual(self.check("flash inside")["cuts"], [])
        self.assertEqual(self.check("flash at the cut", transition="flash")["cuts"], [])
        shapes = cuts.outlines(self.folder / "flash at the cut.mkv")
        self.assertTrue(any(first <= 36 <= last for first, last in cuts.found(shapes)))

    def test_a_blow_that_the_edit_draws_is_no_cut(self):
        self.assertIn("s02: there is a cut inside it", "; ".join(self.check("blow", beat_times=[0, 1.1])["cuts"]))
        self.assertEqual(self.check("blow", ("impact", "flash"), beat_times=[0, 1.1])["cuts"], [])
        self.assertEqual(self.check("blow", ("impact", "flash"), beat_times=[0, 1.4])["cuts"], [])  # the take has it a little sooner
        self.assertIn("s02: there is a cut inside it", "; ".join(self.check("blow", ("impact", "flash"), beat_times=[0, 0.2])["cuts"]))

    def test_a_flash_that_is_planned_has_to_be_there(self):
        self.assertEqual(self.check("same picture with a flash", transition="flash")["cuts"], [])  # one view, and a flash between
        self.assertEqual(self.check("same picture", transition="flash")["cuts"], ["s02: the flash that brings it in, at 1.50 s, isn't there"])

    def test_a_jump_in_the_sound_is_found(self):
        self.assertIn("s02: the sound jumps +7.6 dB at the cut to it, at 1.50 s", self.check("sound jumps")["jump"][0])
        self.assertEqual(self.check("sound jumps", jump="the drums come in")["jump"], [])

    def test_a_voice_that_starts_is_no_jump(self):
        self.assertEqual(self.check("voice starts", narration={"en": "one two"})["jump"], [])
        self.assertTrue(self.check("voice starts")["jump"])  # nobody said that anyone speaks

    def test_a_film_without_a_plan_is_held_against_its_own_cuts(self):
        plan = cuts.alone(self.folder / "right.mkv")
        self.assertEqual([round(s["seconds"], 1) for s in plan["shots"]], [1.5, 1.5, 1.0])
        self.assertEqual(cuts.main(["cuts.py", str(self.folder / "right.mkv")]), 0)
        self.assertEqual(cuts.main(["cuts.py", str(self.folder / "stops.mkv")]), 1)


class Parts(unittest.TestCase):
    def test_a_quiet_moment_between_words_is_what_counts_under_a_voice(self):
        rate = cuts.RATE
        hum = array("h", (round(300 * math.sin(k / 5)) for k in range(rate // 2)))
        words = array("h", (s if k % (rate // 4) < rate // 10 else round(9000 * math.sin(k / 3)) for k, s in enumerate(hum)))
        self.assertGreater(cuts.loud(words) - cuts.loud(hum), 20)
        self.assertLess(abs(cuts.loud(words, spoken=True) - cuts.loud(hum, spoken=True)), 1)

    def test_a_blow_may_hide_a_cut_and_does_not_show_a_join(self):
        plan = staged.fresh()[0]
        shots = cuts.planned(plan)
        unseen = cuts.misplaced([(36, 36)], shots)
        self.assertEqual([line.split(",")[0] for line in unseen], ["s03: the picture hardly changes at the cut to it"])
        plan["beats"][2]["effects"] = [{"what": "the hit", "shape": "impact", "at": "hero"}, {"what": "the burst", "shape": "flash", "at": "hero"}]
        # the two frames before the cut, then the flash, which goes on after it
        self.assertEqual([round(at) for at in cuts.struck(plan)], [70, 72])
        self.assertEqual(cuts.misplaced([(36, 36)], shots, blows=cuts.struck(plan)), [])
        shots[2][0].update(continuous="dust rolls across the lens")
        joined = [(*shots[2][:3], "on")]
        self.assertIn("a cut shows at 3.00 s", cuts.misplaced([(72, 72)], joined)[0])
        self.assertEqual(cuts.misplaced([(72, 72)], joined, blows=cuts.struck(plan)), [])

    def test_a_shot_that_goes_on_through_the_same_camera_has_no_cut(self):
        plan = staged.fresh()[0]
        plan["shots"][1]["camera"] = "main"
        self.assertEqual([how for *_, how in cuts.planned(plan)], ["on", "on", "on"])
        plan["shots"][1]["transition"] = "flash"
        self.assertEqual([how for *_, how in cuts.planned(plan)], ["on", "flash", "on"])


if __name__ == "__main__":
    unittest.main()
