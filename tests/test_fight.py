"""A fight is filmed in exchanges, and the edit cuts each into short pieces: from the plan to the film, every tool has to mean the same moments by
them, and a fight that drags, never rests or beats like a machine is found while it is still words."""

import contextlib
import copy
import io
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import animatic  # noqa: E402
import assemble  # noqa: E402
import beats  # noqa: E402
import board  # noqa: E402
import budget  # noqa: E402
import cuts  # noqa: E402
import episode  # noqa: E402
import hear  # noqa: E402
import images  # noqa: E402
import layout  # noqa: E402
import moves  # noqa: E402
import roughcut  # noqa: E402
import shots  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402
import takes  # noqa: E402

PIECES = [{"to": 0.5}, {"from": 0.7, "to": 1.2, "on": "giant"}, {"to": 1.7}]  # 1.5 s out of an exchange of 1.7


class Case(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)
        self.plan, self.lay, _ = staged.fresh()
        self.shot = self.plan["shots"][1]
        self.shot["cuts"] = copy.deepcopy(PIECES)

    def way(self):
        return moves.Way(self.lay, self.plan, self.shot)

    def save(self):
        staged.write(self.ep, episode=self.plan, layout=self.lay)

    def run_tool(self, tool, *args):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = tool.main([tool.__name__, *map(str, args)])
        return code, said.getvalue()


class Moments(unittest.TestCase):
    def setUp(self):
        self.shot = {"id": "s08", "seconds": 1.5, "beats": ["b1", "b2"], "cuts": PIECES}

    def test_a_piece_begins_where_the_last_one_ended_unless_it_says_so(self):
        found = [[round(p[k], 6) for k in ("from", "to", "at", "until")] for p in beats.pieces(self.shot)]
        self.assertEqual(found, [[0, 0.5, 0, 0.5], [0.7, 1.2, 0.5, 1], [1.2, 1.7, 1, 1.5]])
        whole, = beats.pieces({"id": "s09", "seconds": 4})
        self.assertEqual((whole["from"], whole["to"], whole["at"], whole["until"]), (0, 4, 0, 4))

    def test_the_film_and_what_happens_in_a_shot_run_on_their_own_clocks(self):
        for film, action in ((0, 0), (0.4, 0.4), (0.5, 0.7), (0.9, 1.1), (1.5, 1.7), (9, 1.7)):
            self.assertAlmostEqual(beats.taken(self.shot, film), action)
        for action, film in ((0.4, 0.4), (0.6, 0.5), (0.7, 0.5), (1.1, 0.9), (1.7, 1.5)):  # 0.6 is cut out: the film goes on after it
            self.assertAlmostEqual(beats.shown(self.shot, action), film)
        self.assertEqual((beats.action(self.shot), beats.times(self.shot)), (1.7, [0, 1.7]))

    def test_all_that_happens_is_filmed_and_paid_for(self):
        prices = {"video": {"min_seconds": 3}}
        self.assertEqual(budget.filmed({**self.shot, "seconds": 2.9, "cuts": [{"to": 1.4}, {"from": 3, "to": 4.5}]}, prices), 7)
        self.assertEqual(budget.filmed({**self.shot, "seconds": 2.9, "cuts": None}, prices), 5)


class PlantedFaults(Case):
    def expect(self, words, *pieces, seconds=None, **more):
        self.shot.update(cuts=list(pieces), **more)
        self.shot["seconds"] = seconds or sum(p["to"] - p["from"] for p in beats.pieces(self.shot))
        found = episode.problems(self.plan)
        self.assertTrue(any(words in line for line in found), f"no message with {words!r}: {found}")

    def test_an_exchange_as_it_should_be_passes(self):
        self.assertEqual((episode.problems(self.plan), moves.checks(self.show, self.lay, self.plan)["pieces"]), ([], []))

    def test_pieces_that_nobody_could_cut_are_found(self):
        self.expect("must be two pieces of its take or more", {"to": 1.5})
        self.expect("its first piece must start at 0", {"from": 0.2, "to": 0.8}, {"to": 1.7})
        self.expect("its piece 2 lasts 0.1 s, and nobody can see that", {"to": 1.4}, {"to": 1.5})
        self.expect("its piece 2 goes back to 0.4 s, and the one before ran to 1", {"to": 1}, {"from": 0.4, "to": 1.3})
        self.expect("has 'speed'; it takes from, to, on, zoom and centre", {"to": 1}, {"to": 1.5, "speed": 2})
        self.expect("its pieces last 1.4 s together, and the shot 1.5", {"to": 1}, {"from": 1.1, "to": 1.5}, seconds=1.5)
        self.expect("the 'zoom' of its piece 2 must be more than 1, and 2 at the most", {"to": 1}, {"to": 1.5, "on": "giant", "zoom": 3})
        self.expect("must be closer on someone (\"on\") or on a point", {"to": 1}, {"to": 1.5, "zoom": 1.5})
        self.expect("its piece 2 is on 'nobody', who is not in the shot", {"to": 1}, {"to": 1.5, "on": "nobody"})
        self.expect("must be a point of the picture", {"to": 1}, {"to": 1.5, "centre": [0.4, 2]})
        self.expect("a take has room for 8: make two exchanges of it", {"to": 1}, {"from": 8, "to": 9})

    def test_what_a_cut_would_break_is_found(self):
        self.expect("can't be cut and have 'film_seconds' too", *PIECES, film_seconds=5)
        del self.shot["film_seconds"]
        self.expect("is continuous, so the piece before the join and the one after it can't be seen closer", {"to": 0.5, "on": "hero"}, {"to": 1.5},
                    continuous="one long look", camera="main")

    def test_even_words_for_cuts_are_refused_and_not_tripped_over(self):
        for wrong in ("fast", 3, [], [1, 2], [{"from": 0}, {"to": 2}], [{"to": "1"}, {"to": 2}]):
            self.shot["cuts"] = wrong
            self.assertTrue(any("must be two pieces" in line for line in episode.problems(self.plan)), wrong)


class Rhythm(unittest.TestCase):
    """The hero and the giant trade blows: a shot of these lengths each, or, for a list, one take in pieces."""

    def plan(self, *shots, touch=(), **fight):
        out = {"show": "T", "cast": [], "fight": {"threat": "giant", "from": "s01", "to": f"s{len(shots):02}", **fight}, "shots": [],
               "beats": [{"id": f"b{n}", "who": {}, "contact": [["giant.hand", "hero"]] if n in touch else []} for n in range(len(shots) + 1)]}
        for n, long in enumerate(shots):
            pieces = [{"to": sum(long[:k + 1]), **({"on": "hero"} if k % 2 else {})} for k in range(len(long))] if isinstance(long, list) else None
            out["shots"].append({"id": f"s{n + 1:02}", "beats": [f"b{n}", f"b{n + 1}"], "camera": f"side {n}", "cast": ["hero", "giant"],
                                 "seconds": sum(long) if pieces else long, **({"cuts": pieces} if pieces else {})})
        return out

    def expect(self, words, *shots, **more):
        found = beats.rhythm(self.plan(*shots, **more))
        self.assertTrue(any(words in line for line in found), f"no message with {words!r}: {found}")

    def test_a_fight_of_short_pieces_and_one_long_calm_moment_passes(self):
        self.assertEqual(beats.rhythm(self.plan([0.8, 1.5, 1], 4, [0.6, 1.2, 0.5, 2], touch=(1, 2))), [])

    def test_a_slow_fight_is_found_unless_it_says_why(self):
        self.expect("the fight is slow: half of what is seen between two cuts lasts 5.5 s or more", 5, 6, 5, 7.5)
        self.assertEqual(beats.rhythm(self.plan(5, 6, 5, 7.5, slow="they fight under water")), [])

    def test_a_fight_that_never_rests_is_found(self):
        self.expect("the fight never rests: the longest of its 7 pieces lasts 2 s", [0.8, 1.5, 1], 2, [0.6, 1.2, 0.5])
        self.assertEqual(beats.rhythm(self.plan([0.8, 1.5, 1], 2)), [])  # four pieces need no rest

    def test_a_blow_without_a_cut_to_whoever_reacts_is_found(self):
        plan = self.plan([0.8, 0.5, 1], [1.8, 0.5, 1.2], touch=(1,))
        plan["shots"][1]["cuts"][2]["to"] = plan["shots"][1]["cuts"][1]["to"] + 3
        plan["shots"][1]["seconds"] = 5.3
        self.assertEqual(beats.rhythm(plan), [])  # the cut to the next shot comes on the blow itself
        plan["shots"][1]["camera"] = "side 0"  # the same view goes on over the blow, so nobody sees a cut there
        self.assertEqual(beats.rhythm(plan), ["b1: giant and hero touch, and the next cut comes 1.8 s later: cut to whoever reacts to it within 1 s"])

    def test_a_hold_that_goes_on_is_one_blow(self):
        self.assertEqual([bid for bid, *_ in beats.blows(self.plan(1, 2, 1.5, 0.7, touch=(1, 2, 4)))], ["b1", "b4"])

    def test_three_pieces_as_long_as_each_other_are_an_even_beat(self):
        self.expect("s01 piece 1: three pieces in a row last 1, 1.1, 1 s, from 0.0 s on: an even beat", [1, 1.1, 1, 2])
        self.assertEqual(len(beats.rhythm(self.plan([1, 1, 1, 1, 1]))), 1)  # one line for all of them
        self.assertEqual(beats.rhythm(self.plan([1, 1, 1.6, 1])), [])

    def test_two_short_takes_from_one_view_should_be_one(self):
        plan = self.plan(1, 1.5, 1.4, [0.7, 1.3])
        plan["shots"][1]["camera"] = "side 0"
        self.assertEqual(beats.rhythm(plan), ["s02: goes on from s01 in the same view, and both are shorter than a take can be, 3 s: film the two as "
                                              'one and cut it ("cuts")'])

    def test_a_story_without_a_fight_has_no_such_rhythm(self):
        plan = self.plan(5, 6, 5)
        del plan["fight"]
        self.assertEqual(beats.rhythm(plan), [])

    def test_the_gates_of_the_beats_and_the_rough_cut_ask_for_it(self):
        show, ep = staged.show(self)
        plan, _, _ = staged.fresh()
        for shot, long in zip(plan["shots"], (4, 5, 3)):
            shot["seconds"] = long
        plan["target_seconds"] = 12
        staged.write(ep, episode=plan)
        with self.assertRaises(images.Refused) as e:
            stage.approve(show, ep, "beats", "Fine.")
        self.assertIn("the fight is slow", str(e.exception))
        self.assertTrue(stage.checks(show, ep, "roughcut", staged.rough(show, ep))["rhythm"])


class ToAndFro(unittest.TestCase):
    """A real fight isn't over after one good idea: the lead changes hands, and changes back."""

    def plan(self, *leads, seconds=6, **fight):
        """A fight of a shot for each step from beat to beat, and who is ahead from each beat on: None for a beat that doesn't say."""
        return {"show": "T", "fight": {"threat": "giant", "from": "s1", "to": f"s{len(leads) - 1}", **fight},
                "beats": [{"id": f"b{n}", **({"ahead": who} if who else {})} for n, who in enumerate(leads)],
                "shots": [{"id": f"s{n}", "beats": [f"b{n - 1}", f"b{n}"], "seconds": seconds} for n in range(1, len(leads))]}

    def test_a_fight_in_which_both_sides_are_ahead_twice_passes(self):
        self.assertEqual(beats.tussle(self.plan("giant", "hero", None, "giant", "nobody", "hero")), [])
        self.assertEqual(beats.tussle(self.plan("giant", "hero", "giant", "giant", "brother")), [])  # whoever helps the hero is on his side

    def test_a_fight_that_one_good_idea_ends_is_found(self):
        self.assertEqual(beats.tussle(self.plan("giant", None, "giant", "nobody", "giant", "hero", "brother")),
                         ["the fight goes one way (giant is ahead from b0, hero is ahead from b5): a real one goes to and fro, so let each side have the "
                          "upper hand twice at least, or say in the fight's \"one_way\" why it doesn't"])
        self.assertIn("the fight goes one way", beats.tussle(self.plan("hero", "giant", "hero", None, None))[0])

    def test_a_fight_that_does_not_say_who_is_ahead_is_found(self):
        for leads in ((None,) * 5, (None, "nobody", None, None, None)):
            self.assertIn("the fight doesn't say who is winning", beats.tussle(self.plan(*leads))[0])

    def test_a_short_one_and_one_that_says_why_may_go_one_way(self):
        self.assertEqual(beats.tussle(self.plan(*[None] * 5, seconds=5)), [])
        self.assertEqual(beats.tussle(self.plan(*[None] * 5, one_way="he is caught asleep")), [])
        story = self.plan(*[None] * 5)
        del story["fight"]
        self.assertEqual(beats.tussle(story), [])

    def test_only_what_happens_in_the_fight_counts(self):
        plan = self.plan("giant", "hero", "giant", "hero", None, None, None)
        self.assertEqual(beats.tussle(plan), [])
        plan["fight"]["from"] = "s3"  # its first beat is b2 now
        self.assertEqual(beats.ahead(plan), {"b2": "giant", "b3": "hero", "b4": "hero", "b5": "hero", "b6": "hero"})
        self.assertIn("(giant is ahead from b2, hero is ahead from b3)", beats.tussle(plan)[0])

    def test_whoever_is_ahead_is_there(self):
        plan = staged.fresh()[0]
        for who, wrong in (("giant", []), ("nobody", []), ("the wind", ["b2: 'ahead' names the wind, who isn't there"])):
            plan["beats"][1]["ahead"] = who
            self.assertEqual(episode.problems(plan), wrong)

    def test_the_gate_of_the_beats_asks_for_it(self):
        show, ep = staged.show(self)
        plan, _, _ = staged.fresh()
        for shot, long in zip(plan["shots"], (8, 8, 5)):
            shot["seconds"] = long
        plan.update(target_seconds=21, fight={**plan["fight"], "slow": "they fight under water"})
        staged.write(ep, episode=plan)
        with self.assertRaisesRegex(images.Refused, "the fight doesn't say who is winning"):
            stage.approve(show, ep, "beats", "Fine.")
        for beat, who in zip(plan["beats"], ("giant", "hero", "giant", "hero")):
            beat["ahead"] = who
        staged.write(ep, episode=plan)
        self.assertEqual(stage.checks(show, ep, "beats")["to and fro"], [])


class ByHand(Case):
    def test_the_check_of_a_plan_says_that_its_fight_drags(self):
        del self.shot["cuts"]
        self.plan["target_seconds"] = 12
        for shot, long in zip(self.plan["shots"], (4, 5, 3)):
            shot["seconds"] = long
        self.save()
        code, said = self.run_tool(episode, "check", self.ep / "episode.json")
        self.assertEqual((code, "the fight is slow" in said), (1, True), said)
        for beat in self.plan["beats"]:
            del beat["hear"]
        self.save()  # a plan from before its beats said what we hear: its film is made, and it stays as right as it was
        code, said = self.run_tool(episode, "check", self.ep / "episode.json")
        self.assertEqual((code, "the fight is slow" in said), (0, False), said)


class Views(Case):
    def test_a_closer_piece_has_their_face_near_its_middle(self):
        self.lay["people"]["giant"]["poses"]["bend"]["points"]["face"] = [0.3, 0.13]
        way = self.way()
        (left, top, share), t = way.part(self.show, 1), 0.95
        self.assertAlmostEqual(share, 1 / 1.5)
        x, y = next(f for f in way.people(self.show, t) if f["who"] == "giant")["points"]["face"]
        near = next(f for f in way.people(self.show, t, (left, top, share)) if f["who"] == "giant")["points"]["face"]
        for a, b, begin in zip(near, (x, y), (left, top)):
            self.assertAlmostEqual(a, (b - begin) / share)
        self.assertTrue(0.3 < near[0] < 0.7 or left in (0, 1 - share))
        self.assertTrue(0 <= left <= 1 - share and 0 <= top <= 1 - share)  # it never looks past the edge of what was filmed

    def test_a_piece_on_someone_who_is_not_there_is_found(self):
        self.shot["cuts"][2]["on"] = "child"  # she has slipped inside by then
        found = moves.checks(self.show, self.lay, self.plan)["pieces"]
        self.assertEqual(found, ["s02: its piece 3 is closer on the child, who isn't in the picture then: show somebody who is, or cut it from "
                                 "another moment"])

    def test_two_pieces_that_show_nearly_the_same_are_found(self):
        del self.shot["cuts"][1]["on"]
        found = moves.checks(self.show, self.lay, self.plan)["pieces"]
        self.assertEqual(len(found), 2)
        self.assertIn("s02: its pieces 1 and 2 show nearly the same, so the cut between them looks like a stutter", found[0])
        self.shot["cuts"][1].update(centre=[0.5, 0.5], zoom=1.2)
        self.assertEqual(len(moves.checks(self.show, self.lay, self.plan)["pieces"]), 2)
        self.shot["cuts"][1]["zoom"] = 1.3
        self.assertEqual(moves.checks(self.show, self.lay, self.plan)["pieces"], [])

    def test_only_what_is_seen_counts(self):
        self.shot["cuts"] = [{"to": 0.7, "on": "giant", "zoom": 2}, {"from": 1.2, "to": 2, "centre": [0.8, 0.3], "zoom": 2}]
        del self.shot["does"]["child"]
        seen = set().union(*(layout.view.present(self.show, self.way().people(self.show, t, part)) for t, part, *_ in moves.looks(self.show, self.way())))
        self.assertNotIn("child", seen)
        self.assertEqual([line for line in moves.checks(self.show, self.lay, self.plan)["does"] if "child" in line], [])


def clocked(path, seconds=4):
    """A take that tells the time and the place: its light says how late it is, its colours how far right and how far down."""
    staged.run("-f", "lavfi", "-i", f"color=black:s=640x360:r=24:d={seconds}", "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={seconds}", "-vf",
               "format=yuv444p,geq=lum='20+50*T':cb='28+200*X/W':cr='28+200*Y/H',format=yuv420p", "-crf", "4", "-shortest", path)


class Film(Case):
    def read(self, seconds, x, y):
        """(the moment of the take, how far right, how far down) of what a point of the film shows."""
        y_, u, v = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{seconds:.3f}", "-i", str(self.out), "-frames:v", "1", "-vf",
                                   f"crop=8:8:iw*{x}-4:ih*{y}-4,scale=1:1:flags=area,format=yuv444p", "-f", "rawvideo", "-"],
                                  capture_output=True, check=True).stdout[:3]
        return (y_ - 20) / 50, (u - 28) / 200, (v - 28) / 200

    def expect(self, *looks):
        """At this moment of the film, this moment of the take, at these two points of what was filmed."""
        for film, take, *points in looks:
            for (x, y), (u, v) in zip(((0.1, 0.1), (0.9, 0.9)), points):
                got = self.read(film, x, y)
                for a, b, near in zip(got, (take, u, v), (0.06, 0.03, 0.03)):
                    self.assertAlmostEqual(a, b, delta=near, msg=f"at {film} s: {got}")

    def test_the_edit_cuts_a_take_into_its_pieces(self):
        del self.plan["beats"][3]["effects"], self.plan["beats"][3]["filmed"]  # tests/test_light.py has the light that is drawn over a take
        self.save()
        self.out = self.ep / "film.mp4"
        for sid in ("s01", "s02", "s03"):
            clocked(self.show / f"{sid}.mp4")
        picks = {"shots": {sid: f"{sid}.mp4" for sid in ("s01", "s02", "s03")}}
        staged.write(self.ep, takes={"calls": [], "picks": picks})
        made, _ = assemble.make(self.show, self.ep, "en", self.out)
        self.assertEqual([(c["id"], round(c["start"], 6), round(c["seconds"], 6)) for c in made],
                         [("s01", 0, 1.5), ("s02", 1.5, 0.5), ("s02_2", 2, 0.5), ("s02_3", 2.5, 0.5), ("s03", 3, 1)])
        self.assertAlmostEqual(assemble.seconds_of(self.out), 4, delta=0.05)
        left, top, share = self.way().part(self.show, 1)
        whole, near = ((0.1, 0.1), (0.9, 0.9)), [(left + at * share, top + at * share) for at in (0.1, 0.9)]
        # the action starts a second into the take
        self.expect((1.75, 1.25, *whole), (2.02, 1.72, *near), (2.45, 2.15, *near), (2.55, 2.25, *whole), (2.95, 2.65, *whole))
        # the real take has its blow later, and the face elsewhere
        picks["cuts"] = {"s02": [{"from": 1.2, "to": 1.7}, {"from": 2.4, "to": 2.9, "centre": [0.5, 0.5]}, {"from": 3, "to": 3.5}]}
        staged.write(self.ep, takes={"calls": [], "picks": picks})
        assemble.make(self.show, self.ep, "en", self.out)
        middle = [(0.5 + (at - 0.5) / 1.5,) * 2 for at in (0.1, 0.9)]
        self.expect((1.75, 1.45, *whole), (2.25, 2.65, *middle), (2.75, 3.25, *whole))

    def test_the_rough_cut_is_cut_as_the_film_will_be(self):
        self.save()
        self.out = self.ep / "rough.mp4"
        roughcut.make(self.show, self.ep, "en", self.out)
        self.assertAlmostEqual(assemble.seconds_of(self.out), 4, delta=0.05)
        seen = [a / 24 for a, b in cuts.found(cuts.outlines(self.out)) if a == b]
        for at in (2, 2.5):
            self.assertTrue(any(abs(at - one) < 0.05 for one in seen), f"no cut at {at} s: {seen}")
        way, part = self.way(), self.way().part(self.show, 1)
        left, top, wide, tall = next(f for f in way.people(self.show, 0.95, part) if f["who"] == "giant")["box"]
        self.assertEqual(self.purple(2.25, left + wide / 2, top + tall / 2), True)  # it is as close there as the plan has it
        self.assertEqual(roughcut.problems(self.show, self.ep, self.out), [])
        self.shot["cuts"][1]["zoom"] = 1.8
        self.save()
        self.assertEqual(roughcut.problems(self.show, self.ep, self.out), ["it was made before s02 changed: make it again"])

    def purple(self, seconds, x, y):
        red, green, blue = staged.colour_at(self.out, (x, y), seconds)
        return green < red < blue

    def test_a_caption_and_a_sound_come_when_their_moment_is_seen(self):
        self.shot["beats"], self.shot["beat_times"] = ["b1", "b2", "b3"], [0, 0.7, 1.7]
        self.shot["does"] = {"giant": ["roars", "howls"], "hero": "ducks", "child": "runs"}
        self.assertEqual([(text, round(a, 2), round(b, 2)) for _, text, a, b in roughcut.sounds(self.way()) if "slaps" in text],
                         [("sound: a hand slaps the ground", 0, 1)])
        self.assertEqual([(shot["id"], round(at, 6)) for at, shot, beat in hear.heard({**self.plan, "shots": [self.shot]}) if beat["id"] == "b2"],
                         [("s02", 0.5)])


class Stills(Case):
    def test_the_animatic_shows_the_nearer_still_of_every_piece(self):
        found = animatic.timed(self.shot, ["start.jpg", "end.jpg"], 40, self.way(), self.show)  # 36 frames, and 4 for a melt after it
        near = self.way().part(self.show, 1)
        self.assertEqual(found, [("start.jpg", 12, moves.WHOLE, "s02 · 1 of 3 · 0.5 s"), ("start.jpg", 4, near, "s02 · 2 of 3 · 0.5 s"),
                                 ("end.jpg", 8, near, "s02 · 2 of 3 · 0.5 s"), ("end.jpg", 16, moves.WHOLE, "s02 · 3 of 3 · 0.5 s")])
        self.assertEqual(sum(frames for _, frames, *_ in animatic.timed({**self.shot, "cuts": None}, ["a", "b"], 37)), 37)

    def test_the_animatic_locks_the_cuts(self):
        before = copy.deepcopy(stage.timing(self.show, self.shot))
        self.shot["cuts"][0]["to"] = 0.4
        self.assertNotEqual(stage.timing(self.show, self.shot), before)


class Takes(Case):
    def test_the_pieces_lie_where_the_plan_or_the_eye_has_them(self):
        def found(picks, file="a.mp4"):
            return [(round(a, 6), round(b, 6)) for a, b in takes.pieces(self.shot, {"picks": picks}, file, 4)]
        planned = [(1, 1.5), (1.7, 2.2), (2.2, 2.7)]
        self.assertEqual(found({}), planned)
        self.assertEqual(found({"trims": {"s02": {"from": 0, "to": 3.4}}}), [(0, 1), (1.4, 2.4), (2.4, 3.4)])  # the good part is retimed
        real = {"shots": {"s02": "a.mp4"}, "cuts": {"s02": [{"from": 1.1, "to": 1.6}, {"from": 2, "to": 2.5}, {"from": 2.5, "to": 3}]}}
        self.assertEqual(found(real), [(1.1, 1.6), (2, 2.5), (2.5, 3)])
        self.assertEqual(found(real, "b.mp4"), planned)  # they are the picked take's
        with self.assertRaises(images.Refused) as e:
            takes.pieces(self.shot, {"picks": {**real, "cuts": {"s02": real["cuts"]["s02"][:2]}}}, "a.mp4", 4)
        self.assertIn("s02: takes.json has 2 pieces for it (picks, cuts), and the plan 3", str(e.exception))

    def test_what_nobody_sees_of_a_take_may_go_wrong(self):
        looks = [{"giant": [20.0] * 576} for _ in range(96)]
        for n in range(37, 41):  # it melts for a blink, from 1.54 to 1.67 s: between two pieces
            looks[n] = {"giant": [2.0] * 576}
        self.assertEqual(takes.smear(self.shot, "a.mp4", looks, {"giant": "the giant"}, (1, 1.5), (1.7, 2.2)), [])
        self.assertEqual(len(takes.smear(self.shot, "a.mp4", looks, {"giant": "the giant"}, (1, 2.2))), 1)
        still = [40.0] * 36 + [0.5] * 60
        self.assertEqual(takes.settle(self.shot, "a.mp4", still, (1, 1.5), 4, last=False), [])
        self.assertEqual(len(takes.settle({**self.shot, "holds": "he freezes"}, "a.mp4", still, (1, 1.7), 4, last=False)), 1)  # only at its end

    def test_a_closer_piece_that_cuts_off_their_head_is_found(self):
        """The take has the giant where its stills have it; a piece that looks elsewhere misses its head."""
        self.save()
        staged.picked(self.show, self.ep, plan=self.plan)
        file = staged.film(self.show, self.ep, "s02")
        self.assertEqual(takes.checked(self.show, self.ep, "s02", file)["aim"], [])
        with images.locked(self.ep) as kept:
            kept["picks"].update(shots={"s02": file}, cuts={"s02": [{"from": 1, "to": 1.5}, {"from": 1.7, "to": 2.2, "centre": [0.6, 0.9]},
                                                                   {"from": 2.2, "to": 2.7}]})
        found = takes.checked(self.show, self.ep, "s02", file)["aim"]
        self.assertEqual(len(found), 1)
        self.assertIn("s02_take1.mp4: its piece 2 is on the giant, and cuts off their head: in this take their top is at", found[0])

    def test_the_head_of_whoever_hangs_upside_down_is_at_their_bottom(self):
        """By where the face is in the file of their pose. The piece looks low, so it has the head of somebody who hangs, and not of who stands."""
        self.save()
        staged.picked(self.show, self.ep, plan=self.plan)
        file = staged.film(self.show, self.ep, "s02")
        with images.locked(self.ep) as kept:
            kept["picks"].update(shots={"s02": file}, cuts={"s02": [{"from": 1, "to": 1.5}, {"from": 1.7, "to": 2.2, "centre": [0.6, 0.9]},
                                                                   {"from": 2.2, "to": 2.7}]})
        self.assertEqual(len(takes.checked(self.show, self.ep, "s02", file)["aim"]), 1)
        lay = staged.fresh()[1]
        for pose in lay["people"]["giant"]["poses"].values():
            pose.setdefault("points", {})["face"] = [0.4, 0.85]
        staged.write(self.ep, layout=lay)
        self.assertEqual(takes.checked(self.show, self.ep, "s02", file)["aim"], [])

    def test_a_closer_piece_on_someone_who_cannot_be_measured_goes_to_the_eye(self):
        """The check can't know if their head is in it, so it says so, and stops nothing."""
        self.save()
        staged.picked(self.show, self.ep, plan=self.plan)
        file = staged.film(self.show, self.ep, "s02")
        code, said = self.run_tool(takes, "check", self.show, self.ep, "s02", file)
        self.assertEqual((code, "by eye" in said), (0, False), said)
        staged.write(self.show, cast={"cast": [{**{k: v for k, v in c.items() if k != "key"}, "unkeyed": "grey on grey"} if c["id"] == "giant" else c
                                               for c in staged.CAST]})
        code, said = self.run_tool(takes, "check", self.show, self.ep, "s02", file)
        self.assertEqual(code, 0, said)
        self.assertIn("by eye: s02: its piece 2 is on the giant, who has no colour of their own to be measured by: is their head in it?", said)

    def test_a_take_is_asked_for_as_long_as_what_happens_in_it(self):
        self.shot.update(camera=["main", "close"], reacts_to="the hand", camera_times=[0.2, 1.7])
        self.save()
        staged.picked(self.show, self.ep, plan=self.plan)
        *_, words = shots.between(self.show, self.ep, self.plan, self.shot, images.load_takes(self.ep))
        self.assertIn("stands still for the first 1.2 seconds", words)
        self.assertNotIn("and is there after", words)  # it arrives with the end still, not with the end of the film's 1.5 s


class Cuts(Case):
    def test_the_check_of_the_film_knows_every_piece(self):
        found = cuts.planned(self.plan)
        self.assertEqual([(s["id"], a, b, how) for s, a, b, how in found],
                         [("s01", 0, 36, "on"), ("s02 piece 1", 36, 48, "cut"), ("s02 piece 2", 48, 60, "cut"), ("s02 piece 3", 60, 72, "cut"),
                          ("s03", 72, 96, "cut")])
        self.shot["holds"], self.shot["gap"] = "he freezes", "a day later"
        first, *_, last = [s for s, *_ in cuts.planned(self.plan) if s["id"].startswith("s02")]
        self.assertEqual(("holds" in first, "holds" in last, "gap" in first, "gap" in last), (False, True, True, False))

    def test_the_page_says_how_a_shot_is_cut(self):
        self.save()
        page = board.rough_page(self.show, self.ep, staged.rough(self.show, self.ep))
        self.assertIn("<dt>Cut into</dt><dd>0.5 s; 0.5 s, closer on the giant; 0.5 s</dd>", page)
        self.assertEqual(page.count('<i style="left:'), 2)


if __name__ == "__main__":
    unittest.main()
