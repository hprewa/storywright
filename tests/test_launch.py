"""The launch check passes the example and catches each planted fault with its own message."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import launch  # noqa: E402

EXAMPLE = ROOT / "examples" / "thirsty-crow"


def load(name):
    return json.loads((EXAMPLE / name).read_text(encoding="utf-8"))


def found(change_launch=None, change_episode=None, with_episode=True):
    plan, ep = load("launch.json"), load("episode.json")
    if change_launch:
        change_launch(plan)
    if change_episode:
        change_episode(ep)
    return launch.problems(plan, ep if with_episode else None)


class Example(unittest.TestCase):
    def test_example_passes(self):
        self.assertEqual(found(), [])

    def test_upload_plan_phase_1(self):
        lines = launch.uploads(load("launch.json"), load("episode.json"))
        self.assertIn("  youtube: one video, audio tracks and captions in en, hi", lines)
        self.assertFalse(any("bilibili" in line for line in lines))

    def test_upload_plan_china_phase(self):
        plan = load("launch.json")
        plan["active_phase"] = 3
        lines = launch.uploads(plan, load("episode.json"))
        self.assertIn("  bilibili: 1 upload(s), one per language: zh-Hans", lines)
        self.assertIn("    bilibili needs the AI-generated content label on every upload", lines)
        self.assertIn("  youtube: one video, audio tracks and captions in en, hi, es, pt-BR, id, zh-Hans", lines)


class PlantedFaults(unittest.TestCase):
    def expect(self, words, **kw):
        lines = found(**kw)
        self.assertTrue(lines, "the planted fault was not caught")
        self.assertTrue(any(words in line for line in lines), f"no message with {words!r}: {lines}")

    def test_language_in_two_phases(self):
        self.expect("'hi' is already in phase 1",
                    change_launch=lambda p: p["phases"][3]["languages"].append("hi"))

    def test_unknown_platform(self):
        self.expect("platform 'douyin' is not described",
                    change_launch=lambda p: p["phases"][2]["platforms"].append("douyin"))

    def test_bad_language_code(self):
        self.expect("'Hindi' is not a language code",
                    change_launch=lambda p: p["phases"][1]["languages"].append("Hindi"))

    def test_primary_not_in_phase_1(self):
        self.expect("must be in phase 1", change_launch=lambda p: p.update(primary="es"))

    def test_active_phase_out_of_range(self):
        self.expect("active_phase must be between 1 and 4",
                    change_launch=lambda p: p.update(active_phase=7))

    def test_phases_out_of_order(self):
        self.expect("numbered 1, 2, 3", change_launch=lambda p: p["phases"][1].update(id=5))

    def test_episode_missing_live_language(self):
        self.expect("no 'es', which phase 2 (World) is live in",
                    change_launch=lambda p: p.update(active_phase=2))

    def test_missing_title(self):
        self.expect("no title in 'hi'", change_episode=lambda e: e["publish"]["hi"].pop("title"))

    def test_title_too_long(self):
        self.expect("title is 120 characters",
                    change_episode=lambda e: e["publish"]["en"].update(title="x" * 120))

    def test_missing_description(self):
        self.expect("no description in 'en'",
                    change_episode=lambda e: e["publish"]["en"].update(description=" "))

    def test_episode_faults_come_through(self):
        self.expect("episode: s01:", change_episode=lambda e: e["shots"][0].update(seconds=30))

    def test_launch_alone_needs_no_episode(self):
        self.assertEqual(found(with_episode=False), [])


if __name__ == "__main__":
    unittest.main()
