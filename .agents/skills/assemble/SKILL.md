---
name: assemble
description: "Cut the picked takes into the episode with narration, music and captions, plus Shorts crops. Use once every shot has a pick."
---

# Assemble

**In:** `episode.json`, `takes.json`, the recorded narration, and a music bed the show may use.
**Out:** a 16:9 master, captions (SRT from the narration), and 9:16 Shorts of 30 to 60 seconds.
For a platform that takes one language per upload (`launch.py uploads` says which), one master
per language, each with that language's mix and captions.
**Made by:** `python3 tools/assemble.py SHOW_DIR EPISODE_DIR LANG OUT.mp4`; add `--review` for a draft
while shots are still to come. Its header lists the picks it reads and the levels a shot can set.
**Checked by:** the same tool: length within 5% of the plan, loudness near
-14 LUFS, no black or frozen stretch over half a second.
**Approved by:** Harsh, on the master and each Short.

## Steps

1. Trim each pick to its shot's length, skipping the hold at the start of the take.
2. Lay the shots in order; cut on action, cross-fade only between scenes.
3. Lay the narration, then the music under it, lowered while the voice speaks.
4. Add the title and any cards (the shots marked `"made_in": "edit"`).
5. Make the Shorts: the strongest 30 to 60 seconds, cropped to 9:16 around the action, with
   captions burned in and a last line that sends viewers to the full episode.
6. Look at every cut: the last frame of each shot beside the first frame of the next. Anyone in both must
   be in the same place and face the same way. If not, take a shot out or put another scene between.
7. Run the checks, then send Harsh the files.

## Rules

- Music must be licensed for the platform; record where it came from in `takes.json`.
- The edit never adds a character's line that the script did not have.
