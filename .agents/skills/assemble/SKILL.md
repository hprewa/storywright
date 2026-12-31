---
name: assemble
description: "Time the approved stills into an animatic, to see whether the story reads before it is filmed; then cut the picked takes into the episode with narration, music and captions, plus Shorts crops and a game's files. Use once the keyframes are approved, and again once every shot has a pick."
---

# Assemble

This skill has two stages of an episode: the animatic, before anything is filmed, and the edit.

## The animatic

**In:** the approved keyframes, and temporary sound: a bed, rough effects, a scratch reading of the lines. None of it is kept.
**Made by:** `python3 tools/animatic.py SHOW_DIR EPISODE_DIR LANG OUT.mp4`. Each still gets half of its shot; a camera that moves in glides over
the start still and melts into the end still. `--scratch` lets a computer say the English lines that aren't recorded yet. What has no sound
yet is listed, and an unrecorded line is written in the picture.
**Approved by:** Harsh, by watching it at full speed: `tools/stage.py approve ... animatic "Harsh's words" OUT.mp4`.

1. Watch it once, at full speed, before looking at anything else. If the story doesn't read as stills, video won't fix it.
2. Do the retell test here: someone who doesn't know the story watches it once, and tells it back. Whatever they miss or get
   wrong is a fault of the beats or the keyframes. (Its exact form belongs to the craft checks, which aren't in this repo yet.)
3. Change lengths and order now, while they cost nothing: the takes are filmed to these times. A new still goes back a stage.

## The edit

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

### Steps

1. Trim each pick to its shot's length. Skip the hold at the start of a take, and never use its last second. At a
   `continuous` join it is the other way round: use the take up to its last frame, and the next one from its first.
2. Lay the shots in order, and choose how each one comes in (`"transition"` in the plan). Cut straight on
   action, inside a scene. Between scenes or times, use a `dissolve` (half a second; a second for night into
   day). Turn a `page` between pages of a book, or where the same person is in both pictures: a dissolve
   shows two of them. Use a `dip` to black where someone changes place, and before a title. Use a `flash` of white for
   a move no model can do, with the cut to the landing in it. The scenes'
   sounds overlap at every cut without asking. Where the light turns in a shot, a `grade` does it: a look that comes in while its
   cause is on screen, such as a shadow that falls over somebody. Look at the cut to the next shot: both sides in one light.
   A shot with `cuts` comes out of the tool in its pieces already. Watch a fight at full speed for its beat: a cut right after each blow, on
   the move, and the calm moment long enough to breathe. A piece may lie a few frames earlier or later in its take (`cuts` in the picks);
   another length is a change of the plan. **The light of a fight** lies over the takes already (`tools/light.py`), and the tool takes the films
   that have it. It stops where one is missing, or older than its take. Is a light a frame late, or beside the hand it comes from?
   Change its file and draw it again. The same light looks the same in every shot, on both sides of a cut too.
   **An earlier take that the person likes better** than a planned shot goes in with `picks.instead` (the header of `tools/assemble.py` says
   how): it lasts as long as what it replaces, the plan and the approvals before the edit stay, and "why" has the person's own words. Nobody
   has held it against the layout. So try it in a copy of the episode first, and say what it costs before they choose: sizes that change at its
   cuts, somebody who falls out of the upright crop, light that is painted in.
3. Lay the narration, then the music under it, lowered while the voice speaks.
4. Add the title and any cards (the shots marked `"made_in": "edit"`).
5. Make the Shorts: the strongest 30 to 60 seconds, cropped to 9:16 around the action, with
   captions burned in and a last line that sends viewers to the full episode.
6. Watch every cut at full speed, not just each shot on its own. Look at the last frame of each shot beside the
   first frame of the next, and at the frames on both sides of the cut in a row. Anyone in both must be in the same
   place and face the same way, and a move that goes on must keep its direction, speed and arc. If not, take a
   shot out, put another scene between, or film the move as one shot. A fight must also pass the five checks in
   "Story across the cuts" (`LESSONS.md`). Does a shot replace one that the person had marked "keep"? Lay the two films of it next to each
   other, look at how much moves in each, and let them choose before you ask for the approval of the cut.
7. Run `python3 tools/cuts.py FILM.mp4 EPISODE_DIR`. It names every cut that lands on a picture that has almost stopped, that
   nobody can see, or that the plan doesn't have, and every jump in the sound. Cut on the move: leave the settling frames
   out. A shot that is meant to end still says why (`holds`), and one made of two takes that meet in a flash says so
   (`joined`). The edit is approved before its sound is built (skill `audio`).
8. Run the checks, then send Harsh the files.
9. For a game, once the cut is approved, make its files in every language it has, with ffmpeg 8 or newer.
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
