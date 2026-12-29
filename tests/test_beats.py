"""The beats hold a story together across its cuts, so each way they can come apart is planted here and must be found."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import beats  # noqa: E402
import episode  # noqa: E402
import staged  # noqa: E402


class PlantedFaults(unittest.TestCase):
    def found(self, change=lambda plan: None):
        plan, _, _ = staged.fresh()
        change(plan)
        return beats.problems(plan)

    def expect(self, change, words):
        found = self.found(change)
        self.assertTrue(any(words in line for line in found), f"no message with {words!r}: {found}")

    def beat(self, n, words, **more):
        self.expect(lambda plan: plan["beats"][n].update(more), words)

    def shot(self, n, words, **more):
        self.expect(lambda plan: plan["shots"][n].update(more), words)

    def test_a_plan_that_holds_together_has_no_faults(self):
        self.assertEqual(self.found(), [])
        self.assertEqual(episode.problems(staged.fresh()[0]), [])  # and it needs no prompts of its own

    def test_a_picture_of_a_part_of_the_beat_has_words_of_its_own(self):
        plan = staged.fresh()[0]
        shot, beat = plan["shots"][0], plan["beats"][0]
        self.assertEqual(beats.says(shot, "start", beat), "The giant comes through the gate, and the hero sees it.")
        shot["shows"] = {"start": "The hero hears the gate."}
        self.assertEqual([beats.says(shot, which, beat)[:17] for which in ("start", "end")], ["The hero hears th", "The giant comes t"])
        self.assertEqual(beats.problems(plan), [])
        self.shot(0, "s01: 'shows' has words for 'strat', which is no picture of it", shows={"strat": "Nobody would read this."})
        self.shot(0, "s01: 'shows' has words for 'middle', which is no picture of it", shows={"middle": "It has none."})

    def test_the_plan_check_reads_the_beats_too(self):
        plan, _, _ = staged.fresh()
        plan["beats"][1].pop("light")
        self.assertIn("b2: needs 'light'", episode.problems(plan))

    def test_each_beat_says_who_is_where_and_what_they_show(self):
        self.beat(0, "b1: needs 'what'", what="")
        self.beat(0, "b1: 'ghost' is not in the cast", who=staged.who(ghost="by the door, right, stand, calm"))
        for key in ("at", "faces", "face"):
            self.expect(lambda plan: plan["beats"][0]["who"]["hero"].pop(key), f"b1: hero needs '{key}'")
        self.expect(lambda plan: plan["beats"].append(dict(plan["beats"][0])), "b1: two beats have this id")

    def test_nobody_smiles_in_front_of_the_threat(self):
        """A hero who grins at the start of an attack, or while the monster is behind his back, has not noticed the story."""
        plan = staged.fresh()[0]
        plan["beats"][1]["who"]["hero"]["face"] = "quiet smile"
        self.assertEqual(episode.problems(plan), ["b2: hero has the face 'quiet smile' while giant is there: nobody smiles in danger. If "
                                                  "it is meant, say so in \"why\""])
        plan["beats"][1]["who"]["hero"]["why"] = "he dares it to come closer"
        self.assertEqual(episode.problems(plan), [])
        plan["beats"][3]["who"].update(giant={"hidden": "back over the hill", "shown": "b3"})
        plan["beats"][3]["who"]["hero"]["face"] = "proud grin"
        del plan["beats"][3]["effects"]
        self.assertEqual(episode.problems(plan), [])  # it is over, so he may
        plan["beats"][0]["who"]["giant"]["face"] = "grinning"
        self.assertEqual(episode.problems(plan), [])  # and a monster always may

    def test_nobody_vanishes(self):
        self.expect(lambda plan: plan["beats"][2]["who"].pop("child"), "b3: child was there in b2 and is gone")
        for hidden, words in (({"hidden": "inside the house"}, "child is hidden, so say where"),
                              ({"hidden": "", "shown": "b2"}, "child is hidden, so say where"),
                              ({"hidden": "inside the house", "shown": "b4"}, "b4, which should show them going there, isn't earlier")):
            self.expect(lambda plan: plan["beats"][2]["who"].update(child=hidden), words)
        self.expect(lambda plan: [b["who"].update(child={"hidden": "inside", "shown": "b1"}) for b in plan["beats"][:2]]
                    and plan["beats"][2]["who"].update(child={"hidden": "inside", "shown": "b2"}), "b2 doesn't show them going there")

    def test_a_shot_starts_where_the_last_one_ended(self):
        words = "s02: starts on b3, but the shot before ended on b2"
        self.shot(1, words, beats=["b3"])
        for cover in ({"gap": "The child gets inside and shuts the door."}, {"transition": "flash"}):
            found = self.found(lambda plan: plan["shots"][1].update(beats=["b3"], **cover))
            self.assertEqual(found, [])

    def test_a_prop_or_a_door_changes_only_where_it_can_be_seen(self):
        self.shot(1, "s02: door goes from open to shut at the cut, where nobody sees it happen", beats=["b3"])

        def stick(plan):
            plan["beats"][2]["who"]["hero"]["props"] = {"stick": "in his hand"}
            plan["shots"][1]["beats"] = ["b3"]
        self.expect(stick, "s02: hero's stick goes from in his belt to in his hand at the cut")

    def test_a_contact_is_on_a_picture(self):
        def unseen(plan):
            plan["beats"], plan["shots"] = plan["beats"][:2], plan["shots"][:1]
            plan["shots"][0]["no_end"] = "the ending doesn't matter"
        self.expect(unseen, "b2: giant.hand and hero touch here, so its shot needs an end still")
        self.beat(0, "b1: ghost.hand touches someone, but the beat doesn't say where ghost.hand is", contact=[["ghost.hand", "hero"]])
        self.assertEqual(self.found(lambda plan: plan["beats"][3].update(contact=[["the light", "giant"]])), [])  # an effect may touch too

    def test_a_move_the_model_cannot_do_is_acted_or_split(self):
        for word in ("a somersault", "back-flips", "tumbles", "they grapple"):
            self.shot(1, "which the model can't do convincingly", picture=f"Closer: {word}.")
        self.assertEqual(self.found(lambda plan: plan["shots"][1].update(picture="He somersaults.", split="a flash hides the turn")), [])
        self.assertEqual(self.found(lambda plan: plan["shots"][1].update(picture="He somersaults.", move={"who": "the boy", "do": "jump"})), [])

    def test_the_sound_that_comes_with_a_take_is_not_used(self):
        self.shot(0, "s01: uses its take's own sound", ambience=0.5)

    def test_an_even_beat_is_found(self):
        """Seventeen shots of one to two seconds each: every cut was right, and the whole of it looked made by a machine."""
        def cards(*lengths):
            return lambda plan: plan["shots"].extend({"id": f"s{n}", "seconds": s, "picture": "A card.", "made_in": "edit"}
                                                     for n, s in enumerate(lengths, 10))
        self.expect(cards(2, 1.5, 2, 1, 2, 1.5), "the 9 shots last 1 to 2 s, so the cuts come at an even beat, like a machine's: let one "
                                                "of them run 3 s or more")
        self.assertEqual(self.found(cards(2, 1.5, 4, 1, 2, 1.5)), [])
        self.assertEqual(self.found(cards(2, 1.5)), [])  # five shots have no beat to speak of

    def test_joined_shots_count_as_one_long_take(self):
        """Eleven shots joined into three takes: nobody sees an even beat, though the shots are of much the same length."""
        def joined(*lengths, mark):
            def change(plan):
                plan["shots"] = [{**plan["shots"][0], "id": f"s{n}", "seconds": s, **({"continuous": "smoke fills the picture"} if n % 4 else {})}
                                 if mark else {**plan["shots"][0], "id": f"s{n}", "seconds": s} for n, s in enumerate(lengths, 12)]
            return change
        lengths = 6, 6, 5, 4, 4, 6, 7, 5, 8, 5, 6
        for mark, faults in ((True, 0), (False, 1)):
            plan = staged.fresh()[0]
            joined(*lengths, mark=mark)(plan)
            self.assertEqual(len(beats.even(plan)), faults)

    def test_a_continuous_join_goes_on_from_the_same_picture(self):
        mark = "smoke fills the picture"
        self.assertEqual(self.found(lambda plan: plan["shots"][1].update(continuous=mark, camera=["main", "close"])), [])
        self.shot(1, "s02: is continuous, but its camera starts at 'close' and the shot before ends at 'main'", continuous=mark)
        self.shot(1, "s02: 'continuous' must say what hides the join", continuous=True, camera=["main", "close"])
        self.shot(0, "s01: is continuous, but no shot before it has an end still to go on from", continuous=mark)
        self.shot(1, "s02: is continuous, so it can't have a transition", continuous=mark, camera=["main", "close"], transition="flash")
        self.shot(1, "s02: is continuous, so it can't have a gap", continuous=mark, camera=["main", "close"], gap="a minute later")

    def test_a_continuous_join_needs_one_still_not_two(self):
        plan = staged.fresh()[0]
        plan["shots"][1].update(camera=["main", "close"], poses={"hero": "another"}, continuous="smoke fills the picture")
        self.assertEqual([f["same"] for f in beats.frames(plan) if f["shot"] == "s02" and f["which"] == "start"], [("s01", "end")])

    def test_a_dark_shape_is_somebody_in_the_shot(self):
        self.shot(2, "s03: 'dark' names child, who is not in the shot", dark=["child"])
        self.assertEqual(self.found(lambda plan: plan["shots"][2].update(dark=["giant"])), [])

    def test_a_shot_has_one_camera_or_the_two_it_moves_between(self):
        self.assertEqual(self.found(lambda plan: plan["shots"][0].update(camera=["main", "close"])), [])
        for wrong in (["main"], ["main", "close", "main"], ["main", ""], []):
            self.shot(0, "s01: needs its beats and a camera", camera=wrong)

    def test_what_happens_in_a_shot_is_written_so_that_it_can_be_shown(self):
        fine = {"does": {"hero": ["lifts his stick"]}, "reacts_to": "the hand", "beat_times": [0, 1.2], "camera": ["main", "close"],
                "camera_times": [0.5, 1.5], "again": "the hand is what it is about"}
        self.assertEqual(self.found(lambda plan: plan["shots"][0].update(fine)), [])
        self.shot(0, "s01: 'does' must say who does what", does="everyone runs")
        self.shot(2, "s03: 'does' names child, who is not in the shot", does={"child": "waves"})
        self.shot(0, "s01: 'does' has 2 texts for hero, and the shot has 1 step from beat to beat", does={"hero": ["ducks", "runs"]})
        self.shot(0, "s01: 'does' must say what hero does", does={"hero": " "})
        self.shot(0, "s01: 'does' has 11 words for hero; at most 10", does={"hero": "ducks and rolls and gets up and runs off up there"})
        self.shot(0, "s01: 'reacts_to' must say something, or not be there", reacts_to="")
        for wrong in ([1.2, 0.3], [0, 1, 1.5], [0, 2], "at once"):
            self.shot(0, "s01: 'beat_times' must be 2 beats, one after the other, within its 1.5 s", beat_times=wrong)
        self.shot(0, "s01: 'camera_times' must be 2 moments, one after the other, within its 1.5 s", camera=["main", "close"], camera_times=[0, 9])
        self.shot(0, "s01: has 'camera_times', but its camera stays where it is", camera_times=[0, 1])

    def test_what_someone_does_may_change_from_step_to_step(self):
        shot = {"seconds": 6, "beats": ["b1", "b2", "b3"], "does": {"hero": ["ducks", "runs"], "giant": "looks round"}}
        self.assertEqual([beats.does(shot, who, step) for who, step in (("hero", 0), ("hero", 1), ("hero", None), ("giant", 1), ("child", 0))],
                         ["ducks", "runs", "ducks, then runs", "looks round", ""])
        self.assertEqual((beats.times(shot), beats.times({**shot, "beat_times": [1, 2, 6]})), ([0, 3, 6], [1, 2, 6]))

    def test_every_shot_names_its_beats_and_its_camera(self):
        self.shot(0, "s01: needs its beats and a camera", camera="")
        self.shot(0, "s01: needs its beats and a camera; there is no beat b9", beats=["b1", "b9"])
        self.shot(0, "s01: its last beat, b1, comes before its first, b2", beats=["b2", "b1"])
        self.shot(2, "b4: no shot starts or ends on it", beats=["b3"])


class Light(unittest.TestCase):
    """Beams, glows, flashes and impacts are drawn by the edit, so nobody may be asked to paint or to film them."""

    def setUp(self):
        self.plan, _, _ = staged.fresh()
        self.beat, self.shot = ({one["id"]: one for one in self.plan[key]} for key in ("beats", "shots"))
        self.ray = {"what": "the green beam from its hand", "shape": "beam", "from": "giant.hand", "to": "hero", "size": 0.3, "colour": "#30e050"}
        self.hit, self.burst = ({"what": f"the {shape}", "shape": shape, "at": "hero"} for shape in ("impact", "flash"))

    def test_light_that_would_be_painted_or_filmed_is_found(self):
        self.assertEqual(beats.stray(self.plan), [])
        b4, s03 = self.beat["b4"], self.shot["s03"]
        for where, key, value, says in (
                (b4, "filmed", None, 'b4: the edit draws the light over the take, for nothing (tools/light.py), so say in "filmed" what'),
                (b4, "filmed", "The giant holds the light.", "b4's \"filmed\" says 'light', and whatever is named gets painted or filmed: the edit draws it"),
                (b4, "state", {"sparks": "all round it"}, "b4's \"state\" says 'sparks'"),
                (s03, "video_prompt", "A burst of light fills the picture.", "s03's \"video_prompt\" says 'burst of light'"),
                (s03, "shows", {"end": "Lightning strikes."}, "s03's \"shows\" says 'lightning', and whatever is named gets painted or filmed: make it"),
                (s03, "reacts_to", "the laser", "s03's \"reacts_to\" says 'laser'"),
                (s03, "does", {"giant": "fires a beam at him"}, "what giant does in s03 says 'beam'")):
            with self.subTest(says):
                before = dict(where)
                where[key] = value
                found = beats.stray(self.plan)
                where.clear()
                where.update(before)
                self.assertEqual(len(found), 1, found)
                self.assertIn(says, found[0])

    def test_what_may_be_painted_is_let_be(self):
        self.beat["b4"].update(light="morning light, low, from the right", state={"sparks": "none"})  # how the place is lit; and what isn't there
        self.shot["s03"]["does"]["giant"] = "its eyes glow, and wet stones shine"
        self.assertEqual(beats.stray(self.plan), [])
        self.beat["b4"].update(filmed=None, effects=[{**self.ray, "painted": "he walks through it"}])
        self.shot["s03"]["does"]["giant"] = "fires a beam at him"
        self.assertEqual(beats.stray(self.plan), [])
        self.beat["b4"].update(effects=[{**self.ray, "behind": True}])  # nothing can be drawn behind someone in a take
        self.assertEqual(beats.stray(self.plan), [])

    def test_an_episode_from_before_the_rule_is_painted_as_it_was(self):
        self.beat["b4"]["filmed"] = None
        self.shot["s03"]["does"]["giant"] = "fires a beam at him"
        self.assertEqual(beats.stray(self.plan, "s03"), [])  # what is asked right before something is paid for
        self.assertEqual({f["lit"] for f in beats.frames(self.plan)}, {False})
        self.beat["b4"]["filmed"] = "The giant holds its chest."
        self.assertEqual(len(beats.stray(self.plan, "s03")), 1)
        self.assertEqual(beats.stray(self.plan, "s01"), [])

    def test_the_check_of_a_plan_finds_it_before_anyone_is_asked_to_approve_the_beats(self):
        del self.beat["b4"]["filmed"]
        self.assertEqual(episode.problems(self.plan), [])
        self.assertEqual({check for check, lines in episode.asked(self.plan).items() if lines}, {"light"})
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said:
            file = Path(tmp) / "episode.json"
            file.write_text(json.dumps(self.plan))
            self.assertEqual(episode.main(["episode.py", "check", str(file)]), 1)
        self.assertIn("b4: the edit draws the light over the take", said.getvalue())

    def test_a_picture_with_light_on_it_is_painted_without(self):
        end = beats.frames(self.plan)[-1]
        self.assertEqual((end["beat"], end["lit"], end["bare"]), ("b4", True, False))
        self.assertEqual([(f["lit"], f["bare"]) for f in beats.frames(self.plan, filmed=True)], [(False, False)] * 5 + [(False, True)])
        self.assertEqual(beats.says(self.shot["s03"], "end", self.beat["b4"]), "The giant backs away, with light on its chest.")
        self.assertEqual(beats.says(self.shot["s03"], "end", self.beat["b4"], filmed=True), "The giant backs away and holds its chest.")
        # a blow is over in a moment: no picture is painted for it
        self.beat["b2"]["effects"] = [self.hit]
        self.assertEqual({f["beat"] for f in beats.frames(self.plan) if f["lit"]}, {"b4"})

    def when(self, sid):
        return [(e["shape"], round(at, 3)) for e, at in beats.strikes(self.plan, self.shot[sid])]

    def test_a_blow_is_seen_once_and_its_flash_goes_on_after_the_cut(self):
        self.beat["b2"]["effects"] = [self.burst, self.hit]
        self.assertEqual([self.when(s) for s in self.shot], [[("flash", 1.5), ("impact", 1.417)][1:], [("flash", 0)], []])
        self.shot["s02"]["transition"] = "dip"  # nothing goes on through that
        self.assertEqual([self.when(s) for s in self.shot], [[("impact", 1.417)], [], []])
        del self.shot["s02"]["transition"]
        self.shot["s01"].update(beats=["b1", "b2", "b3"], beat_times=[0, 0.5, 1.5])  # in the middle of a shot, both are over in it
        self.shot["s02"]["beats"] = ["b3", "b4"]
        self.assertEqual([self.when(s) for s in self.shot][:2], [[("flash", 0.583), ("impact", 0.5)], []])
        self.beat["b2"]["effects"][1]["frames"] = 3
        self.assertEqual(self.when("s01"), [("flash", 0.625), ("impact", 0.5)])

    def test_a_blow_on_the_first_picture_of_all_comes_at_its_start(self):
        self.beat["b1"]["effects"] = [self.hit]
        self.assertEqual([self.when(s) for s in self.shot], [[("impact", 0)], [], []])


class Pictures(unittest.TestCase):
    """Which stills a plan needs, and which contacts are heard."""

    def test_every_shot_has_a_start_and_an_end(self):
        frames = beats.frames(staged.fresh()[0])
        self.assertEqual([(f["shot"], f["which"], f["beat"]) for f in frames],
                         [("s01", "start", "b1"), ("s01", "end", "b2"), ("s02", "start", "b2"), ("s02", "end", "b3"),
                          ("s03", "start", "b3"), ("s03", "end", "b4")])
        self.assertEqual([f["same"] for f in frames], [None] * 6)

    def test_a_shot_that_goes_straight_on_has_the_last_picture_again(self):
        plan, _, _ = staged.fresh()
        plan["shots"][1]["camera"] = "main"
        self.assertEqual([f["same"] for f in beats.frames(plan)], [None, None, ("s01", "end"), None, ("s02", "end"), None])
        plan["shots"][1]["transition"] = "flash"  # after a flash it is a picture of its own
        self.assertIsNone(beats.frames(plan)[2]["same"])

    def test_a_camera_that_moves_sees_the_start_and_the_end_from_two_places(self):
        plan, _, _ = staged.fresh()
        plan["shots"][0]["camera"] = ["main", "close"]
        frames = beats.frames(plan)
        self.assertEqual([f["camera"] for f in frames], ["main", "close", "close", "close", "main", "main"])
        self.assertEqual(frames[2]["same"], ("s01", "end"))  # the next shot goes on from where the camera came to rest

    def test_a_shot_whose_light_the_edit_turns_is_filmed_in_the_light_it_starts_in(self):
        plan = staged.fresh()[0]
        del plan["beats"][3]["filmed"]
        self.assertEqual(beats.stills(plan, filmed=True), beats.stills(plan))  # without a grade, and without drawn light, it is one and the same
        plan["shots"][0].update(camera=["main", "dusk"], grade={"look": "dusk.cube", "from": 0.5, "to": 1})
        plan["shots"][1]["camera"] = "dusk"
        seen, made = beats.frames(plan), beats.frames(plan, filmed=True)
        self.assertEqual([f["camera"] for f in seen], ["main", "dusk", "dusk", "dusk", "main", "main"])
        self.assertEqual([f["camera"] for f in made], ["main", "main", "dusk", "dusk", "main", "main"])
        self.assertEqual([(f["shot"], f["which"]) for f in made], [(f["shot"], f["which"]) for f in seen])
        self.assertIsNone(seen[2]["same"])  # its still is the end of the shot before with the look on it, not that still itself

    def test_the_moments_on_the_way_can_be_drawn_too(self):
        """A long shot has more moments than its two ends, and a layout can show them for nothing."""
        plan, _, _ = staged.fresh()
        plan["shots"][0]["beats"] = ["b1", "b2", "b3"]
        self.assertEqual([(f["which"], f["beat"]) for f in beats.frames(plan, middle=True)[:3]],
                         [("start", "b1"), ("middle", "b2"), ("end", "b3")])
        self.assertEqual([(f["which"], f["beat"]) for f in beats.frames(plan)[:2]], [("start", "b1"), ("end", "b3")])  # nobody pays for them
        plan["shots"][0]["beats"] = ["b1", "b2", "b3", "b4"]
        self.assertEqual([f["which"] for f in beats.frames(plan, middle=True)[:4]], ["start", "middle", "middle 2", "end"])

    def test_one_moment_drawn_in_two_ways_is_two_pictures(self):
        for change in ({"dark": ["giant"]}, {"poses": {"giant": "stand"}}):
            plan, _, _ = staged.fresh()
            plan["shots"][1].update(camera="main", **change)
            self.assertIsNone(beats.frames(plan)[2]["same"], change)

    def test_a_shot_whose_ending_does_not_matter_has_one_picture(self):
        plan, _, _ = staged.fresh()
        plan["shots"][2]["no_end"] = "it fades to the title"
        self.assertEqual([f["which"] for f in beats.frames(plan)][-1], "start")

    def test_a_close_up_may_use_another_drawing_at_each_end(self):
        shot = {"poses": {"giant": ["grin", "gape"], "hero": "small"}}
        self.assertEqual((beats.poses(shot, 0), beats.poses(shot, -1)), ({"giant": "grin", "hero": "small"}, {"giant": "gape", "hero": "small"}))

    def test_two_touch_where_a_beat_says_so(self):
        beat, everyone = staged.fresh()[0]["beats"][1], [{"hero", "giant"}]
        self.assertEqual(beats.touching(beat), everyone)
        beat["contact"] = [["child", "door"], ["giant.hand", "giant.foot"]]  # a thing isn't measured, and nobody's own hands are two people
        self.assertEqual(beats.touching(beat), [])
        beat["who"]["child"]["held"] = "giant.hand"
        beat["who"]["hero"]["with"] = "child"
        self.assertEqual(beats.touching(beat), [{"hero", "child"}, {"child", "giant"}])
        self.assertEqual(beats.touching(beat, drawn_as_one=False), [{"child", "giant"}])  # whoever is drawn as one is as big as the drawing

    def test_a_contact_nobody_hears_is_found(self):
        plan, _, _ = staged.fresh()
        self.assertIn("b2: giant.hand and hero touch at 1.5 s, and no effect is heard there", beats.silent(plan)[0])
        for shot, at, heard in ((0, 1.3, True), (1, 0.2, True), (0, 0.5, False), (1, 0.9, False)):
            plan, _, _ = staged.fresh()
            plan["shots"][shot]["sounds"] = [{"file": "thud.wav", "at": at}]
            self.assertEqual(not beats.silent(plan), heard, (shot, at))


class OnThem(unittest.TestCase):
    """Dust, damage and tiredness stay on whoever got them, through every cut, until the plan says something else."""

    def setUp(self):
        self.plan = staged.fresh()[0]
        self.b1, self.b2, self.b3, self.b4 = self.plan["beats"]
        self.b2["state"]["hero"] = "dust on his back"

    def test_it_stays_from_the_beat_that_says_it_on(self):
        self.assertEqual(beats.on_them(self.plan), {"b1": {}, "b2": {"hero": "dust on his back"}, "b3": {"hero": "dust on his back"},
                                                    "b4": {"hero": "dust on his back"}})
        self.b3["state"]["hero"], self.b4["state"]["hero"] = "dust on his back and a torn skirt", "none"
        self.assertEqual([beats.on_them(self.plan)[b] for b in ("b3", "b4")], [{"hero": "dust on his back and a torn skirt"}, {}])

    def test_nobody_out_of_sight_shows_any(self):
        self.b1["state"]["child"] = "out of breath"
        self.assertEqual([sorted(now) for now in beats.on_them(self.plan).values()], [["child"], ["child", "hero"], ["hero"], ["hero"]])

    def test_a_door_is_no_person(self):
        self.assertEqual(beats.things(self.plan, self.b2), {"door": "open"})
        self.assertEqual(beats.on_them(staged.fresh()[0]), {"b1": {}, "b2": {}, "b3": {}, "b4": {}})

    def test_a_shot_says_what_shows_on_them_from_its_start_to_its_end(self):
        self.b4["state"]["hero"] = "none"
        one, two, three = self.plan["shots"]
        self.assertEqual(beats.through(self.plan, one), {"hero": "nothing yet, then dust on his back"})
        self.assertEqual(beats.through(self.plan, two), {"hero": "dust on his back"})
        self.assertEqual(beats.through(self.plan, three), {"hero": "dust on his back, then nothing any more"})
        self.assertEqual(beats.through(self.plan, two, sight={"giant"}), {})

    def test_whoever_it_is_on_has_to_be_there(self):
        self.assertEqual(beats.problems(self.plan), [])
        del self.b2["who"]["hero"], self.b2["contact"]
        self.assertIn("b2: its state says what is on hero, who isn't there", beats.problems(self.plan))


if __name__ == "__main__":
    unittest.main()
