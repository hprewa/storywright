"""The budget estimate adds up the example by hand, and flags spend over the budget."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import budget  # noqa: E402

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
