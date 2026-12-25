"""Nothing may be made ahead of its gate, and no approval may outlive what it approved: each way round is tried here."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import fingerprints  # noqa: E402
import images  # noqa: E402
import shots  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402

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
            stage.approve(self.show, self.ep, s, said, today=DAY)

    def change(self, name, change):
        path = self.ep / f"{name}.json"
        data = json.loads(path.read_text())
        change(data)
        path.write_text(json.dumps(data))

    def entry(self):
        return stage.where(self.show, self.ep)

    def test_an_approval_is_kept_with_its_day_and_their_words(self):
        self.approve("beats", said="Looks good.")
        entry = self.entry()
        self.assertEqual(entry["at"], "layout")
        self.assertEqual((entry["approved"]["beats"]["on"], entry["approved"]["beats"]["said"]), (DAY, "Looks good."))
        self.assertIn('approved 2026-01-05: "Looks good."', "\n".join(stage.told(self.show, self.ep)))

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

    def test_no_still_is_made_before_the_layout_is_approved(self):
        def ask(**kw):
            return images.make("still", self.show, self.ep, "s01", transport=lambda *a: self.fail("it was sent"), **kw)
        self.refuses("the keyframes stage comes after beats, which isn't approved yet", ask, go=True)
        self.approve("beats")
        self.refuses("the keyframes stage comes after layout", ask, go=True)
        self.approve("layout")
        self.assertIn("not made: add --go to make it", ask()[-1])

    def test_no_take_is_made_before_the_animatic_is_approved(self):
        staged.picked(self.show, self.ep)
        self.approve("beats", "layout", "keyframes")
        self.refuses("the motion stage comes after animatic, which isn't approved yet",
                     shots.make, self.show, self.ep, "s01", go=True, transport=lambda *a: self.fail("it was sent"))

    def test_an_approval_ends_when_its_work_changes(self):
        self.approve("beats", "layout")
        self.assertEqual(stage.changed(self.show, self.ep, self.entry()), [])
        self.change("layout", lambda lay: lay["people"]["hero"].update(tall=2.4))
        self.refuses("the layout changed after it was approved on 2026-01-05", stage.need, self.show, self.ep, "keyframes")
        self.assertIn("but it has changed since", "\n".join(stage.told(self.show, self.ep)))
        self.change("layout", lambda lay: lay["people"]["hero"].update(tall=1.2))
        stage.need(self.show, self.ep, "keyframes")  # put back as it was, it holds again

    def test_a_question_to_the_person_is_no_part_of_what_they_approve(self):
        self.approve("beats", "layout")
        self.change("layout", lambda lay: lay.update(ask=["Is the giant too tall?"]))
        stage.need(self.show, self.ep, "keyframes")

    def test_a_picture_changed_under_its_name_ends_its_approval(self):
        staged.picked(self.show, self.ep)
        self.approve("beats", "layout", "keyframes")
        (self.ep / "stills" / "s02_try1.jpg").write_bytes(b"another picture")
        self.refuses("the keyframes changed after it was approved", stage.need, self.show, self.ep, "animatic")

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

    def test_an_episode_made_before_there_were_stages_works_as_it_did(self):
        prod = json.loads((self.show / "production.json").read_text())
        del prod["stage"]
        staged.write(self.show, production=prod)
        self.change("episode", lambda plan: plan.pop("beats"))
        stage.need(self.show, self.ep, "motion")
        self.assertEqual(stage.told(self.show, self.ep), ["episodes/01: made without stages"])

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

    def test_a_show_without_failures_says_so(self):
        self.assertEqual(fingerprints.report(self.show), ["no failed checks logged"])


if __name__ == "__main__":
    unittest.main()
