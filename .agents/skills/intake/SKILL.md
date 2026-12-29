---
name: intake
description: "Check the stills and takes that came back, by hand or by API, against the plan and the sheets, and record the picks in takes.json. Use when a batch of files arrives."
---

# Intake

**In:** stills named `sNN_tryK` or `sNN_end_tryK` and takes named `sNN_takeK.mp4`, and the episode's `episode.json`.
**Out:** `takes.json`: every file with its shot, model and version, and which one was picked.
**Checked by:** `tools/scale.py stills` and `tools/takes.py stills` for keyframes, `tools/takes.py check` for takes.
**Approved by:** Harsh, on the picks.

## Steps

1. Match every file to a shot by its name. A file that matches no shot, or two files that are the
   same take, get flagged, not guessed.
2. Check each take's length, frame rate and size against the plan. A take of a staged shot is two seconds longer than its shot,
   less one for each `continuous` join.
3. Run the checks. They find someone who changes size or vanishes, two who touch and no longer fit each other in size, colours and marks that
   drift, a part that melts, and an end that slows to a stop. They can't tell whether the acting is right, or whether a foot slides. Whom they
   couldn't measure they name ("by eye"), and also what should show on whom: dust, damage, tiredness. Look at those yourself.
4. Look at every take: does each face match its sheet, is the action the one asked for, do feet step and grip, is there
   text or a logo in the picture? Note what is wrong in plain words.
5. Propose a pick per shot, with the reason. Harsh confirms or swaps.
6. Record the model and version of each take, as Flow names it.
7. `tools/fingerprints.py SHOW_DIR` lists what keeps failing. Anything seen three times goes into `LESSONS.md`, and, if a
   script could see it a stage earlier, becomes a check there.
