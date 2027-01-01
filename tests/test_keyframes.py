"""Nothing is made from words alone: what goes with every picture and every clip is checked here, without sending anything."""

import base64
import contextlib
import io
import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import beats  # noqa: E402
import cards  # noqa: E402
import images  # noqa: E402
import keyframes  # noqa: E402
import shots  # noqa: E402
import stage  # noqa: E402
import staged  # noqa: E402
import view  # noqa: E402

PICTURE = {"modelVersion": "test-1", "candidates": [{"content": {"parts": [
    {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(b"a picture").decode()}}]}}]}
CLIP = {"id": "i1", "model": "test-1", "steps": [{"type": "model_output", "content": [
    {"type": "video", "mime_type": "video/mp4", "data": base64.b64encode(b"a clip").decode()}]}]}


class Case(unittest.TestCase):
    def setUp(self):
        self.show, self.ep = staged.show(self)

    def reach(self, stage):
        """Approve everything before a stage, without its checks: they have tests of their own."""
        import stage as stages
        entry = {"at": stage, "approved": {}}
        for s in stages.STAGES[:stages.STAGES.index(stage)]:
            entry["approved"][s] = {"on": "2026-01-05", "said": "Fine.", "seal": stages.seal(self.show, self.ep, s)}
        stages.write(self.show, self.ep, entry)

    def pick(self, *names):
        """Pick some keyframes only."""
        staged.picked(self.show, self.ep)
        with images.locked(self.ep) as takes:
            for kind, end in (("stills", ""), ("ends", "_end")):
                takes["picks"][kind] = {k: v for k, v in takes["picks"][kind].items() if k + end in names}

    def request(self, name):
        prompt, pictures = keyframes.request(self.show, self.ep, name)
        return prompt, [p.relative_to(self.show).as_posix() for p in pictures]

    def refuses(self, words, what, *args, **kw):
        with self.assertRaises(images.Refused) as e:
            what(*args, **kw)
        self.assertIn(words, str(e.exception))

    def close(self):
        """Shot s02 so close that the giant's face is out of the picture."""
        plan, lay, _ = staged.fresh()
        plan["shots"][1]["camera"] = "tight"
        lay["places"]["yard"]["cameras"]["tight"] = {"crop": "main", "zoom": 4, "centre": [0.32, 0.77]}
        lay["people"]["giant"]["poses"]["bend"]["points"]["face"] = [0.3, 0.13]
        staged.write(self.ep, episode=plan, layout=lay)


class Requests(Case):
    def test_someone_in_disguise_is_never_named(self):
        """A python that lay as a hill with a cave was named in the request, and a small snake came back in the cave."""
        plan, lay, cast = staged.fresh()
        plan["beats"][0]["light"] = "morning sun, low, from behind the giant"
        plan["beats"][0]["what"] = "The hero looks at the giant."
        cast["giant"]["disguise"] = {"stand": "the hill"}
        staged.write(self.ep, episode=plan)
        staged.write(self.show, cast={"cast": list(cast.values())})
        prompt, pictures = self.request("s01")
        self.assertNotIn("giant", prompt.lower())
        self.assertNotIn("The state of things", prompt)
        self.assertNotIn("cast/giant.png", pictures)
        self.assertIn("The moment: the small blue boy looks at the hill.".lower(), prompt.lower())

    def test_what_belongs_to_someone_out_of_sight_is_not_named(self):
        plan, _, cast = staged.fresh()
        plan["beats"][2]["state"] = {"door": "shut", "jaws": "open"}
        staged.write(self.ep, episode=plan)
        self.pick("s01", "s01_end", "s02")
        self.assertIn("jaws open", self.request("s02_end")[0])
        cast["child"]["parts"] = ["jaws"]  # the child is inside the house
        staged.write(self.show, cast={"cast": list(cast.values())})
        self.assertNotIn("jaws open", self.request("s02_end")[0])

    def test_a_start_in_another_place_gives_only_the_looks(self):
        plan, lay, _ = staged.fresh()
        lay["places"]["garden"] = {**lay["places"]["yard"], "name": "the garden", "cameras": {"gate": lay["places"]["yard"]["cameras"]["main"]}}
        plan["beats"][3]["place"], plan["shots"][2]["camera"] = "garden", ["main", "gate"]
        staged.write(self.ep, episode=plan, layout=lay)
        self.pick("s01", "s01_end", "s02", "s02_end", "s03")
        prompt = self.request("s03_end")[0]
        self.assertIn("how this shot starts, in another place: take from it only how everyone looks", prompt)
        self.assertNotIn("a moment earlier", prompt)

    def test_a_start_still_is_made_from_the_layout_and_the_sheets(self):
        prompt, pictures = self.request("s01")
        self.assertEqual(pictures, ["episodes/01/layout/s01_start.jpg", "cast/hero.png", "cast/giant.png", "cast/faces/giant_angry.png",
                                    "cast/child.png"])  # the hero's face is too small to see, the giant's isn't
        for words in ("Finish the first attached picture.", "Keep this frame exactly as it is: the same camera and the same framing",
                      "What has to change is how they are painted", "The giant comes through the gate, and the small blue boy sees it.",
                      "morning sun, low, from the right", "The state of things: door open.", "the stick in his belt",
                      "The giant: angry, with exactly the face of picture 4.", "picture 3 is the sheet of the giant",
                      "In the picture: the small blue boy, the giant and the child, and nobody else.", staged.STYLE):
            self.assertIn(words, prompt)
        self.assertNotIn("the hero", prompt)  # a name can make a model draw somebody else

    def test_what_someone_wears_is_said_as_far_as_it_shows(self):
        """A hero who looks like someone famous is given their bangles, unless the words say what is bare. Words about the feet would make a
        painter step back from a close view until it has them, and a dark shape has no clothes to speak of."""
        plan, lay, cast = staged.fresh()
        cast["hero"]["wears"] = {"body": "bare arms and bare wrists", "feet": "bare ankles"}
        cameras = lay["places"]["yard"]["cameras"]
        cameras["tight"] = {"crop": "main", "zoom": 6, "centre": [0.35, 0.7]}
        cameras["sunward"] = {**cameras["main"], "picture": None, "against": True}
        staged.write(self.show, cast={"cast": list(cast.values())})
        for camera, words in (("main", "calm; the stick in his belt; bare arms and bare wrists; bare ankles."),
                              ("tight", "the stick in his belt; bare arms and bare wrists."), ("sunward", "with a bright edge")):
            plan["shots"][0]["camera"] = camera
            staged.write(self.ep, episode=plan, layout=lay)
            hero = self.request("s01")[0].split("The small blue boy: ")[1].split(" The giant: ")[0]
            self.assertIn(words, hero)
            self.assertEqual("bare" in hero, camera != "sunward", hero)

    def test_what_isnt_there_is_not_mentioned(self):
        """"Dust none, dome none" is how a model comes to paint a dome."""
        plan = staged.fresh()[0]
        for beat in plan["beats"]:
            beat["state"].update(dust="none", smoke="thick")
        staged.write(self.ep, episode=plan)
        prompt = self.request("s01")[0]
        self.assertIn("The state of things: door open, smoke thick.", prompt)
        self.assertNotIn("dust", prompt)

    def test_what_has_happened_to_someone_is_asked_for_until_it_is_over(self):
        """The story had dust all over them after the fight, and the stills came back clean: no request had spoken of it."""
        plan = staged.fresh()[0]
        plan["beats"][1]["state"]["hero"] = "dust on his back and in his hair"
        plan["shots"][2]["dark"] = ["hero"]
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        hero = lambda name: self.request(name)[0].partition("The small blue boy: ")[2].partition(" The giant: ")[0]  # noqa: E731
        self.assertIn("The state of things: door open.", self.request("s01")[0])
        self.assertNotIn("dust", hero("s01"))  # it hasn't happened yet
        self.assertIn("; dust on his back and in his hair.", hero("s01_end"))
        self.assertIn("; dust on his back and in his hair.", hero("s02_end"))
        self.assertNotIn("dust", hero("s03"))  # a dark shape shows none
        self.assertIn("The state of things: door open.", self.request("s01_end")[0])  # it is no thing, and nobody is called by their id

    def test_a_door_out_of_the_picture_is_not_mentioned(self):
        """"Door shut", said of a close view with no hut in it, is how a model comes to paint one."""
        plan, lay, _ = staged.fresh()
        plan["beats"][1]["state"]["smoke"] = "thick"
        plan["shots"][1]["camera"], lay["places"]["yard"]["cameras"]["tight"] = "tight", {"crop": "main", "zoom": 3, "centre": [0.6, 0.6]}
        staged.write(self.ep, episode=plan, layout=lay)
        self.pick("s01", "s01_end")
        self.assertIn("The state of things: smoke thick.", self.request("s02")[0])
        self.assertIn("The state of things: door open, smoke thick.", self.request("s01_end")[0])

    def test_an_end_still_starts_from_the_shots_own_start(self):
        self.refuses("s01_end: pick the shot's start still first", self.request, "s01_end")
        self.pick("s01")
        prompt, pictures = self.request("s01_end")
        self.assertEqual(pictures[:2], ["episodes/01/layout/s01_end.jpg", "episodes/01/stills/s01_try1.jpg"])
        self.assertIn("picture 2 is how this shot starts, a moment earlier", prompt)

    def test_an_end_still_seen_from_elsewhere_is_told_so(self):
        """Or the painter keeps the framing of the start, which it is told to keep everything else of."""
        plan = staged.fresh()[0]
        plan["shots"][0]["camera"] = ["main", "close"]
        staged.write(self.ep, episode=plan)
        self.pick("s01")
        self.assertIn("picture 2 is how this shot starts, a moment earlier, before the camera moved: the same place", self.request("s01_end")[0])

    def test_a_start_still_takes_after_the_end_of_the_shot_before(self):
        self.pick("s01", "s01_end")
        prompt, pictures = self.request("s02")
        self.assertEqual(pictures[1], "episodes/01/stills/s01_end_try1.jpg")
        self.assertIn("picture 2 is the same moment seen from another side", prompt)

    def test_a_picture_in_another_light_does_not_lend_its_light(self):
        """The shot before was lit by the sun, and this one looks into it. Told that both have "the same light", a painter lights the dark
        shapes from the front again."""
        plan, lay, _ = staged.fresh()
        cameras = lay["places"]["yard"]["cameras"]
        cameras["sunward"] = {**cameras["main"], "picture": None, "against": True}
        plan["shots"][1]["camera"] = "sunward"
        staged.write(self.ep, episode=plan, layout=lay)
        self.pick("s01", "s01_end")
        prompt, pictures = self.request("s02")
        self.assertEqual(pictures[1], "episodes/01/stills/s01_end_try1.jpg")
        self.assertIn("picture 2 is the same moment seen from another side, in another light: take from it only what they do and what "
                      "they wear", prompt)
        self.assertNotIn("the same light, clothes", prompt)

    def test_someone_dark_before_the_sun_is_not_lit_as_in_the_shot_before(self):
        """The giant was lit from the front in the shot before, and this one wants it dark. Told that both have "the same light", a painter
        has two orders to choose from."""
        plan, lay, _ = staged.fresh()
        yard = lay["places"]["yard"]
        eye = view.camera(yard, "close")
        frame = next(f for f in beats.stills(plan) if (f["shot"], f["which"]) == ("s02", "start"))
        left, top, wide, tall = next(f["box"] for f in view.figures(self.show, lay, plan, frame) if f["who"] == "giant")
        turn = math.atan((left + 0.4 * wide - eye["middle"]) * view.ASPECT / eye["lens"])
        up = math.atan((eye["horizon"] - top - 0.3 * tall) * math.cos(turn) / eye["lens"])
        yard["cameras"]["close"]["sun"] = {"from": eye["heading"] + math.degrees(turn), "up": math.degrees(up), "wide": 0.06}
        for dark, words in (([], "seen from another side: the same light"), (["giant"], "seen from another side, in another light: take from it")):
            plan["shots"][1]["dark"] = dark
            staged.write(self.ep, episode=plan, layout=lay)
            self.pick("s01", "s01_end")
            self.assertIn(words, self.request("s02")[0])

    def test_the_light_can_turn_in_a_shot(self):
        """From one shot to the next the sky was orange. It turns orange in the picture, while the camera stands still."""
        plan, lay, _ = staged.fresh()
        cameras = lay["places"]["yard"]["cameras"]
        cameras["dusk"] = {"crop": "main", "zoom": 1, "centre": [0.5, 0.5], "light": "deep orange light, from a low sun"}
        plan["shots"][0]["camera"] = ["main", "dusk"]
        staged.write(self.ep, episode=plan, layout=lay)
        self.pick("s01")
        prompt = self.request("s01_end")[0]
        self.assertIn("The light: deep orange light, from a low sun.", prompt)
        self.assertIn("picture 2 is how this shot starts, a moment earlier, before the light turned: the same place, clothes and dust", prompt)
        self.assertNotIn("before the camera moved", prompt)
        self.assertNotIn("the same place, light", prompt)
        self.assertEqual(view.travel(lay["places"]["yard"], "main", "dusk"), "stays where it is, and the light turns")

    def test_a_pose_can_have_a_sheet_of_its_own(self):
        """The monster is set free and turns into light, and its sheet still showed a black monster."""
        plan, lay, _ = staged.fresh()
        lay["people"]["giant"]["poses"]["bend"]["sheet"] = "cast/door.png"
        staged.write(self.ep, episode=plan, layout=lay)
        self.pick("s01")
        prompt, pictures = self.request("s01_end")
        self.assertIn("cast/door.png", pictures)
        self.assertNotIn("cast/giant.png", pictures)
        self.assertIn(f"picture {pictures.index('cast/door.png') + 1} is the sheet of the giant", prompt)
        self.assertIn("cast/giant.png", self.request("s01")[1])

    def test_a_picture_can_go_with_one_end_of_a_shot_only(self):
        """The picture of the grip went with the start still too, where the hand is still open."""
        plan = staged.fresh()[0]
        plan["shots"][0]["still_refs"] = {"end": ["cast/door.png"]}
        staged.write(self.ep, episode=plan)
        self.pick("s01")
        self.assertNotIn("cast/door.png", self.request("s01")[1])
        self.assertEqual(self.request("s01_end")[1][-1], "cast/door.png")

    def test_whoever_stands_stands_firmly(self):
        """A giant's feet hung over the ground it was meant to stand on."""
        words = "Whoever stands on the ground stands firmly on it: the earth, the grass or the water closes round their feet."
        self.assertIn(words, self.request("s01")[0])
        plan, lay, _ = staged.fresh()
        plan["shots"][1]["camera"], lay["places"]["yard"]["cameras"]["tight"] = "tight", {"crop": "main", "zoom": 4, "centre": [0.32, 0.6]}
        staged.write(self.ep, episode=plan, layout=lay)  # nobody's feet are in this one
        self.pick("s01", "s01_end")
        self.assertNotIn(words, self.request("s02")[0])
        spots = lay["places"]["yard"]["spots"]
        spots.update({name: [*spots[name][:2], 2.4] for name in ("by the door", "on the path", "by the gate")})  # all of them on a roof
        staged.write(self.ep, episode=staged.fresh()[0], layout=lay)
        self.assertNotIn(words, self.request("s01")[0])

    def test_whoever_is_hidden_is_said_to_be_out_of_the_picture(self):
        self.pick("s02")
        prompt, pictures = self.request("s02_end")
        self.assertIn("Out of sight, so not in the picture at all: the child (inside the house).", prompt)
        self.assertNotIn("cast/child.png", pictures)

    def test_the_rough_shapes_are_explained(self):
        """A white ball beside a beak is anybody's guess."""
        plan = staged.fresh()[0]
        plan["beats"][3]["effects"][0]["painted"] = "it shines through its fingers"
        staged.write(self.ep, episode=plan)
        self.pick("s03")
        self.assertIn("The coloured shapes in the picture stand for the light: paint the real thing.", self.request("s03_end")[0])
        self.assertNotIn("coloured shapes", self.request("s01")[0])
        plan["beats"][3]["effects"] += [{"what": "dust", "shape": "puff", "at": [1.5, 9], "size": 1, "colour": "#c9b28f"},
                                        {"what": "a far fire", "shape": "glow", "at": [90, 9], "size": 1, "colour": "#ff8800"}]
        staged.write(self.ep, episode=plan)
        prompt = self.request("s03_end")[0]
        self.assertIn("The coloured shapes in the picture stand for the light and dust: paint the real thing.", prompt)
        self.assertNotIn("a far fire", prompt)  # it is out of the picture

    def test_light_that_the_edit_draws_is_not_asked_for(self):
        """A painter gets the picture without it, and hears what is there without it."""
        self.pick("s03")
        prompt, pictures = self.request("s03_end")
        self.assertEqual(pictures[0], "episodes/01/layout/s03_end_filmed.jpg")
        self.assertIn("The giant backs away and holds its chest.", prompt)
        for words in ("light on its chest", "coloured shapes"):
            self.assertNotIn(words, prompt)
        plan, lay, _ = staged.fresh()
        left, top, wide, tall = next(f for f in view.figures(self.show, lay, plan, staged.frame_of(plan, "s03_end")) if f["who"] == "giant")["box"]
        lit, bare = (min(staged.colour_at(self.ep / "layout" / f"s03_end{name}.jpg", (left + wide / 2, top + tall / 2))) for name in ("", "_filmed"))
        self.assertGreater(lit, bare + 60)
        plan["shots"][2]["does"]["giant"] = "fires a beam at him"
        staged.write(self.ep, episode=plan)
        self.refuses("what giant does in s03 says 'beam', and whatever is named gets painted or filmed", keyframes.request, self.show, self.ep, "s03_end")

    def test_the_painter_is_told_where_the_sun_stands(self):
        """"From behind" stood in the plan, and the figures still came back lit from the front."""
        prompt = self.request("s01")[0]
        self.assertIn("The light: morning sun, low, from the right. The sun stands low behind everyone, a little to the right: every front "
                      "lies in soft shade", prompt)
        self.assertIn("long shadows fall over the ground towards the camera", prompt)
        plan, lay, _ = staged.fresh()
        plan["shots"][1]["camera"], lay["places"]["yard"]["cameras"]["faces"] = "faces", {"crop": "main", "zoom": 6, "centre": [0.31, 0.71]}
        staged.write(self.ep, episode=plan, layout=lay)
        prompt = self.request("s02")[0]
        self.assertIn("The sun stands low behind everyone", prompt)
        self.assertNotIn("shadows", prompt)  # no feet, no ground: a model would tilt the camera to find some
        lay = staged.fresh()[1]
        del lay["places"]["yard"]["sun"]
        staged.write(self.ep, layout=lay, episode=staged.fresh()[0])
        prompt = self.request("s01")[0]
        self.assertIn("soft shadows where they stand", prompt)
        self.assertNotIn("The sun stands", prompt)

    def test_a_dark_shape_is_not_asked_for_a_face(self):
        plan = staged.fresh()[0]
        plan["shots"][0]["dark"] = ["giant"]
        staged.write(self.ep, episode=plan)
        prompt, pictures = self.request("s01")
        self.assertIn("The giant: only a dark shape against the light, with a bright edge, and feet as dark as the ground they stand on.", prompt)
        self.assertNotIn("angry", prompt)
        self.assertNotIn("cast/faces/giant_angry.png", pictures)
        self.assertNotIn("cast/giant.png", pictures)  # painted in daylight, a sheet makes them light again
        self.assertEqual(pictures[0], "episodes/01/layout/s01_start.jpg")  # and their outline is in the rough frame

    def test_a_rough_frame_that_goes_alone_is_not_called_an_example(self):
        plan = staged.fresh()[0]
        plan["shots"][0]["dark"] = list(plan["beats"][0]["who"])  # dark shapes need no sheets, so nothing else goes along
        staged.write(self.ep, episode=plan)
        prompt, pictures = self.request("s01")
        self.assertEqual(pictures, ["episodes/01/layout/s01_start.jpg"])
        self.assertNotIn("The other pictures", prompt)
        self.assertNotIn("never copy", prompt)  # said of the frame itself, it would undo "keep this frame exactly as it is"

    def test_whoever_left_before_is_not_named(self):
        """Three children had gone inside, and ten requests in a row still spoke of them."""
        self.pick("s02_end")
        self.assertNotIn("child", self.request("s03")[0])

    def test_a_face_that_is_out_of_the_picture_is_not_asked_for(self):
        """Asked for a face, a model moves the camera until it has one."""
        self.close()
        prompt, pictures = self.request("s02")
        self.assertIn("The giant: only the part of them that the first picture shows.", prompt)
        self.assertNotIn("angry", prompt)
        self.assertNotIn("cast/faces/giant_angry.png", pictures)
        self.assertIn("The small blue boy: scared, with exactly the face of", prompt)

    def test_a_thing_is_not_asked_for_a_face(self):
        plan, _, _ = staged.fresh()
        for beat in plan["beats"]:
            beat["who"]["giant"]["face"] = "none"
        staged.write(self.ep, episode=plan)
        prompt, pictures = self.request("s01")
        self.assertIn("cast/giant.png", pictures)
        self.assertNotIn("The giant:", prompt)

    def test_someone_seen_from_behind_is_not_asked_for_a_face(self):
        """Asked for a face, a model turns them round until it shows."""
        self.pick("s01", "s01_end")
        self.assertIn("cast/faces/hero_scared.png", self.request("s02")[1])
        plan, lay, _ = staged.fresh()
        plan["shots"][1]["poses"] = {"hero": "behind"}
        for pose in ({"looks": "away"}, {"looks": "right", "back": True}):
            lay["people"]["hero"]["poses"]["behind"] = {"file": "cast/hero.png", **pose}
            staged.write(self.ep, episode=plan, layout=lay)
            prompt, pictures = self.request("s02")
            self.assertNotIn("cast/faces/hero_scared.png", pictures)
            self.assertIn("The small blue boy: seen from behind; the stick in his belt.", prompt)

    def test_a_picture_of_a_part_of_the_beat_is_asked_for_in_its_own_words(self):
        plan = staged.fresh()[0]
        plan["shots"][0]["shows"] = {"start": "The hero hears the gate.", "end": "The hero feels a hand."}
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        prompt = self.request("s01")[0]
        self.assertIn("The moment: The small blue boy hears the gate. Whoever stands on the ground", prompt)
        self.assertNotIn("The giant comes through the gate", prompt)
        self.assertIn("The moment: The small blue boy feels a hand.", self.request("s01_end")[0])
        self.assertIn("The moment: The child is in the doorway. The giant's hand is on", self.request("s02")[0])  # the beat's own again
        self.assertIn("It starts: The small blue boy hears the gate. It ends: The small blue boy feels a hand. What each one does: ",
                      shots.between(self.show, self.ep, plan, plan["shots"][0], images.load_takes(self.ep))[2])

    def test_a_view_nobody_has_a_picture_of_gets_the_place_as_it_is(self):
        plan = staged.fresh()[0]
        plan["shots"][0].update(camera="low", still_prompt="Dust hangs in the air.", still_refs=["cast/door.png"])
        staged.write(self.ep, episode=plan)
        prompt, pictures = self.request("s01")
        self.assertEqual(pictures[-2:], ["cast/door.png", "cast/yard.jpg"])
        self.assertIn("is the real place", prompt)
        self.assertIn("Dust hangs in the air.", prompt)

    def test_a_picture_that_comes_again_is_not_made_again(self):
        plan = staged.fresh()[0]
        plan["shots"][1]["camera"] = "main"
        staged.write(self.ep, episode=plan)
        self.refuses("s02 is the picture s01_end: the shot goes on from it", self.request, "s02")
        self.refuses("the plan has no keyframe 's09'", self.request, "s09")

    def test_every_request_can_be_read_before_the_first_is_paid_for(self):
        """In a real one something was in the wrong hand, and nobody had looked."""
        self.pick()
        self.refuses("pick the shot's start still first", keyframes.request, self.show, self.ep, "s01_end")
        rough = [p.name for p in keyframes.request(self.show, self.ep, "s01_end", rough=True)[1]]
        self.assertEqual(rough[:2], ["s01_end.jpg", "s01_start.jpg"])  # the start's rough frame, in place of its still
        plan, said = staged.fresh()[0], io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(keyframes.main(["keyframes.py", str(self.show), str(self.ep), "--rough"]), 0)
        self.assertEqual([line[3:] for line in said.getvalue().splitlines() if line.startswith("== ")],
                         [keyframes.name_of(f) for f in beats.frames(plan) if not f["same"]])
        self.assertEqual(said.getvalue().count("prompt: Finish the first attached picture."), said.getvalue().count("== "))
        self.pick("s01")
        kept = [p.name for p in keyframes.request(self.show, self.ep, "s01_end", rough=True)[1]]
        self.assertNotIn("s01_start.jpg", kept)  # a still that is picked goes before a rough frame

    def test_a_picture_without_its_rough_frame_is_not_asked_for(self):
        (self.ep / "layout" / "s01_start.jpg").unlink()
        self.refuses("s01: its rough frame isn't drawn yet", self.request, "s01")


class Grades(Case):
    """The light turns in the edit, so neither the painter nor the video model is asked for it."""

    def setUp(self):
        super().setUp()
        self.plan, self.lay = staged.dusk(self.show, self.ep)
        staged.picked(self.show, self.ep, plan=self.plan)

    def test_the_end_is_painted_in_the_light_that_the_shot_starts_in(self):
        for own in (True, False):
            prompt, pictures = self.request("s01_end")
            self.assertEqual(pictures[:2], ["episodes/01/layout/s01_end_filmed.jpg", "episodes/01/stills/s01_try1.jpg"])
            self.assertIn("The light: morning sun, low, from the right.", prompt)
            self.assertIn("picture 2 is how this shot starts, a moment earlier: the same place, light, clothes and colours", prompt)
            self.assertNotIn("orange", prompt)
            if own:  # and now the light isn't the camera's, but that of the beats
                light = self.lay["places"]["yard"]["cameras"]["dusk"].pop("light")
                for beat in self.plan["beats"][1:]:
                    beat["light"] = light
                staged.write(self.ep, episode=self.plan, layout=self.lay)
                self.assertIn(f"The light: {light}.", self.request("s02")[0])

    def test_the_next_shot_takes_after_the_end_with_the_look_on_it(self):
        prompt, pictures = self.request("s02")
        self.assertEqual(pictures[1], "episodes/01/stills/s01_end_try1_graded.jpg")
        self.assertIn("picture 2 is the same moment seen from another side: the same light, clothes, dust and damage", prompt)
        self.assertIn("The light: deep orange light, from a low sun.", prompt)
        was, now = (staged.colour_at(self.ep / "stills" / f"s01_end_try1{name}.jpg", (0.9, 0.1)) for name in ("", "_graded"))
        for a, b, keep in zip(now, was, (1, 0.8, 0.5)):
            self.assertAlmostEqual(a, keep * b, delta=4)

    def test_it_can_be_read_before_anything_is_painted(self):
        self.pick()
        rough = {name: [p.name for p in keyframes.request(self.show, self.ep, name, rough=True)[1]][:2] for name in ("s01_end", "s02")}
        self.assertEqual(rough, {"s01_end": ["s01_end_filmed.jpg", "s01_start.jpg"], "s02": ["s02_start.jpg", "s01_end.jpg"]})

    def test_the_take_runs_between_two_pictures_in_one_light(self):
        start, end, words = shots.between(self.show, self.ep, self.plan, self.plan["shots"][0], images.load_takes(self.ep))
        self.assertEqual((start, end), ("episodes/01/stills/s01_try1.jpg", "episodes/01/stills/s01_end_try1.jpg"))
        self.assertIn("The camera doesn't move.", words)
        self.assertNotIn("the light", words)

    def test_a_take_is_told_who_grows_and_that_everybody_else_does_not(self):
        shot = self.plan["shots"][0]
        words = lambda: shots.between(self.show, self.ep, self.plan, shot, images.load_takes(self.ep))[2]  # noqa: E731
        self.assertIn("Everyone keeps their size.", words())
        shot["size"] = "the hero grows as tall as the house."
        self.assertIn("Only this changes size: the small blue boy grows as tall as the house. Everyone else keeps theirs.", words())
        self.assertNotIn("Everyone keeps their size", words())


class OnTheApiRoute(Case):
    def test_a_keyframe_is_made_and_logged_under_its_own_name(self):
        self.pick("s01")
        self.reach("keyframes")
        sent = []
        images.make("still", self.show, self.ep, "s01_end", go=True, transport=lambda model, body: sent.append(body) or PICTURE)
        parts = sent[0]["contents"][0]["parts"]
        self.assertEqual(base64.b64decode(parts[0]["inlineData"]["data"]), (self.ep / "layout" / "s01_end.jpg").read_bytes())
        call = images.load_takes(self.ep)["calls"][-1]
        self.assertEqual((call["id"], call["file"], call["version"]), ("s01_end", "episodes/01/stills/s01_end_try1.png", "test-1"))

    def test_a_fix_changes_the_picked_end_still(self):
        self.pick("s01", "s01_end")
        self.reach("keyframes")
        lines = images.fix(self.show, self.ep, "s01_end", "Take the bracelet off.")
        self.assertIn("stills/s01_end_try1.jpg", lines[1])

    def make(self, sid, **kw):
        self.sent = []
        return shots.make(self.show, self.ep, sid, transport=lambda body: self.sent.append(body) or CLIP, **kw)

    def test_a_clip_runs_between_its_two_stills_a_second_longer_at_both_ends(self):
        staged.picked(self.show, self.ep)
        self.reach("motion")
        lines = self.make("s01", go=True)
        self.assertIn("4 s at 360p", lines[0])
        data = json.dumps(self.sent[0])
        for name in ("s01_try1.jpg", "s01_end_try1.jpg"):
            self.assertIn(base64.b64encode((self.ep / "stills" / name).read_bytes()).decode(), data)
        for words in ("It starts: The giant comes through the gate, and the small blue boy sees it. It ends: The child is in the doorway.",
                      "the small blue boy goes from calm to scared", "For about the first second", "over about a second before the end",
                      "natural motion blur", "feet step and grip the ground and never slide", "The camera doesn't move."):
            self.assertIn(words, data)

    def test_whoever_is_pushed_back_may_slide(self):
        staged.picked(self.show, self.ep)
        for does, words in (("strides in and grabs at the hero", "and never slide"), ("shoves the hero back", "and slide only where somebody is pushed")):
            plan = staged.fresh()[0]
            plan["shots"][0]["does"]["giant"] = does
            staged.write(self.ep, episode=plan)
            self.reach("motion")
            self.make("s01", go=True)
            self.assertIn(f"feet step and grip the ground {words}", json.dumps(self.sent[-1]))

    def test_a_clip_is_filmed_without_the_light_that_the_edit_draws(self):
        staged.picked(self.show, self.ep)
        self.reach("motion")
        self.make("s03", go=True)
        data = json.dumps(self.sent[0])
        self.assertIn("It ends: The giant backs away and holds its chest.", data)
        self.assertNotIn("light on its chest", data)
        plan = staged.fresh()[0]
        plan["shots"][2]["video_prompt"] = "Sparks fly off its chest."
        staged.write(self.ep, episode=plan)
        self.reach("motion")
        self.refuses("s03's \"video_prompt\" says 'sparks'", self.make, "s03", go=True)
        self.assertEqual(self.sent, [])  # and nothing was paid for

    def test_what_has_happened_to_someone_stays_on_them_in_the_clip(self):
        """A take starts from its still, and adds no lasting dirt by itself; and somebody who is dusty at both ends comes out clean in between."""
        plan = staged.fresh()[0]
        plan["beats"][0]["state"]["giant"] = "a torn sleeve"
        plan["beats"][1]["state"]["hero"] = "dust on his back"
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        words = lambda n: shots.between(self.show, self.ep, plan, plan["shots"][n], images.load_takes(self.ep))[2]  # noqa: E731
        self.assertIn("What has happened to them shows on them all the way through, and doesn't wear off: the giant: a torn sleeve. "
                      "By the end this shows too, and stays: the small blue boy: dust on his back.", words(0))
        self.assertIn("doesn't wear off: the small blue boy: dust on his back; the giant: a torn sleeve. ", words(1))
        self.assertNotIn("By the end this shows too", words(1))
        plan["beats"][3]["state"]["hero"] = "none"  # washed clean on the way
        self.assertIn("doesn't wear off: the giant: a torn sleeve. ", words(2))
        self.assertNotIn("dust", words(2))
        for beat in plan["beats"]:
            beat["state"] = {}
        self.assertNotIn("What has happened to them", words(0))

    def test_a_take_that_is_made_sharp_keeps_what_is_on_them(self):
        """The sharp version is a new take, not a copy."""
        plan = staged.fresh()[0]
        plan["beats"][1]["state"]["hero"] = "dust on his back"
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        self.reach("motion")
        self.make("s02", go=True)
        lines = shots.fix(self.show, self.ep, "s02", "Make it sharper.", final=True)
        self.assertIn("prompt: Make it sharper. Keep everything else the same. What has happened to them shows on them all the way through, and doesn't "
                      "wear off: the small blue boy: dust on his back.", lines)

    def test_a_clip_is_told_who_leaves_and_who_comes(self):
        """"Nobody disappears" was asked of the very shot in which somebody goes inside."""
        staged.picked(self.show, self.ep)
        self.reach("motion")
        self.assertIn("Nobody appears or disappears.", "\n".join(self.make("s01")))
        words = "\n".join(self.make("s02"))
        self.assertIn("By the end the child is out of sight: inside the house. Nobody else appears or disappears.", words)
        two = staged.fresh()[0]
        two["beats"][2]["who"]["giant"] = dict(staged.INSIDE)
        self.assertIn("By the end the child and the giant are out of sight: inside the house. Nobody else",
                      shots.between(self.show, self.ep, two, two["shots"][1], images.load_takes(self.ep))[2])
        new = staged.fresh()[0]
        del new["beats"][0]["who"]["child"]  # the first beat doesn't know them yet
        self.assertIn("By the end the child is in the picture too.",
                      shots.between(self.show, self.ep, new, new["shots"][0], images.load_takes(self.ep))[2])
        plan = staged.fresh()[0]
        plan["shots"][1]["camera"] = "tight"
        plan["shots"][1]["beats"] = ["b1", "b2"]  # the giant comes into the close view
        lay = staged.fresh()[1]
        lay["places"]["yard"]["cameras"]["tight"] = {"crop": "main", "zoom": 4, "centre": [0.32, 0.77]}
        staged.write(self.ep, episode=plan, layout=lay)
        self.assertIn("By the end the giant is in the picture too.",
                      shots.between(self.show, self.ep, plan, plan["shots"][1], images.load_takes(self.ep))[2])

    def test_a_clip_that_goes_on_from_the_last_one_wastes_no_second(self):
        plan = staged.fresh()[0]
        plan["shots"][1].update(continuous="dust rolls across the lens", camera="main", seconds=5)
        self.assertEqual([beats.spare(plan, s["id"]) for s in plan["shots"]], [(1, 0), (0, 1), (1, 1)])
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        first, second = (shots.between(self.show, self.ep, plan, s, images.load_takes(self.ep))[2] for s in plan["shots"][:2])
        self.assertIn("For about the first second", first)
        self.assertIn("still moving there", first)
        self.assertNotIn("in that last second", first)
        self.assertNotIn("For about the first second", second)
        self.assertIn("in that last second", second)
        takes = images.load_takes(self.ep)  # the first take is cut short, so the next one goes on from where it was cut
        takes["picks"]["joins"] = {"s01": "a.png", "s02": "b.png"}
        starts = [shots.between(self.show, self.ep, plan, s, takes)[0] for s in plan["shots"][:2]]
        self.assertEqual(starts, ["episodes/01/stills/s01_try1.jpg", "b.png"])

    def test_a_clip_uses_the_name_that_the_cast_gives_for_it(self):
        """A model that heard the hero's name dressed him in the jewellery of a thousand paintings."""
        cast = staged.fresh()[2]
        cast["giant"]["called"] = "the big hill man"
        staged.write(self.show, cast={"cast": list(cast.values())})
        staged.picked(self.show, self.ep)
        plan = staged.fresh()[0]
        words = shots.between(self.show, self.ep, plan, plan["shots"][0], images.load_takes(self.ep))[2]
        self.assertIn("The big hill man comes through the gate", words)
        self.assertNotIn("The giant", words)

    def test_a_clip_never_names_someone_in_disguise(self):
        """The hill that is a demon was "out of the picture" by the end, and so the video model heard of a python."""
        plan, _, cast = staged.fresh()
        cast["giant"]["disguise"] = {"stand": "the hill"}
        staged.write(self.show, cast={"cast": list(cast.values())})
        plan["shots"][1]["camera"] = "tight"
        plan["shots"][1]["beats"] = ["b1", "b2"]
        lay = staged.fresh()[1]
        lay["places"]["yard"]["cameras"]["tight"] = {"crop": "main", "zoom": 4, "centre": [0.32, 0.77]}
        staged.write(self.ep, episode=plan, layout=lay)
        staged.picked(self.show, self.ep)
        words = shots.between(self.show, self.ep, plan, plan["shots"][1], images.load_takes(self.ep))[2]
        self.assertIn("Nobody appears or disappears.", words)

    def test_a_clip_is_not_asked_for_a_face_nobody_sees(self):
        self.close()
        staged.picked(self.show, self.ep)
        self.reach("motion")
        words = "\n".join(self.make("s02"))
        self.assertNotIn("the giant goes from", words)
        self.assertIn("Every face keeps the expression it has.", words)

    def test_no_clip_is_made_without_its_end_still(self):
        self.pick("s01")
        self.reach("motion")
        self.refuses("s01: no approved still for s01_end", self.make, "s01", go=True)
        self.assertEqual(self.sent, [])
        self.pick()
        self.reach("motion")
        self.refuses("s01: no approved still for s01 and s01_end", self.make, "s01", go=True)

    def test_what_happens_in_between_is_said_in_between(self):
        plan = staged.fresh()[0]
        plan["shots"][0]["video_prompt"] = "The hero waves the child in first."
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        self.reach("motion")
        self.assertIn("It starts: The giant comes through the gate, and the small blue boy sees it. Then: The small blue boy waves the child in "
                      "first. It ends: The child is in the doorway.", "\n".join(self.make("s01")))  # a name goes from the start of a sentence too

    def test_a_camera_that_goes_from_one_place_to_another_is_told_which_way(self):
        staged.picked(self.show, self.ep)
        for cameras, words in ((["main", "close"], "The camera moves slowly closer all the way through, from what the first picture shows to "
                                                   "what the last one shows."),
                               (["close", "main"], "The camera moves slowly back all the way"), (["main", "low"], "The camera moves slowly all the way"),
                               (["main", "side"], "The camera moves slowly across all the way"), (["main", "main"], "The camera doesn't move.")):
            plan, lay, _ = staged.fresh()
            plan["shots"][0]["camera"] = cameras
            lay["places"]["yard"]["cameras"].update(side={"crop": "main", "zoom": 1.5, "centre": [0.6, 0.62]})
            if "side" in cameras:
                lay["places"]["yard"]["cameras"]["main"] = {**lay["places"]["yard"]["cameras"]["main"], "crop": "all", "zoom": 1.5, "centre": [0.42, 0.62]}
                lay["places"]["yard"]["cameras"]["all"] = staged.fresh()[1]["places"]["yard"]["cameras"]["main"]
                lay["places"]["yard"]["cameras"]["side"]["crop"] = "all"
            staged.write(self.ep, episode=plan, layout=lay)
            self.assertIn(words, shots.between(self.show, self.ep, plan, plan["shots"][0], images.load_takes(self.ep))[2])

    def test_a_moment_on_the_way_is_said_on_the_way(self):
        plan, lay, _ = staged.fresh()
        plan["shots"][0].update(beats=["b1", "b2", "b3"], video_prompt="He never looks away.")
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        self.assertIn("It starts: The giant comes through the gate, and the small blue boy sees it. Then: The child is in the doorway. The giant's "
                      "hand is on the small blue boy. He never looks away. It ends: The small blue boy ducks under the hand.",
                      shots.between(self.show, self.ep, plan, plan["shots"][0], images.load_takes(self.ep))[2])

    def test_a_clip_does_what_the_rough_cut_showed(self):
        plan = staged.fresh()[0]
        plan["shots"][0].update(beats=["b1", "b2", "b3"], beat_times=[0, 0.9, 1.4], camera=["main", "close"], camera_times=[0.5, 1.2],
                                reacts_to="the hand coming down", does={"hero": ["lifts his stick", "ducks"], "giant": "grabs at the hero"})
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        words = shots.between(self.show, self.ep, plan, plan["shots"][0], images.load_takes(self.ep))[2]
        for says in ("Then: After about 1.9 seconds: The child is in the doorway.",  # the clip starts a second before the shot does
                     "What each one does: the small blue boy lifts his stick, then ducks; the giant grabs at the small blue boy.",
                     "The camera stands still for the first 1.5 seconds, then moves slowly closer, from what the first picture shows to what "
                     "the last one shows, and is there after 2.2 seconds. It reacts to the hand coming down."):
            self.assertIn(says, words)

    def test_what_they_do_never_names_someone_who_is_not_to_be_seen(self):
        plan, _, cast = staged.fresh()
        cast["giant"]["disguise"] = {"stand": "the hill", "bend": "the hill"}
        staged.write(self.show, cast={"cast": list(cast.values())})
        plan["shots"][0].update(camera=["main", "close"], reacts_to="the giant waking up", video_prompt="Dust falls.", shows={
            "start": "The hero stands by the door.", "end": "The hero feels a hand."},
            does={"hero": "looks for the giant", "child": "runs for the doorway", "giant": "opens one eye"})
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        words = shots.between(self.show, self.ep, plan, plan["shots"][0], images.load_takes(self.ep))[2]
        self.assertIn("What each one does: the child runs for the doorway. ", words)
        self.assertNotIn("giant", words)
        self.assertNotIn("one eye", words)

    def test_a_camera_that_moves_is_told_how(self):
        plan = staged.fresh()[0]
        plan["shots"][0]["camera_move"] = "pushes in slowly"
        staged.write(self.ep, episode=plan)
        staged.picked(self.show, self.ep)
        self.reach("motion")
        self.assertIn("The camera pushes in slowly.", "\n".join(self.make("s01")))


class OnTheHandRoute(Case):
    def cards(self, kind):
        return {"keyframes": cards.keyframe_cards, "motion": cards.motion_cards}[kind](self.show, self.ep, staged.fresh()[0])

    def test_a_card_has_what_the_api_would_get(self):
        self.pick("s01")
        self.reach("keyframes")
        text = self.cards("keyframes")
        prompt, pictures = self.request("s01_end")
        self.assertIn(f"**Attach, in this order:** {', '.join(pictures)}\n\n> {prompt}", text)
        self.assertIn("Save as `s01_end_try1.png`.", text)
        self.assertNotIn("Save as `s01_try1.png`.", text)  # that one is picked
        self.assertIn("Not yet:\n\n- s02_end: pick the shot's start still first", text)

    def test_a_picture_left_open_gets_no_card(self):
        self.pick("s02")
        for s in ("beats", "layout", "roughcut"):
            stage.approve(self.show, self.ep, s, "Yes to all but the end of s02.", staged.rough(self.show, self.ep) if s == "roughcut" else None,
                          leave=["s02_end"])
        text = self.cards("keyframes")
        self.assertIn("Save as `s01_try1.png`.", text)
        self.assertNotIn("Save as `s02_end_try1.png`.", text)
        self.assertIn("- s02_end isn't approved yet: the rest was approved without it\n"
                      "- s03 shows the same moment as s02_end, which isn't approved yet", text)

    def test_cards_wait_for_their_gate_too(self):
        self.refuses("the keyframes stage comes after beats", self.cards, "keyframes")
        self.refuses("the motion stage comes after beats", self.cards, "motion")
        self.assertEqual(cards.main(["cards.py", str(self.ep / "episode.json")]), 1)  # and the old cards are no way round

    def test_a_motion_card_names_both_stills(self):
        staged.picked(self.show, self.ep)
        self.reach("motion")
        text = self.cards("motion")
        self.assertIn("**First frame:** episodes/01/stills/s02_try1.jpg\n\n**Last frame:** episodes/01/stills/s02_end_try1.jpg", text)
        self.assertIn("4 s. Two to four takes.", text)


if __name__ == "__main__":
    unittest.main()
