---
name: layout
description: "Lay an episode out before any picture is made: a map of the place from above, everyone's true size, what each camera sees at every beat, and the continuity sheet, on one page to approve. Use once the beats are approved, before the rough cut."
---

# Layout

**In:** a plan whose beats are approved (`tools/stage.py show`), `cast.json`, and whatever sheets and pictures of places the show has.
What it doesn't have yet is drawn in plain shapes here: nothing is paid for before the rough cut is approved.
**Out:** `layout.json` beside the plan, a rough picture of the start and end of every shot in `layout/`, and the layout
pack: one page with the set map, the scale lineup, those pictures, every face, and the continuity sheet.
**Checked by:** `python3 tools/layout.py check SHOW_DIR EPISODE_DIR`. Its header says how `layout.json` is written.
**Approved by:** Harsh, on the pack.

Asked for a shot in words, a model makes up where everyone stands and how big they are, and does it again for the next
shot. Here it is decided once, in metres. Every picture is then made from it, and measured against it.

## Steps

1. **The place.** Take one picture of it, wide enough for the whole story: that is the main camera. Its horizon is where
   level lines meet. Something of a known height at a known distance gives the lens. A new place has no picture yet: choose the camera,
   and it is painted later to fit the map. Then put on the map whatever the story
   uses: buildings, doors, rooftops, where people hide, where the threat lands, water. And where the sun stands: the rough
   pictures are lit from there, and so are the stills made from them. If a picture needs it behind somebody's head, give that camera
   a sun of its own; films do.
2. **The sizes.** Everyone's height in metres, beside a landmark such as a door. The lineup shows them side by side. Look at the
   widest shot first: a giant leaves so little of the picture for the hero that no model can keep his face. Bring the giant down
   until he is big enough there.
3. **The poses.** One cut-out for every pose a beat needs, taken off a sheet (`layout.py cut`). A pose that is on no sheet is a
   stand-in for now (`stand_in`; the header of `tools/standins.py`), and gets its sheet once the rough cut is approved. Say how tall it is against standing, where the points are that touch (a hand, a jaw),
   where the `face` is, or that we see their `back`: a face that the camera can't see isn't asked for. And say what they hold in
   it (`props`), so that the check can hold it against the beats. Whoever is in another's hand or jaws is `held` there.
4. **The faces.** Every expression the beats name is listed under `expressions` in `cast.json`, with the file that it has or will have.
5. **The cameras.** Begin a place with a view that holds all of it. Make closer views as crops of that one: then places and
   sizes hold by themselves. A view from somewhere else is drawn in plain shapes. To have it painted, after the rough cut, make it a sheet
   with nobody in it, from those shapes and the painted wide view (skill `cast`), and give the camera that `picture`. Hold what comes back
   against the map: a model likes to paint the best-known corner of a place wherever it can.
6. **The check, then the pictures.** Fix every line `layout.py check` prints. Then `layout.py draw`, and look at every
   picture in order, and at its upright cut if a Short will be made. The rough cut plays them as a film (skill `roughcut`): try it
   before you send the pack, since a move that doesn't work sends the layout back.
7. **The requests.** `tools/keyframes.py SHOW_DIR EPISODE_DIR --rough` prints what will be asked for every still, for nothing. Read
   them all beside the pictures: a prop in the wrong place, a face nobody can see, or someone named who isn't there.
8. **The pack.** `python3 tools/board.py layout SHOW_DIR EPISODE_DIR OUT.html`. Put what only Harsh can decide in `ask`, and
   what Harsh asked for, with the shot that shows it, in `answers`: both stand at the top of the page. Send it, and wait.
9. The answer goes in with `tools/stage.py approve ... layout "Harsh's words"`. The rough cut comes next, and nothing is painted before
   that is approved too. If one picture isn't right yet, say so for the beats, the layout and the rough cut (`--open=s08_end`), redo that
   one, and send it by itself, with its upright cut and a close-up of what was wrong. Once it is right: `tools/stage.py approve ...
   s08_end "Harsh's words"`, with the new rough cut after it if that changed.

## Rules

- **Geography first.** The first shot in a place shows everyone who is there. If it can't, something ties the next shot to
  it, such as a shadow that passes over both, and that shot says so in `link`.
- **Contact is on a picture:** a grab, a bite or a blow is the start or the end of a shot, in the wide view or in a
  close-up, and the two who touch do touch there.
- **A grip needs air, and two sides.** Jaws or a hand round somebody are open as wide as what they hold, each half touches him, the
  body bends over them, and there is clear air under the feet. Shut jaws in front of a boy who stands on the ground are a near miss.
- **Against the light, all of it is dark:** the place, the ground and everyone, with the sun in the picture (`against`). One black
  figure in a yard that is lit as usual is only painted black, unless the sun stands right behind it (`dark`).
- **One light through a moment.** A place painted in another light says so (its camera's `light`), and every shot of that moment looks
  through such a camera. Let the light turn inside a shot, never at a cut, and let the edit turn it: the shot has two cameras with one
  view, and a `grade` that puts a look on it (`tools/grade.py`). Make the look first. The amber wide view is the usual one with it on.
- **To make somebody tower, put the camera near the ground,** below the hero's eyes. From above his head a giant steps back.
- **Nobody vanishes.** Someone out of sight is `hidden`, and an earlier picture shows them going there.
- **The two sides of a fight keep their sides,** and a prop stays where the last beat left it, in the cut-outs too.
- **Nobody far off seems to touch someone near.** Leave room between the two, or show the far one's feet on the ground.
- **The threat is in every picture of a fight:** itself, or a shadow, a beam or feathers of it, which say whose they are (`of`).
  The check looks for it in the rough pictures, not in the plan's words.
- **A light that the edit draws is an effect here** (`beam`, `glow`, `flash`, `impact`), from and to a point of somebody's pose ("giant.mouth"), so
  that it goes along with them. The pack and the rough cut show it. The stills are painted without it, over a rough frame of their own
  (`s08_end_filmed.jpg`), once the beat says what is `filmed`.
- **A cut at one moment changes the view clearly:** closer, wider, or round to another side.
- **A film that is watched on a phone held upright is made upright** (`"aspect": "9:16"` in the plan's settings), not cut out of a wide
  one. Put people above and below each other, or one behind the other and higher, not side by side. A camera a little above the head of
  whoever is near shows those behind over it. Buttons and text cover the bottom quarter and the last 15% at the right: the check keeps
  faces and blows out of there, and the pack shades it. A place that was painted wide is looked through by crops (`"shape": "16:9"`).
- **A stand-in that is bent out of a cut-out you have** (`"from"`; the header of `tools/standins.py`) is judged much better than plain
  shapes: the same person upside down, or with both arms up.
- **If a Short will be cut from it, set `upright` before the first camera is placed.** Whoever a shot is about stays in the middle
  third, and two who face each other stand one in front of the other: the camera low behind the hero, the giant over him. The check
  measures the upright cut, and the pack shows it for every picture.
- **Hold the beats against the bible once more:** who may die, what is never shown, how the show's own world does it. What the brief and
  the bible say differently is settled before the pack goes out, and asked about by name (`ask`).
- A rough picture that looks wrong is never touched up. Change the layout and draw it again.
- A change after the approval ends the approval: `stage.py back`, say why, and have it approved again. Only one thing may come in later: the
  painting of what was a stand-in. Put its `file` beside the `stand_in`, or give the camera its `picture`, and draw and check it again.
