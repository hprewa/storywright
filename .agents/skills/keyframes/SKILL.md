---
name: keyframes
description: "Make the start still and the end still of every shot from the approved layout and the sheets, check their sizes and colours, and show them in order on one board. Use once the rough cut is approved, before the animatic and before any video."
---

# Keyframes

**In:** an approved rough cut (skill `roughcut`), the layout under it, and the sheets.
**Out:** a picked still for the start and the end of every shot, in `takes.json` (`picks`: `stills` and `ends`), and the
keyframe board.
**Made by:** the request `tools/keyframes.py` writes, on the show's route for `stills`. By API: `tools/images.py still
SHOW_DIR EPISODE_DIR s08`, and `s08_end` for its end. By hand: `tools/cards.py --keyframes SHOW_DIR EPISODE_DIR`.
**Checked by:** `tools/scale.py stills` (everyone there, at the lineup's size) and `tools/takes.py stills` (the colours and
marks of their sheets, and a list of what should show on whom), then by eye.
**Approved by:** Harsh, on the board.

A picture that was left open when the layout was approved, and any other of the same moment, is refused until it is approved itself.

Whatever can go wrong should go wrong here: a flaw in a still is seen at a glance and costs one still, and left in, it comes
back in every take made from it.

## Steps

1. **Paint the stand-ins first.** Whoever is still drawn in plain shapes gets a sheet (skill `cast`), and a new place its picture. Put
   them in the layout, then run `layout.py draw` and `layout.py check`. The approvals hold as long as nobody moves. A still is refused until
   then: a painter copies whatever the rough frame shows.
   Then `python3 tools/keyframes.py SHOW_DIR EPISODE_DIR` lists every picture the plan needs. Run `tools/budget.py`, and read a
   dry run (without `--go`) before each paid call: it shows the words and every picture that goes with them. With `--rough` it
   prints every request before anything is paid for, with the rough frames in place of the stills to come.
2. **The order.** The widest view of a place first, since the others take its light from it. Then shot by shot: the start,
   and the end, which is made from the start. The next start still gets this end still too: it is the same moment.
3. **Look at each one enlarged before anything is made from it:** faces, hands, clothes, what everyone holds, how many
   people there are, the door, and the dust, the damage and the tiredness that should be on them by now. A flaw in a start still is in its end
   still too, and then in the take.
4. Pick it, and run the two checks. They also list what they can't measure: judge those by eye, and say so on the board.
5. **Something is wrong. Does it break the story or the look?** If not, it goes under "you may notice" on the board, and the
   still stays. If it does, **fix it in code before repainting:** move, scale, crop, shade or recolour the part, or paste it in
   from another still. That is free, and it changes nothing else. Only what code can't fix is paid for again: `images.py fix`,
   one change at a time. **Wrong twice:** the shot asks too much. Change the pose, the camera or the beat, which means the layout
   goes back to Harsh.
6. **The board:** `python3 tools/board.py keyframes SHOW_DIR EPISODE_DIR OUT.html`, every still in the order it will be seen, with what should show
   on whom under each. If it says that the plan puts nothing on anybody, and there is a fight in it, the story isn't finished (skill `story`).
   Send it with the paid tries per kept still (`tools/stage.py show`), and wait. The answer goes in with `tools/stage.py approve
   ... keyframes "Harsh's words"`.

## Rules

- Never from words alone. The first picture sent is always the rough frame: it holds the framing, the places and the sizes.
- A shot has an end still unless its ending doesn't matter, and then the plan says why (`no_end`). A contact, a landing or
  a change of face always has one.
- **State doesn't carry itself.** Whoever fell in the dust, was hit or is worn out looks like it in every still from that moment on, the start
  stills above all: a take shows what its first picture shows. The request asks for it by itself, from the beats' `state`. A painter follows the
  clean sheet all the same, so look for it. What is missing can be added in code, which is free, but then in every still from there on.
- An expression comes from its sheet, never from a word in the prompt. A pose that looks like no other has a `sheet` of its own, and a
  picture that fits one end of the shot only goes with that end (`still_refs`).
- **One light on everyone.** The request says where the sun stands for this camera. A figure lit from the front before a low sun
  looks pasted on: send it back, however good the rest is. So does one with an even pale line all round: light comes from one side,
  is broad there, and fades into the shade.
- One shot's end still and the next one's start still show the same moment, place, light and sizes: from another side, or straight on.
- **The frame is approved, so it stays.** Lay every still over its rough frame: the houses, the horizon and everyone's feet have to be
  where they were. A picture that came back closer in or further out is made again, however good it looks.
- Whoever stands dark before the sun gets no sheet in the request. One painted in daylight makes them light again.
- **A light that the edit turns isn't painted** (`grade`). The end of such a shot is made in the light it starts in, and the next start
  still from that end with the look on it. The board shows both as the film will: where their light differs, change the look.
- **A light that the edit draws isn't painted either:** a beam, a glow, a flash. The rough frame that goes out is without it, the request says
  what is `filmed`, and one that still speaks of light is refused. The board and the animatic show every still with its light on. If a painter
  adds some on its own, send the still back: the edit would draw a second one beside it.
- Put the end still well away from the start: between two poses close together, a big move comes back small.
- **To name a thing is to ask for it.** The request leaves out whoever isn't there, a face that is out of the picture, and
  whatever is "none". Don't put them back in with a `still_prompt`.
- What a prompt calls someone can bring a costume along. If their name does, give them another in the layout (`called`).
