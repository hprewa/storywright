"""Every beat says what we hear, in few words, and what it says goes on into the shots, the music, the rough cut and the sound stage."""

import contextlib
import io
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
import episode  # noqa: E402
import hear  # noqa: E402
import images  # noqa: E402
import moves  # noqa: E402
import music  # noqa: E402
import roughcut  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402


class Case(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)
        self.plan, self.lay, _ = staged.fresh()
        self.shots, self.beats = self.plan["shots"], {b["id"]: b for b in self.plan["beats"]}

    def hears(self, bid, **says):
        self.beats[bid]["hear"] = says

    def says(self, n, line, **more):
        self.shots[n].update(narration=line, **more)

    def write(self):
        staged.write(self.ep, episode=self.plan, layout=self.lay)
        return self.ep / "episode.json"

    def run_tool(self, tool, *args):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = tool.main([tool.__name__, *map(str, args)])
        return code, said.getvalue()


class ThePlan(Case):
    def expect(self, *lines):
        self.assertEqual(hear.problems(self.plan), list(lines))
        self.assertEqual([line for line in episode.problems(self.plan) if line in lines], list(lines))

    def test_a_right_plan_passes(self):
        self.expect()
        self.assertEqual(hear.unheard(self.plan), [])
        self.assertEqual(episode.problems(self.plan), [])

    def test_a_plan_from_before_there_was_any_works_as_it_did(self):
        for beat in self.plan["beats"]:
            del beat["hear"]
        self.says(1, "He ducked.")
        self.expect()
        code, said = self.run_tool(episode, "check", self.write())
        self.assertEqual(code, 0)
        self.assertIn("note: no beat says what we hear", said)
        self.assertIn("ok: 3 shots", said)
        self.assertEqual(hear.missing(self.plan), [])
        self.assertEqual(hear.turns(self.plan), dict.fromkeys(self.beats, ""))

    def test_how_it_is_written(self):
        for says, line in (
                ({"music": "none", "sound": "a hiss"}, "b1: 'hear' has 'sound'; it takes line, by, music, sounds, silence"),
                ({"music": " "}, "b1: 'music' in 'hear' must say something, or not be there"),
                ({"silence": True}, "b1: 'silence' in 'hear' must say something, or not be there"),
                ({"sounds": "a hiss"}, "b1: 'sounds' in 'hear' must be a list of sounds, in words: " + hear.EXAMPLE),
                ({"sounds": ["a", "b", "c", "d"]}, "b1: has 4 key sounds; at most 3"),
                ({"sounds": ["a long low hiss from the dark"]}, 'b1: the sound "a long low hiss from the dark" has 7 words; at most 6'),
                ({"music": "it goes on and on and gets a little louder every time"}, "b1: has 12 words for the music; at most 10"),
                ({"silence": "it holds its breath", "music": "none"}, "b1: is silent, and still has music"),
                ({"music": "none", "by": "child"}, "b1: says who speaks, but not the line"),
                ({"music": "none", "line": "Run!", "by": "aunt"}, "b1: 'aunt', who says its line, must be 'narrator' or in the cast")):
            self.hears("b1", **says)
            self.expect(line)
        self.beats["b1"]["hear"] = "a hiss"
        self.expect("b1: 'hear' must say what we hear: " + hear.EXAMPLE)

    def test_the_shots_say_the_same_lines(self):
        self.hears("b3", line="He ducked.", music="none")
        self.expect('b3: no shot that shows it says its line, "He ducked.": put it into a \'narration\'')
        self.says(0, "He ducked.")  # a shot that doesn't show that beat
        self.expect('s01: says "He ducked.", and no beat of it has that line in \'hear\'',
                    'b3: no shot that shows it says its line, "He ducked.": put it into a \'narration\'')
        self.says(0, "")
        self.says(1, "He hid.")
        self.expect('s02: says "He hid.", and no beat of it has that line in \'hear\'',
                    'b3: no shot that shows it says its line, "He ducked.": put it into a \'narration\'')
        self.plan["languages"] = ["en", "hi"]
        self.says(1, {"en": "He ducked.", "hi": "वह झुक गया।"})
        self.expect()
        self.says(1, {"en": "He ducked.", "hi": "वह झुक गया।"}, speaker="child")
        self.expect("b3: its line is said by narrator, and in s02 by child")
        self.hears("b3", line="He ducked.", by="child", music="none")
        self.expect()

    def test_a_shot_may_say_the_lines_of_two_beats_in_their_order(self):
        self.hears("b3", line="He ducked.", music="none")
        self.hears("b4", line="It ran.", music="none")
        self.says(2, "He ducked. It ran.")
        self.expect()
        self.says(2, "It ran. He ducked.")
        self.assertEqual(len(hear.problems(self.plan)), 3)


class WhatIsLeftOut(Case):
    def expect(self, *lines):
        self.assertEqual(hear.problems(self.plan), [])
        self.assertEqual(hear.unheard(self.plan), list(lines))

    def test_every_beat_says_something_new(self):
        del self.beats["b2"]["hear"]
        self.hears("b3", sounds=["the door slams"])
        self.hears("b4", music="goes on")
        self.expect(f"b2: doesn't say what we hear: {hear.EXAMPLE}",
                    'b3: doesn\'t say what the music does: a few words, "goes on" or "none"',
                    "b4: nothing new is heard in it: give it a key sound, a line or a turn of the music, or say in 'silence' why not")
        self.hears("b2", silence="everyone holds their breath")
        self.hears("b3", music="none")  # it stops here
        self.hears("b4", music="goes on", line="It ran.")
        self.says(2, "It ran.")
        self.expect()

    def test_music_that_goes_on_is_nothing_new(self):
        def turns(*says):
            for beat, music_ in zip(self.plan["beats"], says):
                beat["hear"] = {"music": music_}
            return list(hear.turns(self.plan).values())
        self.assertEqual(turns("none", "a low drum", "It goes on.", "none"), ["", "a low drum", "", "stops"])
        self.assertEqual(turns("a low drum", "stops dead", "none", "none"), ["a low drum", "stops dead", "", ""])
        self.assertEqual(turns("a flute", "goes on as before", "goes on, but slower", "the same"), ["a flute", "", "goes on, but slower", ""])

    def test_few_words_because_each_is_said_again_in_every_language(self):
        line = "One two three four five six seven eight nine ten eleven twelve thirteen."
        self.shots[1]["seconds"] = 30
        self.hears("b3", line=line, music="none")
        self.says(1, line)
        self.expect("b3: its line has 13 words; at most 12, because it is recorded again in every language")
        self.plan["rules"] = {"max_words_per_line": 13}
        self.expect()
        self.plan["rules"]["max_words_per_minute"] = 20
        self.expect("the lines have 13 words in 32.5 s; at most 10: let the pictures and the sounds tell the rest")
        self.plan["languages"] = ["en", "hi"]  # another language has as many words as it needs
        self.says(1, {"en": line, "hi": " ".join(["शब्द"] * 40)})
        del self.plan["rules"]["max_words_per_minute"]
        self.expect()

    def test_the_approval_of_the_beats_asks_for_it(self):
        def refused():
            self.write()
            with self.assertRaises(images.Refused) as e:
                stage.approve(self.show, self.ep, "beats", "Fine.")
            return str(e.exception)
        for beat in self.plan["beats"]:
            del beat["hear"]
        self.assertIn("no beat says what we hear", refused())
        self.beats["b1"]["hear"] = {"music": "none"}
        self.assertIn("b2: doesn't say what we hear", refused())
        self.assertEqual(self.run_tool(episode, "check", self.write())[0], 1)

    def test_a_sound_can_change_without_a_new_approval_of_the_pictures(self):
        self.write()
        for name in ("beats", "layout", "roughcut"):
            stage.approve(self.show, self.ep, name, "Fine.", staged.rough(self.show, self.ep) if name == "roughcut" else None)
        self.hears("b2", music="a horn", sounds=["a crack", "a gasp"])
        self.write()
        stage.need(self.show, self.ep, "keyframes", "s01")
        self.beats["b2"]["what"] = "The child is safe in the doorway."
        self.write()
        with self.assertRaises(images.Refused):
            stage.need(self.show, self.ep, "keyframes", "s01")


class WhoSpeaks(Case):
    """No lips move in a take, so nobody speaks while we can see their mouth."""

    def found(self, by="hero", n=1, line="Get in!", **shot):
        self.says(n, line, speaker=by, **shot)
        return moves.checks(self.show, self.lay, self.plan)["voice"]

    def test_we_never_see_a_face_that_speaks(self):
        said = ["s02: we see the hero's face while they say the line, and no lips move in a take: let the voice come from out of the picture, turn "
                "them away, or give the line to the narrator"]
        self.assertEqual(self.found(), said)
        self.assertEqual(self.found("narrator"), [])
        self.assertEqual(self.found(line=""), [])
        self.lay["people"]["hero"]["poses"]["stand"]["back"] = True  # he turns away
        self.assertEqual(self.found(), [])

    def test_a_voice_from_out_of_the_picture_or_from_far_off_is_fine(self):
        self.assertEqual(self.found("child"), [])  # too small in it for anybody to see her lips
        self.lay["people"]["child"]["tall"], self.shots[1]["seconds"] = 1.5, 30
        self.assertEqual(len(self.found("child")), 1)
        self.assertEqual(self.found("child", voice_at=20), [])  # she is inside the house by then
        del self.shots[1]["voice_at"]
        self.assertEqual(len(self.found("giant")), 1)
        self.shots[1]["dark"] = ["giant"]  # a dark outline has no lips
        self.assertEqual(self.found("giant"), [])


class WhereItGoes(Case):
    def test_it_is_all_told_in_order_with_its_times(self):
        self.hears("b3", music="none", line="He ducked.", sounds=["the door slams"])
        self.hears("b4", silence="it is over")
        self.says(1, "He ducked.")
        self.assertEqual(self.run_tool(hear, self.write()), (0, "\n".join([
            "Test episode 1: The Gate. What we hear:",
            "  0:00.0  s01  b1  music: a low drum starts; heavy steps",
            "  0:01.5  s01  b2  a hand slaps the ground",
            "  0:03.0  s02  b3  narrator: “He ducked.”; music: stops; the door slams",
            "  0:04.0  s03  b4  silence: it is over", ""])))
        del self.beats["b2"]["hear"]
        code, said = self.run_tool(hear, self.write())
        self.assertEqual(code, 1)
        self.assertIn("b2  (nothing yet)", said)
        self.assertIn("b2: doesn't say what we hear", said)
        self.shots[0]["beats"] = ["b1", "b9"]
        code, said = self.run_tool(hear, self.write())
        self.assertEqual(code, 1)
        self.assertIn("s01: needs its beats and a camera; there is no beat b9", said)

    def test_the_request_for_the_music_has_its_turns(self):
        self.plan["music"] = "Drums and a flute."
        self.assertIn("Drums and a flute. Moment by moment: 0:00 a low drum starts; 0:03 stops dead; 0:04 one soft flute. The track is",
                      music.description(self.plan))
        for beat in self.plan["beats"]:
            del beat["hear"]
        self.assertIn("Drums and a flute. The track is", music.description(self.plan))

    def test_every_key_sound_needs_an_effect_in_the_sound_stage(self):
        line = "{}: \"{}\" is a key sound, and nothing in {} makes it: put an effect in its 'sounds', and say what it is 'for'"
        every = [line.format("b1", "heavy steps", "s01"), line.format("b2", "a hand slaps the ground", "s01 and s02"),
                 line.format("b3", "the door slams", "s02 and s03")]
        self.assertEqual(hear.missing(self.plan), every)
        self.shots[1]["sounds"] = [{"file": "slap.wav", "at": 0, "for": "a hand slaps the ground"},
                                   {"file": "steps.wav", "at": 1, "for": "heavy steps"}]
        self.assertEqual(hear.missing(self.plan), [every[0], every[2]])  # those steps are heard too late: b1 isn't in that shot
        self.plan["beds"] = [{"file": "steps.wav", "from": "s01", "to": "s03", "for": "heavy steps"}]
        self.assertEqual(hear.missing(self.plan), [every[2]])
        film = self.ep / "film.mp4"
        film.write_bytes(b"film")
        self.write()
        with mock.patch.multiple(cuts, checks=lambda *a: {"cuts": [], "settle": [], "jump": []}), \
                mock.patch.multiple(assemble, cutting_list=lambda *a, **k: {}, faults=lambda *a: []):
            for name in ("sound", "final"):
                self.assertEqual(stage.checks(self.show, self.ep, name, film)["hear"], [every[2]])
        self.shots[2]["sounds"] = [{"file": "slam.wav", "at": 0, "for": "the door slams shut"}]
        self.assertEqual(hear.problems(self.plan), [
            "s03: the sound 'slam.wav' is \"for\" 'the door slams shut', and no beat has that among its key sounds"])

    def test_the_rough_cut_writes_what_cannot_be_heard_yet(self):
        def written(n):
            return [(text, round(start, 2), round(end, 2)) for _, text, start, end in roughcut.sounds(moves.Way(self.lay, self.plan, self.shots[n]))]
        self.assertEqual(written(0), [("music: a low drum starts", 0, 1.5), ("sound: heavy steps", 0, 1), ("sound: a hand slaps the ground", 1, 1.5)])
        self.assertEqual(written(1), [("music: stops dead", 1, 1.5), ("sound: a hand slaps the ground", 0, 1), ("sound: the door slams", 1, 1.5)])
        self.shots[2]["seconds"] = 5
        self.assertEqual(written(2), [("music: stops dead", 0, 1.5), ("music: one soft flute", 4.5, 5), ("sound: the door slams", 0, 1.5)])

    def corner(self, film, at):
        """How many dark points the film's top right corner has at a moment: the sky is bright, and the words stand on something dark."""
        run = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(film), "-frames:v", "1", "-vf", "crop=330:70:iw-340:8,format=rgb24",
                              "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        return sum(max(point) < 120 for point in zip(run[::3], run[1::3], run[2::3]))

    def test_the_words_are_in_the_film_and_a_new_sound_makes_it_out_of_date(self):
        out = self.ep / "rough.mp4"
        self.hears("b3", music="none")
        self.hears("b4", music="none", sounds=["a gasp"])
        self.shots[2]["seconds"], self.plan["target_seconds"] = 3, 6
        self.write()
        roughcut.make(self.show, self.ep, "en", out)
        for at, some in ((0.5, True), (3.2, True), (5, False), (5.8, True)):  # at 5 s the music has long stopped, and nobody has gasped yet
            self.assertEqual(self.corner(out, at) > 1000, some, (at, self.corner(out, at)))
        self.hears("b4", music="none", sounds=["a sigh"])
        self.write()
        self.assertEqual(roughcut.problems(self.show, self.ep, out), ["it was made before s03 changed: make it again"])

    def test_the_page_of_the_rough_cut_has_it(self):
        self.hears("b4", music="one soft flute", line="It ran.")
        self.says(2, "It ran.")
        self.write()
        page = board.rough_page(self.show, self.ep, staged.rough(self.show, self.ep))
        for words in ("3 shots, 4 s, 2 words to say.", "<dt>We hear</dt><dd>the music: a low drum starts; heavy steps; a hand slaps the ground</dd>",
                      "<dt>We hear</dt><dd>the music: stops dead; the door slams</dd>", "<dt>The line</dt><dd>“It ran.”</dd>"):
            self.assertIn(words, page)


if __name__ == "__main__":
    unittest.main()
