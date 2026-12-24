---
name: intake
description: "Check the stills and takes that came back, by hand or by API, against the plan, and record the picks in takes.json. Use when a batch of files arrives."
---

# Intake

**In:** takes named `sNN_takeK.mp4`, and the episode's `episode.json`.
**Out:** `takes.json` (every take: shot, file, length, frame rate, size, model and version, the
problems found, and whether it was picked) and a contact sheet of frames per take to pick from.
**Checked by:** a tool, built in Part 3 (SPEC.md); until then, ffprobe by hand.
**Approved by:** Harsh, on the picks.

## Steps

1. Match every file to a shot by its name. A file that matches no shot, or two files that are the
   same take, get flagged, not guessed.
2. Check each take's length (at least the shot's), frame rate and size against the plan.
3. Look at every take: does each face match its sheet, is the action the one asked for, is there
   text or a logo in the picture? Note what is wrong in plain words.
4. Propose a pick per shot, with the reason. Harsh confirms or swaps.
5. Record the model and version of each take, as Flow names it.
