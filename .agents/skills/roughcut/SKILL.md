---
name: roughcut
description: "Play an approved layout as a moving film, in code and for free: the cut-outs go through every shot's moves, the camera makes its own, every shot has its true length, and a review page asks a few plain questions. Use once the layout is approved, and before the first sheet, still or take is paid for."
---

# Rough cut

**In:** an approved layout (skill `layout`), and what every shot says of its moves (`does`, `reacts_to`, `beat_times`,
`camera_times`: the header of `tools/beats.py`).
**Out:** the whole episode as a rough film, and a page to watch and judge it on.
**Made by:** `python3 tools/roughcut.py SHOW_DIR EPISODE_DIR LANG OUT.mp4`, then
`python3 tools/board.py roughcut SHOW_DIR EPISODE_DIR OUT.mp4 OUT.html`. Both run here and cost nothing.
**Checked by:** `python3 tools/moves.py SHOW_DIR EPISODE_DIR`, and with the film `tools/stage.py check SHOW_DIR EPISODE_DIR OUT.mp4`.
**Approved by:** Harsh, by watching it at full speed.

**Nothing is paid for before this is approved:** no sheet, no still, no take, no voice. A shot that is too long, someone who only
stands there, an action that is shown twice: all of it shows here, and costs a line in the plan. Later it costs a take, and the stills
under it. Whoever has no sheet yet is drawn in plain shapes (`tools/standins.py`), and so is a place that has no picture.

## Steps

1. **Say what happens in every shot.** In the plan: what everyone in it does, in ten words at most (`does`), and what a camera that moves
   answers (`reacts_to`). When something doesn't take the whole shot, say when: `beat_times` for the people, `camera_times` for the camera.
2. `python3 tools/moves.py SHOW_DIR EPISODE_DIR`, and fix every line it prints: someone who is in a picture twice, an action that is shown
   twice, a size that jumps at a cut, somebody with nothing to do, a camera that moves without a reason, a line that is said by someone
   whose face we see, two pieces of a take that show nearly the same.
3. **Make the film, and watch it once at full speed** before you look at anything else. Then shot by shot: where does the eye go, what
   is over too soon, where does nothing happen? In a fight, read only what the opponent does, from shot to shot, and then who is ahead (the
   page has both). Feel its beat: short pieces after every blow, one calm moment that is held, never an even beat. The pieces of an exchange
   (`cuts`) are in this film as they will be in the finished one, as close and as long. Mend it now.
4. **The page.** Send Harsh the film and its questions, and wait: Does the story read? Does everyone do something in every shot? Is
   anything too long, too short or in the wrong place? Does the fight go both ways?
5. **They want something changed.** A length, a caption or a time inside a shot: change the plan, and make the film again. Somebody
   stands elsewhere, or a camera does: that is the layout, so take it back (`tools/stage.py back ... layout`), and send its pack and the new
   film together.
6. The answer goes in with `tools/stage.py approve ... roughcut "Harsh's words" OUT.mp4`. From then on sheets and stills can be paid for,
   in that order (skills `cast` and `keyframes`).

## Rules

- **A scene that is finished already comes in as a shot of the edit** (`film`: the header of `tools/assemble.py`), with its own sound. In an
  upright film it is framed upright first, shot by shot.
- **Judge the story, the lengths and the moves by it, never the looks.** It is rough on purpose. Don't polish it.
- **The captions say what can't be seen in it.** If a shot reads only by its caption, ask whether it will read as a film.
- **What can't be heard yet is written at the top right:** the turns of the music, and the key sounds as they come (`hear` in the beats).
  Changing one costs nothing, and takes back no approval of a picture.
- **The light of a fight is in it:** beams, glows, flashes and impact frames, where the edit will draw them over the takes. Judge them here
  too: is a blow felt, does the light come from where it should, is there one flash too many?
- **"Watches" is not something to do.** Say what moves in them: a step back, a turn of the head, hands over the mouth.
- **The stills and the takes follow it.** A still is painted over a rough frame that this film went through, and a take is asked for what it
  showed: who does what, when, and what the camera answers. So don't change that in a prompt. Change the plan, and show it again.
- **The voice is a stand-in too.** It is there for the length of the lines. Where the machine has none for a language, the words are written.
- **The camera looks past the painted place** where plain shapes show at the edge. A video model would make that part of the place up:
  move the camera less, or have a wider picture made.
