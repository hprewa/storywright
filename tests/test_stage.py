"""Nothing may be made ahead of its gate, and no approval may outlive what it approved: each way round is tried here."""

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import assemble  # noqa: E402
import beats  # noqa: E402
import cards  # noqa: E402
import cuts  # noqa: E402
import episode  # noqa: E402
import fingerprints  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import scale  # noqa: E402
import shots  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402
import takes  # noqa: E402

DAY = "2026-01-05"


class Stages(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)

    def refuses(self, words, what, *args, **kw):
        with self.assertRaises(images.Refused) as e:
            what(*args, **kw)
        self.assertIn(words, str(e.exception))

    def approve(self, *stages, said="Fine."):
        for s in stages:
            stage.approve(self.show, self.ep, s, said, staged.rough(self.show, self.ep) if s == "roughcut" else None, today=DAY)

    def change(self, name, change):
        path = self.ep / f"{name}.json"
        data = json.loads(path.read_text())
        change(data)
        path.write_text(json.dumps(data))

    def entry(self):
        return stage.where(self.show, self.ep)

    def face(self, who, **faces):
        """Name faces of somebody in the show's cast.json, or take them out again (None)."""
        path = self.show / "cast.json"
        data = json.loads(path.read_text())
        theirs = next(c for c in data["cast"] if c["id"] == who)["expressions"]
        theirs.update(faces)
        for name in [name for name, sheet in theirs.items() if sheet is None]:
            del theirs[name]
        path.write_text(json.dumps(data))

    def test_an_approval_is_kept_with_its_day_and_their_words(self):
        self.approve("beats", said="Looks good.")
        entry = self.entry()
        self.assertEqual(entry["at"], "layout")
        self.assertEqual((entry["approved"]["beats"]["on"], entry["approved"]["beats"]["said"]), (DAY, "Looks good."))
        self.assertIn('approved 2026-01-05: "Looks good."', "\n".join(stage.told(self.show, self.ep)))

    def test_the_status_says_how_many_tries_each_kept_still_took(self):
        said = lambda: "\n".join(stage.told(self.show, self.ep))  # noqa: E731
        self.assertNotIn("stills:", said())
        with images.locked(self.ep) as takes:
            takes["calls"] = [{"step": step, "id": sid, "cost": cost} for step, sid, cost in (
                ("stills", "s01", 0.07), ("stills", "s01", 0.07), ("stills", "s01_end", 0.07), ("stills", "s02", 0), ("shots", "s01", 0.2))]
        self.assertIn("stills: 3 paid tries, none kept yet", said())
        with images.locked(self.ep) as takes:
            takes["picks"] = {"stills": {"s01": "a.jpg"}, "ends": {"s01": "b.jpg"}, "shots": {"s01": "c.mp4"}}
        self.assertIn("stills: 3 paid tries for 2 kept, 1.5 each", said())

    def test_stages_go_in_order_and_need_their_words(self):
        self.refuses("it is at 'beats', so 'layout' can't be approved now", self.approve, "layout")
        self.refuses("needs the person's own words", stage.approve, self.show, self.ep, "beats", "  ")
        self.assertEqual(self.entry()["approved"], {})

    def test_nothing_is_approved_over_a_failed_check(self):
        self.change("episode", lambda plan: plan["beats"][2]["who"].pop("child"))
        self.refuses("child was there in b2 and is gone", self.approve, "beats")
        self.assertEqual(self.entry()["approved"], {})
        logged = fingerprints.read(self.ep)
        self.assertEqual([(f["stage"], f["check"], f["shot"]) for f in logged], [("beats", "plan", "b3")])

    def test_light_that_somebody_would_paint_is_found_at_the_beats_and_at_the_rough_cut(self):
        self.assertEqual(stage.checks(self.show, self.ep, "beats")["light"], [])
        self.change("episode", lambda plan: plan["beats"][3].pop("filmed"))
        self.refuses("b4: the edit draws the light over the take", self.approve, "beats")
        self.assertEqual(self.entry()["approved"], {})
        film = staged.rough(self.show, self.ep)
        self.assertEqual(stage.checks(self.show, self.ep, "roughcut", film)["light"], stage.checks(self.show, self.ep, "beats")["light"])

    def test_no_still_is_made_before_the_rough_cut_is_approved(self):
        def ask(**kw):
            return images.make("still", self.show, self.ep, "s01", transport=lambda *a: self.fail("it was sent"), **kw)
        self.refuses("the keyframes stage comes after beats, which isn't approved yet", ask, go=True)
        self.approve("beats")
        self.refuses("the keyframes stage comes after layout", ask, go=True)
        self.approve("layout")
        self.refuses("the keyframes stage comes after roughcut", ask, go=True)
        self.approve("roughcut")
        self.assertIn("not made: add --go to make it", ask()[-1])

    def test_nothing_is_paid_for_before_the_rough_cut_is_approved(self):
        """A sheet has no gate of its own, and a voice or a song could be bought at any time: they all go through one door."""
        def buy(step, go=lambda: {}):
            return images.paid_call(self.show, self.ep, step, "hero", "model", 0.01, 15, self.ep / step / "hero", "try", go,
                                    lambda reply: ("image/png", b"bytes"))
        for s in ("beats", "layout", "roughcut"):
            for step in ("cast", "stills", "shots", "narration", "music"):
                self.refuses(f"nothing is paid for before the rough cut is approved, and this episode is at '{s}'", buy, step,
                             lambda: self.fail("it was sent"))
            self.approve(s)
        self.assertEqual(images.load_takes(self.ep)["calls"], [])
        self.assertIn("hero_try1.png", buy("cast"))

    def test_a_sheet_is_printed_but_not_made_before_the_rough_cut(self):
        def sheet(**kw):
            return images.make("sheet", self.show, self.ep, "hero", transport=lambda *a: self.fail("it was sent"), **kw)
        self.assertIn("not made: add --go to make it", sheet()[-1])
        self.refuses("nothing is paid for before the rough cut is approved", sheet, go=True)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(cards.main(["cards.py", "--sheets", str(self.show), str(self.ep)]), 1)
        self.assertIn("nothing is paid for before the rough cut", said.getvalue())

    def test_the_rough_cut_is_approved_on_a_film_whose_moves_are_planned(self):
        self.approve("beats", "layout")
        self.refuses("the roughcut is judged by watching it: give the file", stage.approve, self.show, self.ep, "roughcut", "It reads.")
        self.change("episode", lambda plan: plan["shots"][2].pop("does"))
        self.refuses("s03: the giant and the hero are in the picture with nothing to do", self.approve, "roughcut")
        self.change("episode", lambda plan: plan["shots"][2].update(does={"hero": "gets up and grins", "giant": "stumbles back"}))
        old = staged.rough(self.show, self.ep)
        self.change("episode", lambda plan: plan["shots"][0].update(seconds=1.7))
        self.refuses("it was made before s01 changed: make it again", stage.approve, self.show, self.ep, "roughcut", "It reads.", old)
        self.approve("roughcut", said="It reads.")
        self.assertEqual((self.entry()["at"], self.entry()["approved"]["roughcut"]["file"]), ("keyframes", "rough.mp4"))

    def test_the_stills_follow_the_rough_cut(self):
        """Who does what, and the cameras, are settled by it. How long a shot lasts is locked with the animatic."""
        self.approve("beats", "layout", "roughcut")
        self.change("episode", lambda plan: plan["shots"][0].update(seconds=1.8))
        stage.need(self.show, self.ep, "keyframes")
        for change in (lambda plan: plan["shots"][1]["does"].update(giant="only looks surprised"),
                       lambda plan: plan["shots"][1].update(continuous="dust")):
            before = (self.ep / "episode.json").read_text()
            self.change("episode", change)
            self.refuses("the roughcut changed after it was approved on 2026-01-05", stage.need, self.show, self.ep, "keyframes")
            (self.ep / "episode.json").write_text(before)

    def test_an_episode_past_the_rough_cut_before_there_was_one_goes_on(self):
        staged.picked(self.show, self.ep)
        self.approve("beats", "layout", "roughcut", "keyframes")
        entry = self.entry()
        del entry["approved"]["roughcut"]
        stage.write(self.show, self.ep, entry)
        stage.need(self.show, self.ep, "animatic")
        stage.paid(self.show, self.ep)
        self.assertIn("roughcut  none: this episode was past it before there was one", "\n".join(stage.told(self.show, self.ep)))
        stage.back(self.show, self.ep, "keyframes", "One still is wrong.")
        stage.need(self.show, self.ep, "keyframes")
        stage.back(self.show, self.ep, "layout", "The hero is too small.")  # from here on it is made like any other
        self.approve("layout")
        self.refuses("the keyframes stage comes after roughcut", stage.need, self.show, self.ep, "keyframes")
        self.refuses("nothing is paid for before the rough cut", stage.paid, self.show, self.ep)

    def test_no_take_is_made_before_the_animatic_is_approved(self):
        staged.picked(self.show, self.ep)
        self.approve("beats", "layout", "roughcut", "keyframes")
        self.refuses("the motion stage comes after animatic, which isn't approved yet",
                     shots.make, self.show, self.ep, "s01", go=True, transport=lambda *a: self.fail("it was sent"))

    def test_an_approval_ends_when_its_work_changes(self):
        self.approve("beats", "layout", "roughcut")
        self.assertEqual(stage.changed(self.show, self.ep, self.entry()), [])
        self.change("layout", lambda lay: lay["people"]["hero"].update(tall=2.4))
        self.refuses("the layout changed after it was approved on 2026-01-05", stage.need, self.show, self.ep, "keyframes")
        self.assertIn("but it has changed since", "\n".join(stage.told(self.show, self.ep)))
        self.change("layout", lambda lay: lay["people"]["hero"].update(tall=1.2))
        stage.need(self.show, self.ep, "keyframes")  # put back as it was, it holds again

    def test_the_words_for_a_picture_are_part_of_what_is_approved(self):
        """They stand in for the beat's own, and a model paints whatever they name."""
        self.approve("beats", "layout", "roughcut")
        self.change("episode", lambda plan: plan["shots"][0].update(shows={"start": "The hero hears a giant's step."}))
        self.refuses("the beats changed after it was approved on 2026-01-05", stage.need, self.show, self.ep, "keyframes")

    def test_what_is_on_people_can_still_be_written_when_the_beats_are_approved(self):
        """Dust that nobody had written down was missing from fifty stills. It moves nobody; but a door that opens is another picture."""
        self.approve("beats", "layout", "roughcut")
        drawn = [layout.drawn_from(self.show, layout.load(self.ep), episode.load(self.ep / "episode.json"), f) for f in beats.frames(staged.PLAN)]
        self.change("episode", lambda plan: [plan["beats"][1]["state"].update(hero="dust on his back"), plan["beats"][2].pop("state")])
        self.refuses("the beats changed", stage.need, self.show, self.ep, "keyframes")
        self.change("episode", lambda plan: plan["beats"][2].update(state={"door": "shut", "hero": "dust on his back and in his hair"}))
        stage.need(self.show, self.ep, "keyframes")
        plan = episode.load(self.ep / "episode.json")
        self.assertEqual([layout.drawn_from(self.show, layout.load(self.ep), plan, f) for f in beats.frames(plan)], drawn)
        self.change("episode", lambda plan: plan["beats"][2]["state"].update(door="open"))
        self.refuses("the beats changed", stage.need, self.show, self.ep, "keyframes")

    def test_a_question_to_the_person_is_no_part_of_what_they_approve(self):
        self.approve("beats", "layout", "roughcut")
        self.change("layout", lambda lay: lay.update(ask=["Is the giant too tall?"]))
        stage.need(self.show, self.ep, "keyframes")

    def test_a_face_that_another_episode_needs_ends_no_approval(self):
        """One boy is in many episodes. A face drawn for the next one made the layout of the last one look changed."""
        self.approve("beats", "layout", "roughcut")
        self.face("hero", laughing="cast/faces/hero_laughing.png")
        stage.need(self.show, self.ep, "keyframes")
        self.assertNotIn("changed since", "\n".join(stage.told(self.show, self.ep)))
        self.face("hero", calm="cast/faces/hero_laughing.png")  # but this one its own beats show
        self.refuses("the layout changed after it was approved on 2026-01-05", stage.need, self.show, self.ep, "keyframes")

    def test_a_face_that_only_the_open_picture_shows_may_still_change(self):
        self.change("episode", lambda plan: plan["beats"][2]["who"]["giant"].update(face="dazed"))
        self.face("giant", dazed="cast/faces/giant_shocked.png")
        self.leave_open("s02_end")
        self.face("giant", dazed="cast/faces/giant_angry.png")
        stage.need(self.show, self.ep, "keyframes", "s01")
        self.face("giant", angry="cast/faces/giant_shocked.png")
        self.refuses("the layout changed", stage.need, self.show, self.ep, "keyframes", "s01")

    def test_a_layout_sealed_with_every_face_still_holds_and_is_sealed_anew(self):
        """So it was done until 30 December 2026, and nobody is asked for the same yes twice."""
        self.face("hero", laughing="cast/faces/hero_laughing.png")
        self.approve("beats", "layout")
        entry = self.entry()
        done = entry["approved"]["layout"]
        now, older = done["seal"], stage.seal(self.show, self.ep, "layout", unpainted=done["unpainted"], every_face=True)
        self.assertNotEqual(now, older)
        done["seal"] = older
        stage.write(self.show, self.ep, entry)
        self.assertEqual(stage.changed(self.show, self.ep, self.entry()), [])
        self.face("hero", sad="cast/faces/hero_laughing.png")
        self.assertEqual(stage.changed(self.show, self.ep, self.entry()), ["layout"])  # nobody can tell any more which faces it was sealed with
        self.face("hero", sad=None)
        self.approve("roughcut")
        self.assertEqual(self.entry()["approved"]["layout"]["seal"], now)
        self.face("hero", sad="cast/faces/hero_laughing.png")
        self.assertEqual(stage.changed(self.show, self.ep, self.entry()), [])

    def test_two_episodes_can_each_have_a_face_of_the_same_name(self):
        """Both had drawn "calm" for the same boy, each on a sheet of its own, and one cast.json has room for one of them."""
        def own(sheet):
            staged.write(self.ep, cast={"cast": [{"id": "hero", "expressions": {"calm": sheet}}]})
        own("cast/faces/hero_calm.png")
        self.approve("beats", "layout", "roughcut")
        self.face("hero", calm="cast/faces/hero_scared.png")  # the other episode's
        stage.need(self.show, self.ep, "keyframes")
        own("cast/faces/hero_scared.png")
        self.refuses("the layout changed after it was approved on 2026-01-05", stage.need, self.show, self.ep, "keyframes")

    def test_only_the_faces_that_its_beats_show_wait_for_a_sheet(self):
        self.face("child", laughing="cast/faces/none_yet.png", scared="cast/faces/none_yet_either.png")
        self.approve("beats", "layout")
        self.assertEqual(self.entry()["approved"]["layout"]["unpainted"]["faces"], [["child", "scared"]])

    def test_a_picture_changed_under_its_name_ends_its_approval(self):
        staged.picked(self.show, self.ep)
        self.approve("beats", "layout", "roughcut", "keyframes")
        (self.ep / "stills" / "s02_try1.jpg").write_bytes(b"another picture")
        self.refuses("the keyframes changed after it was approved", stage.need, self.show, self.ep, "animatic")

    def test_an_earlier_take_in_the_edit_ends_the_approval_of_the_edit_and_of_nothing_before_it(self):
        staged.picked(self.show, self.ep)
        for name in ("old", "take1"):
            (self.show / f"{name}.mp4").write_text(name)
        with images.locked(self.ep) as log:
            log["picks"]["shots"] = {s["id"]: "take1.mp4" for s in staged.PLAN["shots"]}
        done = {s: {"on": DAY, "said": "Fine.", "seal": stage.seal(self.show, self.ep, s)} for s in stage.STAGES[:-1]}
        stage.write(self.show, self.ep, {"at": "final", "approved": done})
        self.assertEqual(stage.changed(self.show, self.ep, self.entry()), [])
        with images.locked(self.ep) as log:
            log["picks"]["instead"] = [
                {"shots": ["s02"], "show": [{"id": "x1", "take": "old.mp4", "from": 0, "to": 1.5}], "why": "They like it better."}]
        self.assertEqual(stage.changed(self.show, self.ep, self.entry()), ["edit"])
        self.assertIn("in the place of s02: x1 (old.mp4): They like it better.", "\n".join(stage.told(self.show, self.ep)))
        # and it is that take that is approved, not whatever comes under its name later
        done["edit"]["seal"] = stage.seal(self.show, self.ep, "edit")
        stage.write(self.show, self.ep, {"at": "final", "approved": done})
        self.assertEqual(stage.changed(self.show, self.ep, self.entry()), [])
        (self.show / "old.mp4").write_text("another")
        self.assertEqual(stage.changed(self.show, self.ep, self.entry()), ["edit"])

    def test_the_gate_of_the_edit_holds_the_film_against_the_edit_with_its_earlier_takes(self):
        with images.locked(self.ep) as log:
            log["picks"] = {"instead": [{"shots": ["s02"], "why": "Better.", "show": [
                {"id": "x1", "take": "old.mp4", "from": 0, "to": 0.5}, {"id": "x2", "take": "old.mp4", "from": 2, "to": 3}]}]}
        film, seen = staged.rough(self.show, self.ep), []
        with mock.patch.object(cuts, "checks", side_effect=lambda file, plan: seen.append([s["id"] for s in plan["shots"]]) or {
                "cuts": [], "settle": [], "jump": []}):
            found = stage.checks(self.show, self.ep, "edit", film)
        self.assertEqual((seen, found["instead"]), ([["s01", "x1", "x2", "s03"]], []))
        with images.locked(self.ep) as log:
            log["picks"]["instead"][0]["show"].pop()
        self.assertRegex("; ".join(stage.checks(self.show, self.ep, "edit", film)["instead"]), "lasts 0.5 s, and what it replaces 1.5 s")

    def test_an_earlier_take_that_is_written_wrongly_is_named_and_does_not_stop_the_tool(self):
        staged.picked(self.show, self.ep)
        done = {s: {"on": DAY, "said": "Fine.", "seal": stage.seal(self.show, self.ep, s)} for s in stage.STAGES[:-1]}
        stage.write(self.show, self.ep, {"at": "final", "approved": done})
        for show in ([{"take": "old.mp4", "from": 0, "to": 1.5}], [{"id": "x1", "from": 0, "to": 1.5}],
                     [{"id": "x1", "take": "old.mp4", "from": "0", "to": 1.5}], [{"id": "x1", "take": "old.mp4"}], []):
            with images.locked(self.ep) as log:
                log["picks"]["instead"] = [{"shots": ["s02"], "show": show, "why": "Better."}]
            with self.subTest(show=show):
                self.assertEqual(stage.changed(self.show, self.ep, self.entry()), ["edit"])
                self.assertIn("in the place of s02: every stretch in 'show' needs", "\n".join(stage.told(self.show, self.ep)))

    def test_a_stage_taken_back_takes_the_later_ones_with_it(self):
        self.approve("beats", "layout")
        self.refuses("say why", stage.back, self.show, self.ep, "beats", "")
        stage.back(self.show, self.ep, "beats", "The ending changed.", today=DAY)
        entry = self.entry()
        self.assertEqual((entry["at"], entry["approved"]), ("beats", {}))
        self.assertEqual(entry["taken_back"], [{"on": DAY, "stage": "beats", "why": "The ending changed."}])
        self.refuses("isn't approved, so there is nothing to take back", stage.back, self.show, self.ep, "layout", "Why not.")

    def test_a_stage_judged_by_watching_needs_its_file(self):
        self.refuses("the animatic is judged by watching it: give the file", stage.checks, self.show, self.ep, "animatic")

    def test_a_plan_with_beats_must_begin_its_stages(self):
        prod = json.loads((self.show / "production.json").read_text())
        del prod["stage"]
        staged.write(self.show, production=prod)
        self.refuses("begin with stage.py start", stage.need, self.show, self.ep, "keyframes")
        stage.begin(self.show, self.ep)
        self.assertEqual(self.entry(), {"at": "beats", "approved": {}})
        self.refuses("already has its stages", stage.begin, self.show, self.ep)

    def test_a_look_is_part_of_what_is_approved_from_the_stills_on(self):
        """The board shows the stills with the look on them, and the film when it comes in."""
        def seals():
            return {s: stage.seal(self.show, self.ep, s) for s in stage.STAGES}
        self.assertEqual(stage.content(self.show, self.ep, "animatic")[0], ["s01", 1.5, None, None])  # without one nothing is new
        plan = staged.dusk(self.show, self.ep)[0]
        staged.picked(self.show, self.ep, plan=plan)
        before = seals()
        staged.look(self.show / staged.LOOK, 1, 0.9, 0.7)
        self.assertEqual({s for s, seal in seals().items() if seal != before[s]}, {"keyframes", "animatic", "edit", "final"})
        staged.look(self.show / staged.LOOK, 1, 0.8, 0.5)
        self.assertEqual(seals(), before)
        plan["shots"][0]["grade"]["to"] = 1.2
        staged.write(self.ep, episode=plan)
        self.assertEqual({s for s, seal in seals().items() if seal != before[s]}, {"animatic", "edit", "final"})

    def test_another_language_leaves_what_was_approved_in_the_first_as_it_is(self):
        """The others follow once the episode is locked: they may not make its own film look changed."""
        def seals():
            return {s: stage.seal(self.show, self.ep, s) for s in stage.STAGES}

        def say(narration, voices, languages=("en",)):
            self.change("episode", lambda p: (p.update(languages=list(languages)), p["shots"][1].update(narration=narration)))
            staged.write(self.ep, takes={"calls": [], "picks": {"voices": voices}})
        en = {"en": {"s02": "audio/en/s02_take1.wav"}}
        say({"en": "Run!"}, en)
        before = seals()
        say({"en": "Run!", "hi": "भागो!"}, {**en, "hi": {"s02": "audio/hi/s02_take1.wav"}}, ("en", "hi"))
        self.assertEqual(seals(), before)
        say("Run!", en)  # words without a language are the first one's
        self.assertEqual(seals(), before)
        for narration, voices in (({"en": "Hide!", "hi": "भागो!"}, en), ({"en": "Run!", "hi": "भागो!"}, {"en": {"s02": "audio/en/s02_take2.wav"}})):
            say(narration, voices, ("en", "hi"))
            self.assertEqual({s for s, seal in seals().items() if seal != before[s]}, {"sound", "final"})

    def leave_open(self, *names):
        for s in ("beats", "layout", "roughcut"):
            stage.approve(self.show, self.ep, s, "Yes to all but the end of s02.", staged.rough(self.show, self.ep) if s == "roughcut" else None,
                          leave=names, today=DAY)

    def test_an_approval_may_leave_a_picture_open(self):
        """"Yes to everything but this one" lets the others be made, and nothing that shows the same moment."""
        self.leave_open("s02_end")
        self.assertEqual(self.entry()["approved"]["layout"]["open"], ["s02_end"])
        self.assertIn('approved 2026-01-05: "Yes to all but the end of s02.", but for s02_end', "\n".join(stage.told(self.show, self.ep)))
        send = mock.Mock(side_effect=images.Refused("sent"))
        self.refuses("sent", images.make, "still", self.show, self.ep, "s01", go=True, transport=send)
        for name, words in (("s02_end", "s02_end isn't approved yet"), ("s03", "s03 shows the same moment as s02_end, which isn't approved yet")):
            with mock.patch.object(images, "job", return_value=("stills", "words", [], self.ep / "stills" / name)):
                self.refuses(words, images.make, "still", self.show, self.ep, name, go=True, transport=send)
        self.assertEqual(send.call_count, 1)

    def test_only_what_the_open_picture_alone_uses_may_still_change(self):
        self.leave_open("s02_end")
        self.change("episode", lambda plan: plan["beats"][2].update(what="The hero crouches under the hand."))
        self.change("layout", lambda lay: lay["people"]["hero"]["poses"]["crouch"].update(tall=0.7))
        self.change("episode", lambda plan: plan["shots"][1].update(shows={"end": "The hero crouches."}))
        stage.need(self.show, self.ep, "keyframes", "s01")
        for change, words in ((lambda lay: lay["people"]["hero"]["poses"]["stand"].update(tall=0.7), "the layout changed"),
                              (lambda lay: lay["places"]["yard"]["spots"].update({"by the door": [-2, 10]}), "the layout changed"),
                              (lambda lay: lay["places"]["yard"]["cameras"]["main"].update(lens=1.2), "the layout changed")):
            before = (self.ep / "layout.json").read_text()
            self.change("layout", change)
            self.refuses(words, stage.need, self.show, self.ep, "keyframes", "s01")
            (self.ep / "layout.json").write_text(before)
        self.change("episode", lambda plan: plan["beats"][1].update(what="The giant's hand is on the hero."))
        self.refuses("the beats changed", stage.need, self.show, self.ep, "keyframes", "s01")

    def test_the_gate_stays_shut_until_the_open_picture_is_approved_by_itself(self):
        self.leave_open("s02_end")
        staged.picked(self.show, self.ep)
        self.refuses("s02_end isn't approved yet", self.approve, "keyframes")
        film = staged.rough(self.show, self.ep)
        self.refuses("needs the person's own words", stage.approve, self.show, self.ep, "s02_end", " ", film)
        self.change("layout", lambda lay: lay["people"]["hero"]["poses"]["crouch"].update(tall=0.03))
        self.refuses("the automatic checks come first: s02 end: hero is only 1%", stage.approve, self.show, self.ep, "s02_end",
                     "Now it's right.", film)
        self.change("layout", lambda lay: lay["people"]["hero"]["poses"]["crouch"].update(tall=0.6))
        self.refuses("the roughcut is judged by watching it: give the file", stage.approve, self.show, self.ep, "s02_end", "Now it's right.")
        stage.approve(self.show, self.ep, "s02_end", "Now it's right.", film, today="2026-01-06")
        done = self.entry()["approved"]["layout"]
        self.assertNotIn("open", done)
        self.assertEqual(done["said"], "Yes to all but the end of s02.")
        self.assertEqual(done["then"], [{"on": "2026-01-06", "of": "s02_end", "said": "Now it's right."}])
        self.assertIn('s02_end on 2026-01-06: "Now it\'s right."', "\n".join(stage.told(self.show, self.ep)))
        self.approve("keyframes")
        self.change("layout", lambda lay: lay["people"]["hero"]["poses"]["crouch"].update(tall=0.7))  # it is approved now as well
        self.refuses("the layout changed", stage.need, self.show, self.ep, "animatic")

    def test_a_picture_is_only_left_open_by_name_and_before_it_is_made(self):
        self.refuses("the plan has no picture 's09'", stage.approve, self.show, self.ep, "beats", "All but one.", leave=["s09"])
        self.refuses("there is no open picture 's02_end'", stage.approve, self.show, self.ep, "s02_end", "Fine.")
        self.approve("beats", "layout", "roughcut")
        staged.picked(self.show, self.ep)
        self.refuses("only the beats, the layout and the roughcut", stage.approve, self.show, self.ep, "keyframes", "All but one.", leave=["s02_end"])

    def test_the_command_leaves_a_picture_open_and_approves_it_later(self):
        def run(*args):
            return stage.main(["stage.py", "approve", str(self.show), str(self.ep), *args])
        film = str(staged.rough(self.show, self.ep))
        self.assertEqual([run("beats", "All but one.", "--open=s02_end"), run("layout", "All but one.", "--open=s02_end"),
                          run("roughcut", "All but one.", film, "--open=s02_end")], [0, 0, 0])
        self.assertEqual(run("s02_end", "Now it's right.", film), 0)
        self.assertEqual(self.entry()["at"], "keyframes")
        self.assertEqual([d.get("open") for d in self.entry()["approved"].values()], [None, None, None])
        self.assertEqual(run("s02_end", "Again."), 2)

    def test_an_episode_made_before_there_were_stages_works_as_it_did(self):
        prod = json.loads((self.show / "production.json").read_text())
        del prod["stage"]
        staged.write(self.show, production=prod)
        self.change("episode", lambda plan: plan.pop("beats"))
        stage.need(self.show, self.ep, "motion")
        self.assertEqual(stage.told(self.show, self.ep), ["episodes/01: made without stages"])

    def test_every_tool_hears_what_is_so_in_this_episode_alone(self):
        staged.write(self.ep, cast={"cast": [{"id": "hero", "look": "a blue boy with a scarf", "key": None, "expressions": {"calm": "calm_2.png"}},
                                             {"id": "guest", "name": "Guest", "sheet": "cast/guest.png", "look": "an old man"}]})
        hero = {"look": "a blue boy with a scarf", "expressions": {"calm": "calm_2.png", "scared": "cast/faces/hero_scared.png"}}
        for cast in (images.cast_of(self.show, self.ep), layout.opened(self.show, self.ep)[2], assemble.opened(self.show, self.ep)[2],
                     shots.called_in(self.show, self.ep)[1]):
            self.assertEqual({k: cast["hero"].get(k) for k in hero}, hero)
            self.assertNotIn("key", cast["hero"])  # null takes away what the show's cast.json says
            self.assertEqual((cast["guest"]["look"], cast["giant"]), ("an old man", staged.CAST[2]))
        self.assertEqual(images.cast_of(self.show), {c["id"]: c for c in staged.CAST})  # and no other episode hears of it
        self.assertIn("an old man", images.job("sheet", self.show, self.ep, "guest")[1])
        with mock.patch.object(images, "make", side_effect=lambda *a, using, **kw: using):
            self.assertEqual(images.fix(self.show, self.ep, "s01", "Put him in.", using=["guest"]), ["cast/guest.png"])
        staged.write(self.ep, cast={"cast": [{"id": "herro", "expressions": {"calm": "calm_2.png"}}]})
        self.refuses("the show's cast.json has no 'herro'", images.cast_of, self.show, self.ep)

    def test_the_command_says_what_is_wrong_and_fails(self):
        self.assertEqual(stage.main(["stage.py", "approve", str(self.show), str(self.ep), "dance", "Fine."]), 2)
        self.assertEqual(stage.main(["stage.py", "approve", str(self.show), str(self.ep), "layout", "Fine."]), 1)
        self.assertEqual(stage.main(["stage.py", "check", str(self.show), str(self.ep)]), 0)


class Fingerprints(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)

    def test_a_failure_is_logged_once(self):
        line = "s02: s02_take1.mp4: it slows to a stop before the cut"
        self.assertEqual(fingerprints.log(self.ep, "motion", "settle", [line, line], today=DAY), 1)
        self.assertEqual(fingerprints.log(self.ep, "motion", "settle", [line], today="2026-01-06"), 0)
        self.assertEqual(fingerprints.read(self.ep), [{"on": DAY, "stage": "motion", "check": "settle", "shot": "s02", "what": line}])

    def test_the_shot_is_found_wherever_the_line_names_it(self):
        fingerprints.log(self.ep, "layout", "layout", ["b3: no spot", "s14b end: too small", "the landmark needs its height"])
        self.assertEqual([f["shot"] for f in fingerprints.read(self.ep)], ["b3", "s14b", None])

    def test_what_keeps_coming_back_is_called_out(self):
        fingerprints.log(self.ep, "motion", "settle", [f"s0{n}: it slows to a stop" for n in (1, 2)])
        self.assertNotIn("keeps coming back", "\n".join(fingerprints.report(self.show)))
        fingerprints.log(self.ep, "motion", "settle", ["s03: it slows to a stop"])
        fingerprints.log(self.ep, "layout", "layout", ["b3: no spot"])
        report = fingerprints.report(self.show)
        self.assertIn("  3 x motion, settle: in 3 places", report[0])
        self.assertIn("keeps coming back", report[0])
        self.assertNotIn("keeps coming back", report[2])

    def test_work_still_to_do_is_no_failure(self):
        lines = ["s01 start: no picked still yet", "s02 end: the hero is 30% bigger than the size the lineup gives them there"]
        self.assertEqual(fingerprints.log(self.ep, "keyframes", "scale", lines), 1)
        self.assertEqual([f["shot"] for f in fingerprints.read(self.ep)], ["s02"])

    def test_a_fault_that_is_still_there_in_the_next_film_counts_again(self):
        line = "s02: the sound jumps +5.0 dB at the cut to it, at 1.50 s"
        for name, new in (("v1", 1), ("v1", 0), ("v2", 1)):
            self.assertEqual(fingerprints.log(self.ep, "sound", "jump", [line], f"out/{name}.mp4", today=DAY), new)
        self.assertEqual([f["file"] for f in fingerprints.read(self.ep)], ["v1.mp4", "v2.mp4"])

    def test_the_checks_log_what_they_find_without_waiting_for_the_gate(self):
        show, ep, wrong = str(self.show), str(self.ep), ["s02: something is wrong with it"]
        for tool, asked, gives, args, logged in (
                (takes, "side_by_side", [{"settle": wrong, "smear": []}], ["check", show, ep, "s02", "a.mp4"], [("motion", "settle")]),
                (takes, "picked", {"picked": ["s01: no picked take yet"], "smear": wrong}, ["picked", show, ep], [("motion", "smear")]),
                (takes, "colours_of_stills", wrong, ["stills", show, ep], [("keyframes", "colour")]),
                (scale, "seen", (wrong, []), ["stills", show, ep], [("keyframes", "scale")]),
                (cuts, "checks", {"cuts": wrong, "settle": wrong, "jump": wrong}, ["v1.mp4", ep],
                 [("edit", "cuts"), ("edit", "settle"), ("sound", "jump")])):
            with self.subTest(asked), mock.patch.object(tool, asked, return_value=gives):
                self.assertEqual(tool.main([tool.__name__, *args]), 1)
                self.assertEqual([(f["stage"], f["check"]) for f in fingerprints.read(self.ep)], logged)
                (self.ep / "fingerprints.jsonl").unlink()

    def test_a_show_without_failures_says_so(self):
        self.assertEqual(fingerprints.report(self.show), ["no failed checks logged"])


if __name__ == "__main__":
    unittest.main()
