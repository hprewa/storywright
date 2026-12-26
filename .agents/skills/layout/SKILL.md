---
name: layout
description: "Lay an episode out before any picture is made: a map of the place from above, everyone's true size, what each camera sees at every beat, and the continuity sheet, on one page to approve. Use once the beats are approved, before any keyframe."
---

# Layout

**In:** a plan whose beats are approved (`tools/stage.py show`), `cast.json` with approved sheets, and a picture of
each place with nobody in it.
**Out:** `layout.json` beside the plan, a rough picture of the start and end of every shot in `layout/`, and the layout
pack: one page with the set map, the scale lineup, those pictures, every face, and the continuity sheet.
**Checked by:** `python3 tools/layout.py check SHOW_DIR EPISODE_DIR`. Its header says how `layout.json` is written.
**Approved by:** Harsh, on the pack.

Asked for a shot in words, a model makes up where everyone stands and how big they are, and does it again for the next
shot. Here it is decided once, in metres. Every picture is then made from it, and measured against it.

## Steps

1. **The place.** Take one picture of it, wide enough for the whole story: that is the main camera. Its horizon is where
   level lines meet. Something of a known height at a known distance gives the lens. Then put on the map whatever the story
   uses: buildings, doors, rooftops, where people hide, where the threat lands, water, the sun.
2. **The sizes.** Everyone's height in metres, beside a landmark such as a door. The lineup shows them side by side.
3. **The poses.** One cut-out for every pose a beat needs, taken off a sheet (`layout.py cut`). A pose that is on no sheet
   gets a sheet first (skill `cast`). Say how tall it is against standing, where the points are that touch (a hand, a jaw), and
   where the `face` is: a face that the camera can't see isn't asked for.
4. **The faces.** Every expression the beats name is on its sheet, and listed under `expressions` in `cast.json`.
5. **The cameras.** Begin a place with a view that holds all of it. Make closer views as crops of that one: then places and
   sizes hold by themselves. A view from somewhere else is drawn in plain shapes, until its first keyframe is painted.
6. **The check, then the pictures.** Fix every line `layout.py check` prints. Then `layout.py draw`, and look at every
   picture in order. `tools/animatic.py ... --rough` plays them at their true lengths, for nothing.
7. **The pack.** `python3 tools/board.py layout SHOW_DIR EPISODE_DIR OUT.html`. Put what only Harsh can decide in `ask`, and
   what he asked for, with the shot that shows it, in `answers`: both stand at the top of the page. Send it, and wait.
8. His answer goes in with `tools/stage.py approve ... layout "his words"`. Nothing is painted before that.

## Rules

- **Geography first.** The first shot in a place shows everyone who is there. If it can't, something ties the next shot to
  it, such as a shadow that passes over both, and that shot says so in `link`.
- **Contact is on a picture:** a grab, a bite or a blow is the start or the end of a shot, in the wide view or in a
  close-up, and the two who touch do touch there.
- **Nobody vanishes.** Someone out of sight is `hidden`, and an earlier picture shows them going there.
- **The two sides of a fight keep their sides,** and a prop stays where the last beat left it.
- **The threat is in every picture of a fight:** itself, or a shadow, a beam or feathers of it, which say whose they are (`of`).
  The check looks for it in the rough pictures, not in the plan's words.
- **A cut at one moment changes the view clearly:** closer, wider, or round to another side.
- If a Short will be cut from it, set `upright`, and keep whoever the shot is about near the middle.
- A rough picture that looks wrong is never touched up. Change the layout and draw it again.
- A change after the approval ends the approval: `stage.py back`, say why, and have it approved again.
