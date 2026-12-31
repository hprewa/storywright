---
name: shots
description: "Turn the approved start and end stills into moving shots, by hand from cards (a subscription such as Google Flow) or by API, as the show's production.json says: two to four takes a shot, checked by tools, the best one picked. Use once the animatic is approved."
---

# Shots (the motion stage)

**In:** an approved animatic, and with it an approved start and end still for every shot (skills `keyframes`, `assemble`).
**Out:** takes named by shot (`s03_take1.mp4`), and a picked one for each shot in `takes.json`.
**Made by:** the route for `shots` in `production.json`. By API: `tools/shots.py SHOW_DIR EPISODE_DIR s03`. By hand:
`tools/cards.py --motion SHOW_DIR EPISODE_DIR`. Both refuse until the stages before are approved.
**Checked by:** `tools/takes.py check SHOW_DIR EPISODE_DIR s03`, and `tools/scale.py takes SHOW_DIR EPISODE_DIR` for the sizes in every piece of the
picked ones; then by eye (skill `intake`).
**Approved by:** Harsh, on the picks (`tools/board.py motion`).

## Steps

1. Read `LESSONS.md`, and run `tools/budget.py`. Never change a route or a budget yourself.
2. Read the dry run of a shot (without `--go`): the words, the two stills, the length, the cost. The words come from the
   beats and the rules below. A long shot's beats on the way are in them already. Say in the shot's `video_prompt` what else happens
   in between, and in which order ("Only when the last child is out of sight inside does the door shut"). A shot with two cameras
   moves from the one to the other; `camera_move` says it in words of your own.
   **Every request names three things:** the camera's move, what that move is a reaction to ("it follows him as he runs"), and
   what everyone in the frame does, the ones at the back too. They stand in the plan since the rough cut (`reacts_to`, `does`), and
   the request takes them from there. What was approved there isn't changed in a prompt.
3. Make two takes at the trial resolution, the shots that matter most first. Run the check on them: it puts the one with the
   fewest faults first. Up to four takes. **Only a fault that breaks the story or the look gets a retake;** the rest go under "you may
   notice" when the shots are sent. If none is good, change the shot, not the prompt: that means its keyframes too.
4. Look at every take at full speed, then at the frames the check names, enlarged. Pick one, and set its trim (`trims` in the
   picks): from where it is well under way to before it slows down. **An exchange that the edit cuts** gets the place of each piece instead
   (`cuts` in the picks; the header of `tools/assemble.py`). Look at the take frame by frame, one second at a time
   (`ffmpeg -ss 2 -t 1 -i TAKE -vf "scale=320:-1,tile=6x4" -frames:v 1 OUT.png`), find the frame where each blow lands, and let a piece end
   just after it. A closer piece needs the face in it: a real take has it somewhere else than the plan, so give it its `centre`.
5. **Lay the light over the picks** that the plan has any for: `tools/light.py SHOW_DIR EPISODE_DIR` lists them, and with a shot's id it writes a
   draft and draws it. Nobody in a take stands quite where they were drawn, so look at the sheet (`--look`), put the points right in the
   file that it names, and draw it again. It costs nothing, so do it until the light sits on the hand or in the mouth in every picture.
6. **Check all the picks, piece by piece:** `tools/takes.py picked`, and `tools/scale.py takes`, which prints how big everyone is every half second
   and at every cut. Read its table too, not only its faults. Where two who touch have drifted apart in size, pick another piece of the take, or film
   the shot again.
7. **The page:** join the picks with their light on (`tools/assemble.py ... --review`, with `--scratch` for
   a computer's voice where no line is recorded yet), then `python3 tools/board.py motion SHOW_DIR EPISODE_DIR
   FILM.mp4 OUT.html`. Every shot is there beside its start still, a moment of every piece, what should show on whom, and what the checks
   found. Look through it yourself first, then send it to Harsh, and record the answer with `tools/stage.py`.

## Motion rules

- **Never from words alone.** A clip starts from its approved start still, and has its end still whenever the ending matters.
- **Everyone keeps their size beside whoever they touch, in every piece.** In a close or medium piece a model evens sizes out: a small child's head
  grows until it matches that of the animal it holds. Two who touch are as far from the camera as each other, so no move of the camera explains
  that. `tools/scale.py` holds each piece against the start still by their key colours, and flags such a pair at more than 20%. In the next
  try, say how big they are beside each other in words that can be seen: "his whole head is no longer than the ox's ear" (still to be proved).
- **What has happened to somebody is in the first picture, or it isn't in the take.** A take starts from its still, and adds no lasting dust, damage
  or tiredness by itself. The request tells what the beats put on them (`state`), but don't count on the words. If the still is clean, make the
  still again, or lay the dust over the take in code, in every shot from the moment they got it. Then look for it, shot by shot, on the page.
- **Contact is on screen.** A grab, a swallow or a hit shows the moment they touch, in the wide shot or in a close-up put in
  between. Someone leaves the picture, or is hidden, only if a keyframe shows where they went.
- **In a fight the opponent fights too.** Every beat, and every request made from it, says what the opponent does as well as the hero:
  it advances when it is winning, strains when it is losing, and reacts when it is hit. One that only stands and fires reads as a machine.
- **An exchange of a fight is one take.** Ask for all of it in order, from the one blow to the next, and never for a cut. The two stills are
  the two blows, because only there does the model put a contact where it is wanted. A piece that is seen much closer has fewer points: half
  again as close is fine for a second, and a face that is held longer wants a take in 1080p, which costs half as much again.
- **Take every shot without its light.** A model draws a beam, a glow or a flash when and where it likes, and another one in every take. The
  edit draws them, at the very frame, and alike in every shot (`tools/light.py`). So the request says what is there without it: the mouth
  opens wide, the hands shake with the strain, the dust flies. A request that still speaks of light is refused.
- **Hide a hard turn of the camera.** The place melts in the middle of it. Let something pass close to the lens, or split the shot there, so
  that a cut in the edit's own flash hides it (`split`), with the new view behind it.
- **Say how long the camera stands still, and when it moves:** "the camera stands still for three seconds, then glides to the left",
  with who goes where. That keeps the sizes, and nobody turns up twice. `camera_times` in the plan puts it into the request.
- **What the model can't do,** it isn't asked to: somersaults, flips, tumbling through the air, two who grapple. Either a
  person acts it out on video (the shot's `move`, `tools/cards.py --moves`), or the shot is split so that a cut or the edit's flash
  hides the impossible middle (`split`), and then comes the landing. The plan check finds these words.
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
  definition with `fix ... --final`. Say what should be seen, never what shouldn't. What has to be mended in code, like dust or somebody's size, is
  mended in the small take first, and that one is picked: the sharp version is then made from it, and has it from the start.
- **The sharp version is a new take, not a copy.** It can add marks, jewellery, teeth or another colour, and change a size again. Pick it, run
  step 6 once more, and lay it beside the small one. Where the two disagree, enlarge the small take with an upscaler that runs here, which
  is free, and put that part back; if they disagree in much, use the enlarged one for the whole shot.
- **The look drifts during a take** (jewellery, a painted mark, other clothes): clean the end still. Words alone don't hold it.
- **A filmed move** must show an adult; only the movement is taken from it, and it is never committed.

## An episode made before there were stages

Its shots have a `still_prompt` and a `video_prompt` of their own. `tools/cards.py PATH/episode.json` writes the cards,
`images.py` and `shots.py` make them by API, and each still is approved before its video.
