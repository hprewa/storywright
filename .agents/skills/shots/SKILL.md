---
name: shots
description: "Turn the approved start and end stills into moving shots, by hand from cards (a subscription such as Google Flow) or by API, as the show's production.json says: two to four takes a shot, checked by tools, the best one picked. Use once the animatic is approved."
---

# Shots (the motion stage)

**In:** an approved animatic, and with it an approved start and end still for every shot (skills `keyframes`, `assemble`).
**Out:** takes named by shot (`s03_take1.mp4`), and a picked one for each shot in `takes.json`.
**Made by:** the route for `shots` in `production.json`. By API: `tools/shots.py SHOW_DIR EPISODE_DIR s03`. By hand:
`tools/cards.py --motion SHOW_DIR EPISODE_DIR`. Both refuse until the stages before are approved.
**Checked by:** `tools/takes.py check SHOW_DIR EPISODE_DIR s03`, then by eye (skill `intake`).
**Approved by:** Harsh, on the picks.

## Steps

1. Read `LESSONS.md`, and run `tools/budget.py`. Never change a route or a budget yourself.
2. Read the dry run of a shot (without `--go`): the words, the two stills, the length, the cost. The words come from the
   beats and the rules below. A long shot's beats on the way are in them already. Say in the shot's `video_prompt` what else happens
   in between, and in which order ("Only when the last child is out of sight inside does the door shut"). A shot with two cameras
   moves from the one to the other; `camera_move` says it in words of your own.
3. Make two takes at the trial resolution, the shots that matter most first. Run the check on them: it puts the one with the
   fewest faults first. Up to four takes. If none is good, change the shot, not the prompt: that means its keyframes too.
4. Look at every take at full speed, then at the frames the check names, enlarged. Pick one, and set its trim (`trims` in the
   picks): from where it is well under way to before it slows down.
5. `tools/takes.py picked` checks all the picks. Send Harsh the shots in order, and record the answer with `tools/stage.py`.

## Motion rules

- **Never from words alone.** A clip starts from its approved start still, and has its end still whenever the ending matters.
- **Contact is on screen.** A grab, a swallow or a hit shows the moment they touch, in the wide shot or in a close-up put in
  between. Someone leaves the picture, or is hidden, only if a keyframe shows where they went.
- **What the model can't do,** it isn't asked to: somersaults, flips, tumbling through the air, two who grapple. Either a
  person acts it out on video (the shot's `move`, `tools/cards.py --moves`), or the shot is split so that a cut or a flash
  hides the impossible middle (`split`): a burst of light, then the landing. The plan check finds these words.
- **A take keeps one light.** A model that is to turn it changes the place along with it, so the edit does (the shot's `grade`). Say
  nothing of it in `video_prompt`.
- **Faces come from the expression sheets.** A face changes only from the one in the start still to the one in the end still.
- **Film a second more at both ends, and never use the last one:** there a take slows down. The tools add the two seconds.
  Not at a `continuous` join: there one clip ends on the picture that the next one starts from, and both are used up to it.
- **The sound that comes with a take isn't used.** The whole sound is built in the sound stage.
- **Fast moves are blurred,** as a camera would see them. The request asks for it; if a take comes back sharp, add it in the edit.

## Holding a character and a movement

- **One thing is wrong in a good take or still:** `fix` in `tools/shots.py` and `tools/images.py`, one change at a time.
- **Rehearse small, then make it sharp:** try a shot at the "try" resolution until a take is right, pick it, and have the same clip made again in high
  definition with `fix ... --final`. Say what should be seen, never what shouldn't.
- **The look drifts during a take** (jewellery, a painted mark, other clothes): clean the end still. Words alone don't hold it.
- **A filmed move** must show an adult; only the movement is taken from it, and it is never committed.

## An episode made before there were stages

Its shots have a `still_prompt` and a `video_prompt` of their own. `tools/cards.py PATH/episode.json` writes the cards,
`images.py` and `shots.py` make them by API, and each still is approved before its video.
