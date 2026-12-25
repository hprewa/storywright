---
name: shots
description: "Turn a checked episode plan into stills and shots, by hand from prompt cards (a subscription such as Google Flow) or by API, as the show's production.json says: still first, then video. Use once the script and cast are approved."
---

# Shots

**In:** an `episode.json` that passes the check, and `cast.json` with approved sheets.
**Out:** prompt cards (`cards.md`), then stills and takes in the show's Drive folder, named by
shot (`s03_still.png`, `s03_take1.mp4`).
**Made by:** `python3 tools/cards.py episodes/NN-slug/episode.json episodes/NN-slug/cards.md`.
**Approved by:** Harsh, on each still before its video is made.

## Routes

Read the routes for `stills` and `shots` in the show's `production.json`, and run
`python3 tools/budget.py production.json episode.json` first.
- **Hand:** send the cards; the person runs them on their subscription and sends the files
  back, named as the cards say. Check each file arrived under the right name before going on.
- **API:** `tools/images.py` makes the stills and `tools/shots.py` the takes; both write model, version and
  cost to `takes.json`. Without `--go` they only show what would be sent and what it costs: read that first.
  Only within the budget; never change a route yourself.

## Steps

1. Read `LESSONS.md`. Make the cards. Send them to Harsh with the sheets to attach.
2. Harsh makes the still for each shot. Check it against the sheets (face, clothes, colours,
   view) before any video. A wrong still is fixed now: it is cheap here and costly later.
3. Harsh makes the video in Frames to Video, with the still as the start frame, at low
   resolution while trying. Two or three takes at most.
4. Takes come back named by shot. Hand them to intake.

## Holding a character and a movement

- **One thing is wrong in a good still:** `tools/images.py fix`, one change at a time, not a new still.
- **The look drifts during a take** (jewellery, a painted mark, other clothes): make a clean picture of the last
  moment too, and name it under `ends` in the picks. Words alone don't hold it.
- **The move matters** (a leap, a landing, a push): write it in the plan as the shot's `move`, make cards with
  `tools/cards.py --moves`, and let a person film it. The clip goes under `moves` in the picks. It must show an
  adult, only the movement is taken from it, and it is never committed.

## Rules

- Prompts describe what we see and how the camera moves; they end with the style line, which
  asks for no text, and say "No dialogue" unless a line is meant.
- If a shot fails twice, rewrite the shot (simpler action, a cut-away, a closer framing), update
  `episode.json`, and re-run the check.
- Note anything a take teaches in `LESSONS.md`, dated.
