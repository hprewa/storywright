"""The edit step: it refuses a cut with something missing, and its checks catch a bad master."""

import array
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import assemble  # noqa: E402
import images  # noqa: E402
import roughcut  # noqa: E402
import staged  # noqa: E402

STYLE = "cartoon, no text, no dialogue"
MARKED = ",setparams=range=tv:color_primaries=bt709:color_trc=iec61966-2-1:colorspace=smpte170m"


def run(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


class Assemble(unittest.TestCase):
    def setUp(self):
        self.show = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.show)
        self.plan = {"show": "T", "episode": 1, "title": "T", "target_seconds": 5, "style": STYLE,
                     "cast": [{"id": "sky", "sheet": "none"}], "shots": [
                         {"id": "s01", "seconds": 2, "picture": "a", "still_prompt": "a", "video_prompt": "a",
                          "narration": {"en": "one two"}, "speaker": "sky"},
                         {"id": "s02", "seconds": 2, "picture": "b", "still_prompt": "b", "video_prompt": "b"},
                         {"id": "s03", "seconds": 1, "picture": "card", "made_in": "edit", "card": "HI"}]}
        self.takes = {"picks": {"shots": {"s01": "a.mp4", "s02": "b.mp4"}, "voices": {"en": {"s01": "v.wav"}}},
                      "calls": []}
        for name in ("a.mp4", "b.mp4"):
            (self.show / name).write_bytes(b"x")
        self.voice("v.wav", 1.0)
        self.cast = {"sky": {"id": "sky", "effect": "sky"}}

    def voice(self, name, seconds):
        with wave.open(str(self.show / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(b"\x00\x20\x00\xe0" * int(12000 * seconds))

    def cuts(self, **kw):
        return assemble.cutting_list(self.show, self.plan, self.takes, self.cast, "en", **kw)

    def refuses(self, text, **kw):
        with self.assertRaises(images.Refused) as e:
            self.cuts(**kw)
        self.assertIn(text, str(e.exception))

    def test_shots_and_lines_are_placed_in_order(self):
        cuts = self.cuts()
        self.assertEqual([c["start"] for c in cuts], [0, 2, 4])
        self.assertEqual((cuts[0]["voice_at"], cuts[0]["effect"], cuts[2]["card"]), (0.35, "sky", "HI"))

    def test_a_line_and_a_title_can_be_timed_by_hand(self):
        self.plan["shots"][0]["voice_at"] = 0.8
        self.assertEqual(self.cuts()[0]["voice_at"], 0.8)
        self.plan["shots"][0]["voice_at"] = 1.7  # too late for a one-second line in two seconds
        self.assertEqual(self.cuts()[0]["voice_at"], 1.0)
        self.assertIn("fade=t=out:st=0.30", assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1])
        self.plan["shots"][2]["card_at"] = 0.4
        title = next(x for x in assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1].split(";")
                     if x.endswith("[vs03]"))
        self.assertIn("fade=t=in:st=0.4", title)
        self.assertNotIn("t=out", title)  # it stays to the last frame

    def test_a_missing_take_refuses(self):
        del self.takes["picks"]["shots"]["s02"]
        self.refuses("s02: no picked take")

    def test_a_take_still_to_come_shows_as_a_card_only_in_a_review(self):
        del self.takes["picks"]["shots"]["s02"]
        self.assertEqual(self.cuts(review=True)[1]["card"], "s02 to come")
        self.refuses("s02: no picked take")
        (self.show / "still.jpg").write_bytes(b"x")
        self.takes["calls"] = [{"step": "stills", "id": "s02", "status": "ok", "file": "still.jpg"}]
        self.assertEqual(self.cuts(review=True)[1]["still"], "still.jpg")

    def earlier(self, *show, shots=("s02", "s02b"), **more):
        """Two shots, of two seconds and of one, for which the edit shows stretches of earlier takes: (id, take, from, to)."""
        self.plan["shots"].insert(2, {"id": "s02b", "seconds": 1, "picture": "b", "still_prompt": "b", "video_prompt": "b"})
        self.takes["picks"]["shots"]["s02b"] = "b.mp4"
        self.takes["picks"]["instead"] = [{"shots": list(shots), "show": [dict(zip(("id", "take", "from", "to"), one)) for one in show],
                                           "why": "They like the first one better.", **more}]

    def test_the_edit_can_show_earlier_takes_in_the_place_of_shots(self):
        self.earlier(("x1", "a.mp4", 0.5, 1.5), ("x2", "b.mp4", 0, 2))
        self.plan["shots"][1].update(transition="dissolve", music_volume=0.5,
                                     sounds=[{"file": "a.mp4", "at": 0.25}, {"file": "a.mp4", "at": 1, "volume": 2}])
        self.plan["shots"][2]["sounds"] = [{"file": "b.mp4", "at": 0.5}]
        before, cuts = copy.deepcopy((self.plan, self.takes)), self.cuts()
        self.assertEqual([(c["id"], c["start"], c["seconds"], c["take"]) for c in cuts],
                         [("s01", 0, 2, "a.mp4"), ("x1", 2, 1, "a.mp4"), ("x2", 3, 2, "b.mp4"), ("s03", 5, 1, None)])
        self.assertEqual([c["trim"] for c in cuts[1:3]], [{"from": 0.5, "to": 1.5}, {"from": 0, "to": 2}])
        self.assertEqual([c["transition"][0] for c in cuts[1:3]], ["dissolve", None])  # it comes in as what it replaces did
        self.assertEqual([c["music_volume"] for c in cuts[1:3]], [0.5, 0.5])  # both begin where the first of the two shots was
        # every sound stays at its moment of the film, whatever the picture does
        self.assertEqual([(c["id"], s["file"], c["start"] + s["at"], s.get("volume")) for c in cuts for s in c["sounds"]],
                         [("x1", "a.mp4", 2.25, None), ("x2", "a.mp4", 3, 2), ("x2", "b.mp4", 4.5, None)])
        self.assertEqual((self.plan, self.takes), before)  # the plan is as it was approved

    def test_an_earlier_take_may_say_what_a_shot_says_to_the_edit(self):
        self.earlier(("x1", "a.mp4", 0, 3))
        self.takes["picks"]["instead"][0]["show"][0].update(transition="flash", holds="it ends on a face")
        shot = assemble.as_cut(self.plan, self.takes)[0]["shots"][1]
        self.assertEqual((shot["transition"], shot["holds"], shot["seconds"]), ("flash", "it ends on a face", 3))
        self.assertNotIn("take", shot)

    def test_an_earlier_take_that_does_not_fit_is_refused(self):
        right = ("x1", "a.mp4", 0, 3)
        for text, show, shots, change in (
                ("lasts 2 s, and what it replaces 3 s", ("x1", "a.mp4", 0, 2), ("s02", "s02b"), None),
                ("must name shots that follow each other", right, ("s02", "s03"), None),
                ("must name shots that follow each other", right, ("s09",), None),
                ("must name shots that follow each other", right, (), None),
                ("why", right, ("s02", "s02b"), lambda plan, run: run.update(why=" ")),
                ("'from' and 'to'", ("x1", "a.mp4", 3, 3), ("s02", "s02b"), None),
                ("two shots of the film are called s01", ("s01", "a.mp4", 0, 3), ("s02", "s02b"), None),
                ("s02b: it has a line", right, ("s02", "s02b"), lambda plan, run: plan[2].update(narration={"en": "three"})),
                ("s02: it has a look", right, ("s02", "s02b"), lambda plan, run: plan[1].update(grade={"look": "a.mp4"})),
                ("s03: it goes straight on from s02b", right, ("s02", "s02b"), lambda plan, run: plan[3].update(continues=True)),
                ("s03: it takes its sound from s02", right, ("s02", "s02b"), lambda plan, run: plan[3].update(sound_from="s02")),
                ("x1: no picked take", ("x1", "gone.mp4", 0, 3), ("s02", "s02b"), None)):
            with self.subTest(text):
                self.setUp()
                self.earlier(show, shots=shots)
                if change:
                    change(self.plan["shots"], self.takes["picks"]["instead"][0])
                self.refuses(text)

    def test_a_card_can_carry_on_the_sound_of_a_shot(self):
        self.plan["shots"][2]["sound_from"] = "s01"
        self.assertEqual(self.cuts()[2]["sound"], "a.mp4")
        self.plan["shots"][2]["sound_from"] = "s09"
        self.refuses("no picked take for the sound of 's09'")

    def test_a_shot_that_continues_the_last_has_no_dip_in_its_sound(self):
        self.plan["shots"][1]["continues"] = True
        f = assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1]
        first, second = (next(x for x in f.split(";") if x.endswith(f"[as0{n}]")) for n in (1, 2))
        self.assertIn("afade=t=in", first)
        self.assertNotIn("afade=t=out", first)
        self.assertNotIn("afade=t=in", second)

    def test_a_shot_that_goes_on_in_the_same_take_is_one_piece_of_film(self):
        self.takes["picks"].update(shots={"s01": "a.mp4", "s02": "a.mp4"},
                                   trims={"s01": {"from": 0, "to": 2}, "s02": {"from": 2, "to": 4}})
        self.plan["shots"][1].update(continues=True, ambience=0.5)
        f = assemble.graph(self.cuts(), self.show, length_of=lambda p: 9)[1]
        self.assertIn("[0:v:0]trim=0:4,setpts=(PTS-STARTPTS)/1.00000", f)
        self.assertNotIn("s02]", f)  # no second piece, so nothing to join
        self.assertIn("[on_s01][on_s03]concat=n=2:v=1", f)
        self.assertIn("volume='1*gte(t,0)+-0.5*gte(t,2)':eval=frame", f)

    def test_the_scenes_sounds_overlap_at_every_cut(self):
        f = assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1].split(";")
        first, second = (next(x for x in f if x.endswith(f"[as0{n}]")) for n in (1, 2))
        self.assertIn("afade=t=out:st=1.500:d=1.000:curve=qsin", first)
        self.assertIn("afade=t=in:d=1.000:curve=qsin", second)
        self.assertIn("adelay=72000S", second)  # heard half a second before it is seen

    def test_a_transition_moves_nothing_and_slows_a_take_only_as_far_as_it_must(self):
        self.plan["shots"][1].update(transition="dissolve")
        self.assertEqual([c["start"] for c in self.cuts()], [0, 2, 4])
        f = assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1]
        self.assertIn("[outs01]trim=start_frame=42:end_frame=54", f)  # the half second around the cut, at 48
        self.assertIn("[ins02]trim=start_frame=0:end_frame=12", f)
        self.assertIn("[out_s01][in_s02]xfade=transition=fade:duration=0.50000:offset=0", f)
        self.assertEqual(f.count("setpts=(PTS-STARTPTS)/0.88889"), 2)  # two seconds of film over 2.25
        f = assemble.graph(self.cuts(), self.show, length_of=lambda p: 3)[1]
        self.assertEqual(f.count("setpts=(PTS-STARTPTS)/1.00000"), 2)  # film to spare: nothing is slowed

    def test_a_take_too_short_for_its_transitions_refuses(self):
        self.plan["shots"][1].update(transition="page")
        with self.assertRaises(images.Refused) as e:
            assemble.graph(self.cuts(), self.show, length_of=lambda p: 1.8)
        self.assertIn("s01: 1.8 s of film can't cover 2.41667 s, transitions included: it would play at 74%",
                      str(e.exception))
        self.takes["picks"]["trims"] = {"s01": {"from": 0, "to": 1.2}}  # slowed to 60% on purpose already
        self.assertIn("/0.50000", assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1])

    def test_an_unpicked_voice_refuses_but_can_be_reviewed(self):
        self.takes["picks"]["voices"] = {}
        self.voice("long.wav", 3)
        self.takes["calls"] = [{"step": "narration", "id": "s01_en", "status": "ok", "file": f}
                               for f in ("v.wav", "long.wav")]
        self.refuses("s01: no picked voice")
        self.assertEqual(self.cuts(review=True)[0]["voice"], "v.wav")  # the newest one is too long

    def test_a_computer_can_say_a_line_for_a_review_only(self):
        self.takes["picks"]["voices"] = {}

        def say(words, narrates, seconds, out):
            self.assertEqual((words, narrates, seconds), ("one two", False, 2))  # the sky says it, not the narrator
            shutil.copy(self.show / "v.wav", out)
            return str(out)
        with mock.patch.object(roughcut, "speaks", return_value=True), mock.patch.object(roughcut, "said", side_effect=say) as said:
            filled = assemble.scratch(self.show, self.plan, self.takes, "en", self.show)
            self.assertNotIn("en", self.takes["picks"]["voices"])  # it is never a pick
            self.takes = filled
            self.assertTrue(self.cuts(review=True)[0]["voice"].endswith("s01.wav"))
            assemble.scratch(self.show, self.plan, filled, "en", self.show)  # it has a voice now, so nothing is said again
            self.assertEqual(said.call_count, 1)
        self.assertEqual(assemble.main(["assemble.py", ".", "ep", "en", "out.mp4", "--scratch"]), 2)  # without --review

    def test_a_recording_of_old_words_is_never_used(self):
        self.takes["calls"] = [{"step": "narration", "id": "s01_en", "status": "ok", "file": "v.wav",
                                "words": "one two"}]
        self.cuts()
        self.takes["calls"][0]["words"] = "an older line"
        self.refuses("s01: its picked voice says other words than the plan")
        self.takes["picks"]["voices"] = {}
        self.refuses("s01: no picked voice", review=True)

    def test_the_scene_drops_only_under_a_voice_from_the_sky(self):
        self.assertIn("[low9]", assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1])
        self.cast["sky"].pop("effect")
        self.assertNotIn("[low9]", assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1])

    def test_a_line_past_its_shot_refuses(self):
        self.voice("v.wav", 2.5)
        self.refuses("runs 0.5 s past the shot")

    def test_levels_set_in_the_plan_reach_the_mix(self):
        self.plan["shots"][0]["voice_volume"] = 1.7
        self.plan["shots"][2]["music_volume"] = 2.2
        f = assemble.graph(self.cuts(), self.show, "m.mp3", length_of=lambda p: 2)[1]
        self.assertIn("volume=1.7,adelay=350|350", f)
        self.assertIn("volume='0.35*(1+(2.2-1)*clip((t-4.0)*2", f)

    def test_the_plan_sets_how_the_music_sits(self):
        f = assemble.graph(self.cuts(), self.show, "m.mp3", length_of=lambda p: 2)[1]
        self.assertIn("volume='0.35':eval=frame,afade=t=in:d=1.5,afade=t=out:st=3:d=2[music]", f)  # under a narrator
        self.plan["music_mix"] = {"volume": 0.8, "fade_in": 0, "fade_out": 0.5}
        f = assemble.graph(self.cuts(), self.show, "m.mp3", length_of=lambda p: 2)[1]
        self.assertIn("volume='0.8':eval=frame,afade=t=out:st=4.5:d=0.5[music]", f)

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_sound_effect_lands_when_the_plan_says(self):
        for shot in self.plan["shots"][:2]:
            shot["ambience"] = 0  # so that only the effect is heard
        del self.plan["shots"][0]["narration"]
        self.plan["shots"][1]["sounds"] = [{"file": "hit.wav", "at": 0.5, "volume": 0.6}]
        self.refuses("s02: no sound file 'hit.wav'")
        run("-f", "lavfi", "-i", "sine=f=300:d=0.25", str(self.show / "hit.wav"))
        out, _ = self.film({n: "testsrc=s=320x180:r=24:d=2,format=yuv420p" + MARKED for n in ("a.mp4", "b.mp4")})
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-ac", "1", "-ar", "1000", "-f", "s16le", "-"],
                             capture_output=True, check=True).stdout
        loud = [i / 1000 for i, x in enumerate(memoryview(raw).cast("h")) if abs(x) > 1500]
        self.assertAlmostEqual(loud[0], 2.5, delta=0.03)
        self.assertAlmostEqual(loud[-1], 2.75, delta=0.03)
        self.assertIn("volume=0.6,", assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)[1])

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_whole_cut_passes_and_a_bad_one_is_caught(self):
        for name, seconds in (("a.mp4", 2), ("b.mp4", 1)):  # b is short: its last frame has to hold
            run("-f", "lavfi", "-i", f"testsrc=s=320x180:r=24:d={seconds}", "-f", "lavfi", "-i",
                f"sine=f=300:d={seconds}", "-shortest", "-pix_fmt", "yuv420p", str(self.show / name))
        (self.show / "cast.json").write_text(json.dumps({"cast": list(self.cast.values())}))
        ep = self.show / "ep"
        ep.mkdir()
        (ep / "episode.json").write_text(json.dumps(self.plan))

        def make():
            (ep / "takes.json").write_text(json.dumps(self.takes))
            return assemble.make(self.show, ep, "en", ep / "out.mp4")[1]
        self.plan["shots"][2].update(sound_from="s01", card_at=0.3)
        (ep / "episode.json").write_text(json.dumps(self.plan))
        self.assertEqual(make(), ["the picture is frozen at 3.0 s"])
        self.takes["picks"]["trims"] = {"s02": {"from": 0, "to": 1}}  # slowed to fill the shot
        self.assertEqual(make(), [])
        cuts = self.cuts()
        quiet = self.show / "quiet.mp4"
        run("-i", str(ep / "out.mp4"), "-af", "volume=-12dB", "-t", "3", str(quiet))
        wrong = " / ".join(assemble.faults(quiet, cuts))
        self.assertIn("3.0 s long; the plan says 5 s", wrong)
        self.assertIn("loudness", wrong)
        loud = self.show / "loud.mp4"
        run("-i", str(ep / "out.mp4"), "-af", "volume=20dB", str(loud))
        self.assertIn("it peaks at", " / ".join(assemble.faults(loud, cuts)))
        black = self.show / "black.mp4"
        run("-f", "lavfi", "-i", "color=black:s=320x180:r=24:d=5", "-i", str(ep / "out.mp4"), "-map", "0:v",
            "-map", "1:a", "-pix_fmt", "yuv420p", str(black))
        self.assertIn("the picture is black at 0.0 s", assemble.faults(black, cuts))

    def film(self, sources, **more):
        """Make the plan's film, small, from one lavfi picture per take."""
        for name, picture in sources.items():
            run("-f", "lavfi", "-i", picture, "-f", "lavfi", "-i", "sine=f=300:d=3", "-shortest",
                "-pix_fmt", "yuv420p", str(self.show / name))
        (self.show / "cast.json").write_text(json.dumps({"cast": list(self.cast.values())}))
        ep = self.show / "ep"
        ep.mkdir()
        (ep / "episode.json").write_text(json.dumps(self.plan))
        (ep / "takes.json").write_text(json.dumps(self.takes))
        with mock.patch.multiple(assemble, WIDTH=320, HEIGHT=180):
            return ep / "out.mp4", assemble.make(self.show, ep, "en", ep / "out.mp4", **more)[1]

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_dissolve_a_page_turn_and_a_dip_show_what_they_should(self):
        self.plan["shots"][2:] = [
            {"id": "s03", "seconds": 2, "picture": "c", "still_prompt": "c", "video_prompt": "c", "transition": "page"},
            {"id": "s04", "seconds": 2, "picture": "d", "still_prompt": "d", "video_prompt": "d", "transition": "dip"}]
        self.plan["shots"][1]["transition"] = "dissolve"
        self.plan["target_seconds"] = 8
        self.takes["picks"]["shots"].update(s03="c.mp4", s04="d.mp4")
        for name in ("c.mp4", "d.mp4"):
            (self.show / name).write_bytes(b"x")
        out, wrong = self.film({f"{n}.mp4": f"color={c}:s=320x180:r=24:d=2.5,format=yuv420p" + MARKED
                                for n, c in (("a", "red"), ("b", "blue"), ("c", "lime"), ("d", "white"))})
        self.assertNotIn("colours", " ".join(wrong))

        def colour(frame, x):
            rgb = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-vf",
                                  f"select=eq(n\\,{frame}),crop=2:2:{x}:90", "-frames:v", "1", "-f", "rawvideo",
                                  "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
            return "".join("0" if v < 60 else "1" if v > 180 else "-" for v in rgb[:3])
        self.assertEqual([colour(f, 160) for f in (41, 48, 54)], ["100", "-0-", "001"])  # red, both, blue
        self.assertEqual([colour(85, x) for x in (4, 160, 316)], ["001"] * 3)  # before the page turns
        self.assertEqual([colour(96, x) for x in (4, 110, 316)], ["001", "111", "010"])  # old, paper, new
        self.assertEqual([colour(106, x) for x in (4, 160, 316)], ["010"] * 3)  # and after it
        self.assertEqual([colour(f, 160) for f in (136, 144, 152)], ["010", "000", "111"])  # down and up again

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_draft_shows_a_still_as_it_is(self):
        """A still keeps its light in another range than a film does. Newer ffmpegs only turn it over when they are asked, and
        then what is nearly black or nearly white is lost."""
        run("-f", "lavfi", "-i", "color=0x0c0c0c:s=320x180,format=rgb24,drawbox=x=107:w=106:h=180:color=0x787878:t=fill,"
            "drawbox=x=213:w=107:h=180:color=0xf0f0f0:t=fill", "-frames:v", "1", "-update", "1", str(self.show / "still.jpg"))
        del self.takes["picks"]["shots"]["s02"]
        self.takes["calls"] = [{"step": "stills", "id": "s02", "status": "ok", "file": "still.jpg"}]
        out, _ = self.film({"a.mp4": "testsrc=s=320x180:r=24:d=2,format=yuv420p" + MARKED}, review=True)

        def light(source, x, *seek):
            return subprocess.run(["ffmpeg", "-v", "error", *seek, "-i", str(source), "-vf", f"crop=20:20:{x}:60,scale=1:1:flags=area",
                                   "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout[0]
        for x, was in ((40, 12), (140, 120), (260, 240)):
            self.assertAlmostEqual(light(out, x, "-ss", "3"), was, delta=4)

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_flash_is_white_at_the_cut_and_no_fault(self):
        self.plan["shots"][1]["transition"] = "flash"
        self.plan["shots"][2]["sound_from"] = "s01"
        out, wrong = self.film({f"{n}.mp4": f"testsrc=s=320x180:r=24:d=2.5,format=yuv420p{more}" + MARKED
                                for n, more in (("a", ""), ("b", ",hflip"))})
        self.assertEqual(wrong, [])

        def light(frame):
            data = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-vf", f"select=eq(n\\,{frame}),scale=16:9:flags=area",
                                   "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
            return min(data)
        self.assertGreater(light(48), 240)  # all white where the one shot becomes the other
        self.assertLess(light(43), 120)  # and gone an eighth of a second either way
        self.assertLess(light(53), 120)

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_grade_turns_the_light_from_one_moment_to_another(self):
        """The film is as it was filmed before, has the whole look afterwards, and its colours stay marked as they were."""
        look = self.show / "it's: a, [dusk]; look.cube"  # whatever a folder may be called
        staged.look(look, 1, 0.5, 0)
        self.plan["shots"][1].update(transition="dissolve", grade={"look": look.name, "from": 0.5, "to": 1})
        self.plan["shots"][2]["sound_from"] = "s01"
        for space in ("smpte170m", "bt709", "unknown"):
            marks = MARKED.replace("smpte170m", space)
            shutil.rmtree(self.show / "ep", ignore_errors=True)
            out, wrong = self.film({f"{n}.mp4": f"color=0x9080a0:s=320x180:r=24:d=2.5,format=yuv420p{marks},noise=alls=9:allf=t" for n in "ab"})
            self.assertEqual(wrong, [], space)

            def colour(path, frame):
                return staged.colour_at(path, (0.5, 0.5), frame / 24 - 0.01)  # ffmpeg gives the first frame that isn't earlier
            filmed, half = colour(self.show / "b.mp4", 30), [1, 0.75, 0.5]
            for frame, keeps in ((20, [1, 1, 1]), (45, [1, 1, 1]), (60, [1, 1, 1]), (66, half), (72, [1, 0.5, 0]), (94, [1, 0.5, 0])):
                for now, was, keep in zip(colour(out, frame), filmed, keeps):
                    self.assertAlmostEqual(now, was * keep, delta=6, msg=f"{space}, frame {frame}")

    def test_a_look_that_is_missing_stops_the_cut(self):
        self.plan["shots"][1]["grade"] = {"look": "dusk.cube", "from": 0.5, "to": 1}
        self.refuses("s02: there is no look 'dusk.cube'")

    def test_an_episode_made_in_stages_is_heard_through_its_beds(self):
        self.plan["beds"] = [{"file": "yard.wav", "volume": 0.3}, {"file": "wind.wav", "from": 1, "to": 3}]
        self.refuses("s01: no sound file 'yard.wav'")
        for name in ("yard.wav", "wind.wav"):
            self.voice(name, 1)
        inputs, f = assemble.graph(self.cuts(), self.show, length_of=lambda p: 2)
        self.assertEqual([i[-1] for i in inputs if "-stream_loop" in i], [str(self.show / n) for n in ("yard.wav", "wind.wav")])
        self.assertRegex(f, r"atrim=0:5\.000,volume=0\.3,afade=t=in:d=0\.3,afade=t=out:st=4\.500:d=0\.5,adelay=0S")  # under every cut
        self.assertRegex(f, r"atrim=0:2\.000,volume=1,afade=t=in:d=0\.3,afade=t=out:st=1\.500:d=0\.5,adelay=48000S")
        self.assertEqual([c["ambience"] for c in self.cuts()], [1, 1, 1])
        self.plan["beats"] = []  # made in stages: what came with the takes isn't heard
        self.assertEqual([c["ambience"] for c in self.cuts()], [0, 0, 0])

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_film_with_transitions_passes_and_its_faults_are_caught(self):
        self.plan["shots"][1]["transition"] = "dissolve"
        self.plan["shots"][2].update(sound_from="s01", card_at=0.3, transition="dip", transition_seconds=0.8)
        out, wrong = self.film({n: "testsrc=s=320x180:r=24:d=2,format=yuv420p" + MARKED for n in ("a.mp4", "b.mp4")})
        self.assertEqual(wrong, [])  # and so is a title card
        bad = self.show / "bad.mp4"
        run("-i", str(out), "-pix_fmt", "yuv444p", "-c:a", "copy", str(bad))
        self.assertEqual(assemble.faults(bad, self.cuts()),
                         ["phones may not play it: it is h264, yuv444p, aac, not h264, yuv420p, aac"])
        run("-i", str(out), "-vf", "setparams=colorspace=bt709", "-c:a", "copy", str(bad))
        self.assertIn("colours are not marked", " ".join(assemble.faults(bad, self.cuts(), self.show / "a.mp4")))
        run("-i", str(out), "-af", "volume=enable='between(t,1.97,2.03)':volume=0", "-c:v", "copy", str(bad))
        self.assertEqual(assemble.faults(bad, self.cuts()), ["the sound drops out at the cut at 2.0 s"])
        run("-i", str(out), "-af", "atrim=0:4.5", "-c:v", "copy", str(bad))
        self.assertEqual(assemble.faults(bad, self.cuts()), ["its sound ends at 4.5 s, before the picture"])
        self.plan["shots"][1]["transition"] = "dip"
        late = ["the picture is black at 2.3 s", "the picture is frozen at 2.3 s"]
        for end, says in ((2.35, []), (2.9, late)):  # up again in time, and not
            run("-i", str(out), "-vf", f"drawbox=enable='between(t,1.75,{end})':color=black:t=fill", "-c:a", "copy",
                str(bad))
            self.assertEqual(assemble.faults(bad, self.cuts()), says)

    def test_a_finished_film_can_be_a_shot(self):
        """Its picture and its sound come at the very frame, nothing of it is mirrored or faded, and it rings on into the next shot."""
        run("-f", "lavfi", "-i", "color=red:s=320x180:r=24:d=1", "-f", "lavfi", "-i", "color=lime:s=320x180:r=24:d=3", "-f", "lavfi",
            "-i", "sine=f=500:d=4:r=48000", "-filter_complex", "[0][1]concat=n=2:v=1,format=yuv420p[v]", "-map", "[v]", "-map", "2:a",
            "-af", "volume=enable='lt(t,1)':volume=0", str(self.show / "f.mp4"))
        self.plan["shots"] = [{"id": "black", "seconds": 1, "picture": "p", "made_in": "edit", "card": ""},
                              {"id": "old", "seconds": 1.5, "picture": "p", "made_in": "edit",
                               "film": {"file": "f.mp4", "from": 1, "to": 2.5, "rings": 0.5}},
                              {"id": "end", "seconds": 1.5, "picture": "p", "made_in": "edit", "card": ""}]
        out = self.show / "out.mp4"
        assemble.film(self.show, self.cuts(), None, out)
        rgb = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, check=True).stdout
        self.assertEqual([k for k in range(96) if rgb[3 * k + 1] > 100], list(range(24, 60)))  # green, and never the red before it
        self.assertFalse([k for k in range(96) if rgb[3 * k] > 100])
        pcm = array.array("h", subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "s16le", "-ac", "1", "-ar", "8000", "-"],
                                              capture_output=True, check=True).stdout)
        loud = [max(map(abs, pcm[k:k + 400])) for k in range(0, 8000 * 4 - 400, 400)]  # every 1/20 s
        self.assertLess(max(loud[:19]), 0.02 * max(loud))
        self.assertGreater(min(loud[21:49]), 0.8 * max(loud))
        self.assertGreater(loud[52], 0.3 * max(loud))
        self.assertLess(max(loud[62:]), 0.02 * max(loud))

    def test_a_finished_film_has_to_fit(self):
        run("-f", "lavfi", "-i", "color=red:s=320x180:r=24:d=2", str(self.show / "f.mp4"))
        shot = {"id": "s03", "seconds": 2, "picture": "p", "made_in": "edit", "film": {"file": "f.mp4"}}
        self.plan["shots"][2] = shot
        self.assertEqual(self.cuts()[2]["trim"], {"from": 0, "to": 2})
        shot["seconds"] = 1
        self.refuses("s03: it shows 2 s of 'f.mp4', but lasts 1 s")
        shot["seconds"], self.plan["settings"] = 2, {"aspect": "9:16"}
        self.addCleanup(assemble.shape, {})
        assemble.shape(self.plan)
        self.refuses("frame it shot by shot first")
        shot["film"]["file"] = "g.mp4"
        self.refuses("s03: there is no file 'g.mp4'")

    def test_a_card_can_be_a_picture(self):
        """A square with a hole in it, whole, on black: nothing of it is cut off, and the hole is black whatever colour it hides."""
        run("-f", "lavfi", "-i", "color=yellow:s=200x200", "-frames:v", "1", "-vf",
            "format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='255*gt(hypot(X-100,Y-100),50)'", str(self.show / "logo.png"))
        self.plan["shots"] = [{"id": "end", "seconds": 1, "picture": "p", "made_in": "edit", "card_picture": "logo.png", "card_at": 0.25}]
        out = self.show / "out.mp4"
        assemble.film(self.show, self.cuts(), None, out)
        rows = [subprocess.run(["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(out), "-frames:v", "1", "-vf", "scale=1280:720,crop=1280:1:0:360",
                                "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout for at in (0, 0.9)]
        self.assertLess(max(rows[0]), 30)
        self.assertEqual([rows[1][x] > 100 for x in (100, 270, 300, 400, 640, 900, 990, 1010, 1200)],
                         [False, False, True, True, False, True, True, False, False])


if __name__ == "__main__":
    unittest.main()
