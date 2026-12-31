"""The episode check passes the example and catches each planted fault with its own message."""

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import cards  # noqa: E402
import episode  # noqa: E402
import images  # noqa: E402
import narration  # noqa: E402

EXAMPLE = ROOT / "examples" / "thirsty-crow" / "episode.json"


def example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def planted(change):
    plan = example()
    change(plan)
    return episode.problems(plan)


class Example(unittest.TestCase):
    def test_example_passes(self):
        self.assertEqual(episode.problems(example()), [])

    def test_cli_exit_codes(self):
        ok = subprocess.run([sys.executable, str(ROOT / "tools" / "episode.py"), "check", str(EXAMPLE)],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout)


class PlantedFaults(unittest.TestCase):
    """Each fault must fail, and the message must say what is wrong."""

    def expect(self, change, words):
        found = planted(change)
        self.assertTrue(found, "the planted fault was not caught")
        self.assertTrue(any(words in line for line in found), f"no message with {words!r}: {found}")

    def test_shot_too_long(self):
        self.expect(lambda p: p["shots"][0].update(seconds=12), "longer than one generation")

    def test_too_many_words(self):
        self.expect(lambda p: p["shots"][1]["narration"].update(en="word " * 40), "at most 17 fit")

    def test_missing_language(self):
        self.expect(lambda p: p["shots"][2]["narration"].pop("hi"), "s03: no narration in 'hi'")

    def test_unlisted_language(self):
        self.expect(lambda p: p["shots"][0]["narration"].update(ta="ஒரு காகம்"),
                    "s01: narration in 'ta', which is not in the episode's languages")
        self.expect(lambda p: p["shots"][0].update(delivery={"en": "slowly", "h1": "quickly"}),
                    "s01: delivery in 'h1', which is not in the episode's languages")

    def test_each_language_has_its_own_pace(self):
        def change(p):
            p["rules"]["max_words_per_second"]["hi"] = 1.0
        self.expect(change, "s01: 12 words of narration (hi) in 6 s; at most 6 fit")

    def test_plain_string_is_the_primary_language(self):
        def change(p):
            p["languages"] = ["en"]
            for shot in p["shots"]:
                shot["narration"] = shot["narration"]["en"]
        self.assertEqual(planted(change), [])

    def test_unknown_cast(self):
        self.expect(lambda p: p["shots"][2].update(cast=["fox"]), "'fox' is not in the cast")

    def test_missing_video_prompt(self):
        self.expect(lambda p: p["shots"][0].pop("video_prompt"), "needs a video_prompt")

    def test_total_off_target(self):
        self.expect(lambda p: p.update(target_seconds=60), "the target is 60 s")

    def test_duplicate_id(self):
        self.expect(lambda p: p["shots"][1].update(id="s01"), "id used twice")

    def test_bad_id(self):
        self.expect(lambda p: p["shots"][1].update(id="shot2"), "id must look like s01")

    def test_style_allows_text(self):
        self.expect(lambda p: p.update(style="Painted cartoon, no dialogue."), "must ask for 'no text'")

    def test_style_allows_dialogue(self):
        self.expect(lambda p: p.update(style="Painted cartoon, no text."), "must ask for 'no dialogue'")

    def test_unknown_speaker(self):
        self.expect(lambda p: p["shots"][1].update(speaker="fox"), "speaker 'fox' must be")

    def test_transitions(self):
        def second(**kw):
            return lambda p: p["shots"][1].update(kw)
        self.assertEqual(planted(second(transition="dissolve")), [])
        self.expect(second(transition="wipe"), "s02: transition must be one of ['dip', 'dissolve', 'flash', 'page']")
        self.expect(second(transition_seconds=1), "s02: transition_seconds needs a transition")
        self.expect(second(transition="page", transition_seconds=0), "s02: transition_seconds must be more than 0")
        self.expect(second(transition="dip", continues=True), "s02: it goes straight on from the shot before")
        self.expect(lambda p: p["shots"][0].update(transition="dissolve"), "s01: it is the first shot")
        self.expect(second(transition="dissolve", transition_seconds=8), "s02: its transitions take 4 s of its 7 s")

    def test_filming(self):
        self.expect(lambda p: p["shots"][0].update(film_seconds=3), "s01: film_seconds must be from 6 to 8")
        self.expect(lambda p: p["shots"][0].update(film_seconds=9), "s01: film_seconds must be from 6 to 8")
        self.expect(lambda p: p["shots"][0].update(video_refs=["fox"]), "s01: video_refs: 'fox' is not in the shot")
        self.expect(lambda p: p["shots"][0].update(move={"who": "the crow"}), "s01: a move needs 'who' and 'do'")
        self.assertEqual(planted(lambda p: p["shots"][0].update(
            film_seconds=7, video_refs=["crow"], move={"who": "the crow", "do": "Flap twice."})), [])

    def test_the_threat_is_in_every_fight_shot(self):
        fight = {"threat": "crow", "from": "s01", "to": "s03"}
        self.assertEqual(planted(lambda p: p.update(fight=fight)), [])

        def leave_it_out(p):
            p.update(fight=fight)
            p["shots"][1]["cast"] = []
        self.expect(leave_it_out, "s02: 'crow' is the threat of the fight and isn't in the shot")

        def show_its_shadow(p):
            leave_it_out(p)
            p["shots"][1]["threat_seen"] = "its shadow on the wall"
        self.assertEqual(planted(show_its_shadow), [])

        def start_without_it(p):
            p.update(fight=fight)
            p["shots"][0].update(cast=[], threat_seen="its shadow on the ground")
        self.expect(start_without_it, "s01: the fight starts here, so 'crow' itself must be on screen")

    def test_a_fight_names_a_threat_and_its_shots(self):
        self.expect(lambda p: p.update(fight={"threat": "eagle", "from": "s01", "to": "s03"}), "fight: 'eagle' is not in the cast")
        self.expect(lambda p: p.update(fight={"threat": "crow", "from": "s01", "to": "s99"}), "fight: there is no shot 's99'")
        self.expect(lambda p: p.update(fight={"threat": "crow", "from": "s03", "to": "s01"}), "fight: s03 comes after s01")
        self.expect(lambda p: p["shots"][1].update(threat_seen=" "), "s02: threat_seen must say what of it we see")

    def test_how_the_music_sits_is_checked(self):
        def mix(**kw):
            return lambda p: p.update(music_mix=kw)
        self.expect(mix(loudness=1), "music_mix has 'loudness'; it takes volume, fade_in and fade_out")
        self.expect(mix(volume="loud"), "music_mix: volume must be 0 or more")
        self.expect(mix(fade_out=-1), "music_mix: fade_out must be 0 or more")
        self.assertEqual(planted(mix(volume=0.8, fade_in=0)), [])

    def test_a_sound_effect_needs_a_file_and_a_time_in_its_shot(self):
        def sounds(*found):
            return lambda p: p["shots"][0].update(sounds=list(found))
        self.expect(sounds({"at": 1}), "s01: a sound needs a 'file'")
        for at in (-0.1, 6, "soon", None):
            self.expect(sounds({"file": "a.wav", "at": at}), "s01: the sound 'a.wav' must start from 0 to 6 s")
        self.expect(sounds({"file": "a.wav", "at": 1, "volume": -1}), "s01: the sound 'a.wav' has a volume below 0")
        self.assertEqual(planted(sounds({"file": "a.wav", "at": 0}, {"file": "a.wav", "at": 5.9, "volume": 2})), [])

    def test_a_grade_is_a_look_and_the_time_it_takes(self):
        """The light of a shot was to turn while it was filmed. A video model changes the place along with it."""
        def graded(**more):
            return lambda p: p["shots"][1].update(grade={"look": "looks/dusk.cube", "from": 1, "to": 2.5, **more})
        self.assertEqual(planted(graded()), [])
        self.assertEqual(planted(graded(**{"from": 0, "to": 7})), [])
        self.expect(lambda p: p["shots"][1].update(grade="dusk"), "s02: its grade must be a 'look' with 'from' and 'to'")
        for look in ("looks/dusk.jpg", "", None):
            self.expect(graded(look=look), "s02: the look of its grade must be a .cube file")
        for times in ({"from": 2.5}, {"from": -1}, {"to": 7.1}, {"to": "soon"}, {"from": None}):
            self.expect(graded(**times), "s02: its grade must run 'from' one moment 'to' a later one, within its 7 s")
        self.expect(graded(strength=0.5), "s02: its grade has 'strength'; it takes look, from and to")

    def test_a_grade_needs_a_take_of_its_own(self):
        def then(n, **more):
            def change(p):
                p["shots"][1].update(grade={"look": "dusk.cube", "from": 1, "to": 2})
                p["shots"][n].update(more)
            return change
        self.expect(then(1, continues=True), "s02: a grade needs a take of its own")
        self.expect(then(2, continues=True), "s02: a grade needs a take of its own, and s03 goes straight on from this one")
        self.expect(then(1, made_in="edit"), "s02: a grade turns the light of a take, and this shot is made in the edit")

    def test_cast_member_can_speak_off_screen(self):
        def change(p):
            p["shots"][1]["speaker"] = "crow"
            p["cast"][0]["voice"] = "a small, croaky voice"
        self.assertEqual(planted(change), [])
        plan = example()
        change(plan)
        text = narration.script(plan, "en")
        self.assertIn("spoken by crow, off screen", text)
        self.assertIn("Voice of crow: a small, croaky voice", text)

    def test_missing_picture(self):
        self.expect(lambda p: p["shots"][3].update(picture=""), "needs a picture")

    def test_the_thumbnail_is_one_of_the_pictures(self):
        self.expect(lambda p: p.update(thumbnail="s99"), "the thumbnail is 's99', which is no picture of the plan")
        for name in ("s01", "s01_end"):
            plan = example()
            plan["thumbnail"] = name
            self.assertEqual(episode.problems(plan), [])

    def test_edit_shot_needs_no_prompts(self):
        self.assertEqual(planted(lambda p: p["shots"][4].pop("narration")), [])


class Words(unittest.TestCase):
    def test_hindi_words_counted_by_spaces(self):
        self.assertEqual(episode.words("एक गर्मी के दिन, एक कौआ"), 6)
        self.assertEqual(episode.words("One hot summer — a crow."), 5)


class Narration(unittest.TestCase):
    def test_captions_sit_on_their_shots(self):
        srt = narration.captions(example(), "hi")
        self.assertIn("00:00:06,000 --> 00:00:13,000", srt)
        self.assertIn("00:00:28,000 --> 00:00:32,000\nजहाँ चाह, वहाँ राह।", srt)

    def test_script_per_language(self):
        text = narration.script(example(), "en")
        self.assertIn("[s03] 13.0-21.0 s (at most 8.0 s)", text)
        self.assertIn("Voice: warm storyteller, slow and gentle", text)

    def test_the_script_lists_only_the_names_its_language_says(self):
        plan = example()
        plan["shots"][0]["narration"] = {"en": "Ganga saw a crow.", "hi": "गंगा ने एक कौआ देखा।"}
        plan["pronounce"] = {"Ganga": "GUN-gaa", "गंगा": "with a soft g", "Yamuna": "YUH-moo-naa"}
        self.assertIn("Say these names as: Ganga = GUN-gaa\n", narration.script(plan, "en"))
        self.assertIn("Say these names as: गंगा = with a soft g\n", narration.script(plan, "hi"))


class Cards(unittest.TestCase):
    def test_one_card_per_video_shot(self):
        text = cards.cards(example())
        self.assertEqual(text.count("\n## s"), 4)
        self.assertIn("s03_take2.mp4", text)
        self.assertIn("Hand route: run these on your own subscription", text)
        self.assertIn("Made in the edit, no cards: s05", text)

    def test_style_added_to_every_prompt(self):
        plan = example()
        text = cards.cards(plan)
        self.assertEqual(text.count(plan["style"]), 8)

    def show(self, *cast, drawn=("style/ref.png",)):
        """A show whose episode needs `cast`, and where only the `drawn` files exist yet."""
        show = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, show)
        for name in drawn:
            (show / name).parent.mkdir(exist_ok=True)
            (show / name).write_bytes(b"drawn")
        cast = [{"name": c["id"].title(), "look": "a bird", **c} for c in cast]
        (show / "cast.json").write_text(json.dumps({"cast": cast}))
        (show / "production.json").write_text(json.dumps({"sheet_refs": ["style/ref.png"]}))
        (show / "episode.json").write_text(json.dumps({**example(), "cast": cast}))
        return show

    def sheets(self, *cast, **kw):
        show = self.show(*cast, **kw)
        return cards.sheet_cards(show, show, episode.load(show / "episode.json"))

    CROW = {"id": "crow", "sheet": "cast/crow.png"}
    CLAY = {"id": "clay", "sheet": "cast/clay.png", "sheet_prompt": "The attached crow, in clay.",
            "sheet_refs": ["cast/crow.png"]}

    def test_sheet_cards_are_for_the_sheets_still_to_make(self):
        voice = {"id": "sky", "sheet": "none (voice only)"}
        text = self.sheets(self.CROW, self.CLAY, voice, drawn=["cast/crow.png"])
        self.assertEqual(text.count("\n## "), 1)
        self.assertIn("## 1. Clay", text)
        self.assertIn("**Attach:** cast/crow.png\n", text)
        self.assertIn("> The attached crow, in clay.\n", text)
        self.assertIn("`clay.png`", text)

    def test_a_sheet_card_can_attach_an_earlier_cards_picture(self):
        text = self.sheets(self.CROW, self.CLAY)
        self.assertIn("**Attach:** style/ref.png\n", text)
        self.assertIn("**Attach:** cast/crow.png (the picture from card 1)\n", text)

    def test_a_sheet_card_refuses_a_picture_nobody_has(self):
        with self.assertRaises(images.Refused) as e:
            self.sheets(self.CLAY, self.CROW)  # the clay one needs the crow, which comes after it
        self.assertIn("clay attaches cast/crow.png, which isn't in the show and no earlier card makes", str(e.exception))

    def test_a_sheet_card_is_wide_unless_the_entry_says_otherwise(self):
        show = self.show(self.CROW, {**self.CLAY, "sheet_aspect": "9:16"})
        plan = episode.load(show / "episode.json")
        plan.setdefault("settings", {})["aspect"] = "9:16"
        text = cards.sheet_cards(show, show, plan)
        self.assertIn("Settings: image, 16:9. Save as `crow.png`", text)
        self.assertIn("Settings: image, 9:16. Save as `clay.png`", text)

    def test_sheet_cards_from_the_command_line(self):
        show = self.show(self.CROW, self.CLAY)
        run = subprocess.run([sys.executable, str(ROOT / "tools" / "cards.py"), "--sheets", str(show), str(show),
                              str(show / "sheets.md")], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual((show / "sheets.md").read_text().count("\n## "), 2)

    def test_a_card_for_each_filmed_move(self):
        plan = example()
        plan["shots"][0]["move"] = {"who": "the crow", "do": "Stand still, then flap both arms twice."}
        text = cards.move_cards(plan)
        self.assertEqual(text.count("\n## "), 1)
        self.assertIn("Stand still, then flap both arms twice.", text)
        self.assertIn("`s01_move.mp4`", text)
        for tip in ("sideways", "whole body", "3 to 5 seconds", "adult"):
            self.assertIn(tip, text)

    def test_a_plan_with_no_moves_says_so(self):
        self.assertIn("No shot", cards.move_cards(example()))

    def test_refuses_a_failing_plan(self):
        bad = copy.deepcopy(example())
        bad["shots"][0]["seconds"] = 20
        path = ROOT / "tests" / "_bad_plan.json"
        path.write_text(json.dumps(bad), encoding="utf-8")
        try:
            run = subprocess.run([sys.executable, str(ROOT / "tools" / "cards.py"), str(path)],
                                 capture_output=True, text=True)
        finally:
            path.unlink()
        self.assertEqual(run.returncode, 1)
        self.assertIn("does not pass the check", run.stdout)


if __name__ == "__main__":
    unittest.main()
