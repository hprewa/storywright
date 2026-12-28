"""The budget estimate adds up the example by hand, and flags spend over the budget."""

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import budget  # noqa: E402
import images  # noqa: E402
import music  # noqa: E402
import shots  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402
import voices  # noqa: E402

EXAMPLE = ROOT / "examples" / "thirsty-crow"


def load(name):
    return json.loads((EXAMPLE / name).read_text(encoding="utf-8"))


PRICES = json.loads((ROOT / "tests" / "prices.json").read_text(encoding="utf-8"))  # a list that never changes
REAL = json.loads((ROOT / "prices.json").read_text(encoding="utf-8"))


def costs(prod=None, launch=None):
    rows = budget.estimate(prod or load("production.json"), load("episode.json"), PRICES, launch)
    return {step: round(cost, 4) for step, _, cost, _ in rows}


class Sums(unittest.TestCase):
    """Worked by hand from tests/prices.json: 4 video shots of 6, 7, 8 and 7 s (28 s), 32 s narrated."""

    def test_stills(self):
        self.assertAlmostEqual(costs()["stills"], 8 * 0.134, places=4)

    def test_shots(self):
        self.assertAlmostEqual(costs()["shots"], 2 * 28 * 0.023 + 28 * 0.104, places=4)

    def test_narration_per_language(self):
        one = 32 * 2 * 32 * 9.0 / 1e6
        self.assertAlmostEqual(costs()["narration"], 2 * one, places=4)

    def test_live_languages_from_launch(self):
        launch = load("launch.json")
        launch["active_phase"] = 2
        one = 32 * 2 * 32 * 9.0 / 1e6
        self.assertAlmostEqual(costs(launch=launch)["narration"], 5 * one, places=4)

    def test_short_shot_billed_at_minimum(self):
        prod = load("production.json")
        plan = load("episode.json")
        plan["shots"][0]["seconds"] = 2
        rows = budget.estimate(prod, plan, PRICES)
        shots = [c for s, _, c, _ in rows if s == "shots"][0]
        self.assertAlmostEqual(shots, 2 * 25 * 0.023 + 25 * 0.104, places=4)

    def test_hand_route_costs_nothing(self):
        lines, over = budget.report(load("production.json"), load("episode.json"), PRICES)
        self.assertFalse(over)
        self.assertIn("API spend $0.04 of a $15.00 budget", "\n".join(lines))
        self.assertTrue(any("shots" in l and "to run by hand (by API: $4.20)" in l for l in lines))


class OverBudget(unittest.TestCase):
    def test_all_api_over_a_small_budget(self):
        prod = load("production.json")
        prod["routes"] = {step: "api" for step in budget.STEPS}
        prod["budget_per_episode"] = 2.0
        lines, over = budget.report(prod, load("episode.json"), PRICES)
        self.assertTrue(over)
        text = "\n".join(lines)
        self.assertIn("over budget by $3.61", text)
        self.assertLess(text.index("    shots:"), text.index("    stills:"))

    def test_bad_route(self):
        prod = load("production.json")
        prod["routes"]["shots"] = "flow"
        self.assertTrue(any("must be 'api' or 'hand'" in p for p in budget.problems(prod, PRICES)))

    def test_bad_resolution(self):
        prod = load("production.json")
        prod["resolution"]["final"] = "8k"
        self.assertTrue(any("resolution 'final'" in p for p in budget.problems(prod, PRICES)))


class OwnLimit(unittest.TestCase):
    """One episode may cost less, or more, than the show's others."""

    def setUp(self):
        self.show, self.ep = staged.show(self)
        self.prod = json.loads((self.show / "production.json").read_text())

    def write(self, **more):
        (self.show / "production.json").write_text(json.dumps({**self.prod, **more}))

    def test_an_episode_has_its_own_or_the_shows(self):
        for budgets, most in (({}, 15.0), ({"episodes/01": 4}, 4), ({"episodes/01": 40.5}, 40.5), ({"episodes/02": 4}, 15.0)):
            self.assertEqual(budget.limit({**self.prod, "budgets": budgets}, self.show, self.ep), most)

    def test_a_limit_for_no_episode_and_one_that_is_no_number_are_refused(self):
        """With its folder written wrong, the episode would go on with the show's limit, and nobody would know."""
        for budgets, says in (({"episodes/1": 4}, ["production: 'budgets' has a limit for 'episodes/1', and there is no such episode"]),
                              ({"episodes/01": "4"}, ["production: the limit for 'episodes/01' in 'budgets' must be a number, not \"4\""]),
                              ({"episodes/01": 4}, [])):
            self.assertEqual(budget.problems({**self.prod, "budgets": budgets}, REAL, self.show), says)

    def test_the_estimate_is_held_against_it(self):
        def run():
            with contextlib.redirect_stdout(io.StringIO()) as said:
                code = budget.main(["budget.py", str(self.show / "production.json"), str(self.ep / "episode.json")])
            return code, said.getvalue()
        code, said = run()
        self.assertEqual((code, "of a $15.00 budget" in said), (0, True), said)
        self.write(budgets={"episodes/01": 1})
        code, said = run()
        self.assertEqual((code, "of a $1.00 budget" in said, "over budget by" in said), (1, True, True), said)
        self.write(budgets={"episodes/one": 1})
        self.assertEqual(run(), (1, "production: 'budgets' has a limit for 'episodes/one', and there is no such episode\n"))

    def test_whatever_costs_money_stops_at_it(self):
        self.write(budgets={"episodes/01": 0.0001})
        plan = staged.fresh()[0]
        plan["music"], plan["shots"][0]["narration"], plan["beats"][0]["hear"]["line"] = "A calm flute.", "It came.", "It came."
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep, plan=plan)
        with images.locked(self.ep) as log:
            log["calls"] = [{"step": "shots", "id": "s01", "status": "ok", "file": "episodes/01/take.mp4", "resolution": "360p", "seconds": 4, "cost": 0}]
        (self.ep / "take.mp4").write_bytes(b"a take")
        cast = images.read(self.show / "cast.json")
        staged.write(self.show, cast={**cast, "cast": [*cast["cast"], {"id": "narrator", "name": "The narrator", "voice": "Warm, slow."}]})
        with mock.patch.object(stage, "need"):  # the gates have tests of their own
            for name, ask in {"a still": lambda: images.make("still", self.show, self.ep, "s01"),
                              "a take": lambda: shots.make(self.show, self.ep, "s01"),
                              "a take put right": lambda: shots.fix(self.show, self.ep, "s01", "Less dust."),
                              "a line": lambda: voices.make(self.show, self.ep, "s01", "en", voice="Kore"),
                              "the music": lambda: music.make(self.show, self.ep)}.items():
                with self.subTest(name), self.assertRaisesRegex(images.Refused, r"over budget: .* the budget is \$0\.00"):
                    ask()

    def test_no_tool_reads_the_shows_figure_by_itself(self):
        self.assertEqual([p.name for p in (ROOT / "tools").glob("*.py") if '["budget_per_episode"]' in p.read_text(encoding="utf-8")], ["budget.py"])


class MadeInStages(unittest.TestCase):
    """Three shots of 1.5, 1.5 and 1 s with a start and an end still each, and a second more film at both ends of a clip."""

    def rows(self, change=lambda plan: None, **prod):
        plan = staged.fresh()[0]
        change(plan)
        found = budget.estimate({**load("production.json"), **prod}, plan, PRICES)
        return {step: (round(cost, 4), work) for step, _, cost, work in found}

    def test_every_keyframe_is_counted_with_its_tries(self):
        self.assertEqual(self.rows()["stills"], (round(9 * 0.134, 4), "9 still images (6 keyframes, 1.5 tries each)"))
        self.assertEqual(self.rows(tries_per_still=2)["stills"][0], round(12 * 0.134, 4))

    def test_a_picture_that_is_shown_twice_is_made_once(self):
        found = self.rows(lambda plan: plan["shots"][1].update(camera="main"), tries_per_still=1)
        self.assertEqual(found["stills"][1], "4 still images (4 keyframes, 1 tries each)")

    def test_the_seconds_nobody_sees_are_paid_for(self):
        self.assertAlmostEqual(self.rows()["shots"][0], 11 * (2 * 0.023 + 0.104), places=4)  # 4, 4 and 3 s

    def test_the_length_filmed_is_the_length_billed(self):
        shots = staged.fresh()[0]["shots"]
        self.assertEqual([budget.filmed(s, PRICES) for s in shots], [4, 4, 3])
        self.assertEqual(budget.filmed({**shots[0], "seconds": 4}, PRICES, (0, 1)), 5)
        self.assertEqual(budget.filmed({"seconds": 1.5}, PRICES), 3)  # not made in stages: as it was
        self.assertEqual(budget.filmed({**shots[0], "film_seconds": 6}, PRICES), 6)


class PricesFile(unittest.TestCase):
    def test_every_price_has_a_source_and_date(self):
        self.assertRegex(REAL["as_of"], r"^\d{4}-\d{2}-\d{2}$")
        for key in ("image", "video", "speech", "music"):
            self.assertTrue(REAL[key].get("source"), key)
            self.assertTrue(REAL[key].get("model"), key)

    def test_the_real_list_prices_an_episode(self):
        self.assertEqual(budget.problems(load("production.json"), REAL), [])
        rows = budget.estimate(load("production.json"), load("episode.json"), REAL)
        self.assertTrue(all(cost > 0 for step, _, cost, _ in rows if step != "cast"), rows)


if __name__ == "__main__":
    unittest.main()
