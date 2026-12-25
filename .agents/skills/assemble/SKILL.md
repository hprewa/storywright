---
name: assemble
description: "Cut the picked takes into the episode with narration, music and captions, plus Shorts crops and a game's files. Use once every shot has a pick."
---

# Assemble

**In:** `episode.json`, `takes.json`, the recorded narration, and a music bed the show may use.
**Out:** a 16:9 master, captions (SRT from the narration), and 9:16 Shorts of 30 to 60 seconds.
For a platform that takes one language per upload (`launch.py uploads` says which), one master
per language, each with that language's mix and captions.
For a game: the picture with its effects and no narration, and each language's narration and captions apart.
**Made by:** `python3 tools/assemble.py SHOW_DIR EPISODE_DIR LANG OUT.mp4`; add `--review` for a draft
while shots are still to come. Its header lists the picks it reads and the levels a shot can set.
A game's files: `python3 tools/gamefiles.py SHOW_DIR EPISODE_DIR OUT_DIR LANG [LANG ...]`.
**Checked by:** the same tools: length within 5% of the plan, loudness near
-14 LUFS, no black or frozen stretch over half a second, no gap in the scene's sound at a cut,
and a file that phones play.
**Approved by:** Harsh, on the master and each Short.

## Steps

1. Trim each pick to its shot's length, skipping the hold at the start of the take.
2. Lay the shots in order, and choose how each one comes in (`"transition"` in the plan). Cut straight on
   action, inside a scene. Between scenes or times, use a `dissolve` (half a second; a second for night into
   day). Turn a `page` between pages of a book, or where the same person is in both pictures: a dissolve
   shows two of them. Use a `dip` to black where someone changes place, and before a title. The scenes'
   sounds overlap at every cut without asking.
3. Lay the narration, then the music under it, lowered while the voice speaks.
4. Add the title and any cards (the shots marked `"made_in": "edit"`).
5. Make the Shorts: the strongest 30 to 60 seconds, cropped to 9:16 around the action, with
   captions burned in and a last line that sends viewers to the full episode.
6. Watch every cut at full speed, not just each shot on its own. Look at the last frame of each shot beside the
   first frame of the next, and at the frames on both sides of the cut in a row. Anyone in both must be in the same
   place and face the same way, and a move that goes on must keep its direction, speed and arc. If not, take a
   shot out, put another scene between, or film the move as one shot. A fight must also pass the five checks in
   "Story across the cuts" (`LESSONS.md`).
7. Run the checks, then send Harsh the files.
8. For a game, once the cut is approved, make its files in every language it has, with ffmpeg 8 or newer.
   Play them in the engine itself, in the kind of build players get, before handing them over (see "In a
   Godot game").

## In a Godot game

- Start the picture (VideoStreamPlayer) and the narration (AudioStreamPlayer) in the same frame, both at full
  volume, and in a browser from a tap or a key: until the player touches the page it holds the voice back.
- The picture moves by the game's frames, the voice by the clock. Load the next level before the film, and
  bring the voice back to the picture if the game stalls:

      var before := 0
      var stalled := false

      func _process(_delta: float) -> void:
          var now := Time.get_ticks_msec()
          if stalled:
              voice.seek(film.stream_position)
          stalled = film.is_playing() and now - before > 130
          before = now

- For a browser game set `audio/driver/output_latency.web` to 150 in the project settings. At the usual 50 the
  picture's own sound breaks up on a slow device.

## Rules

- Music must be licensed for the platform; record where it came from in `takes.json`.
- The edit never adds a character's line that the script did not have.
