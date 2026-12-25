---
name: story
description: "Write one episode of a show, from an idea and a target length to a script (episode.md) and a checked plan (episode.json). Use when starting an episode, trailer or Short."
---

# Story

**In:** the show's bible (who the characters are, the world, the narrator, the style line), the
idea for this episode, and its target length.
**Out:** `episode.md` (the script, for Harsh to read) and `episode.json` (the plan, for tools),
in the show's repo under `episodes/NN-slug/`.
**Checked by:** `python3 tools/episode.py check episodes/NN-slug/episode.json`.
**Approved by:** Harsh, on the script.

## Steps

1. Write the story as 5 to 7 beats first: the hook, the problem, two or three turns, the end, and
   what pulls the viewer to the next episode (or the game).
2. Break each beat into shots of 8 seconds or less. One idea per shot; cut on action. In a fight or a chase,
   keep to "Story across the cuts" in `LESSONS.md`, and name the `fight` in the plan (the header of
   `tools/episode.py`), so that the check finds any shot the threat is missing from.
3. Write the narration last, to fit: at most 2.5 words a second, read slowly. Leave some shots
   silent; music and ambience carry them.
4. Fill `episode.json`: for each shot its picture, cast, still prompt, video prompt and narration, and
   how it comes in when that isn't a straight cut (`"transition"`; the header of `tools/episode.py`).
   Titles and cards are `"made_in": "edit"`.
5. If the episode goes out in more than one language, list them in `languages` (primary first)
   and write narration as a map of language to line. Write the primary language first;
   translate once the script is approved, so each line reads naturally and still fits its shot.
6. Run the check and fix every line it prints. Then give Harsh the script.

## Rules

- The first 5 seconds must hook: a strong picture or a question, never a slow title.
- Keep to the show's bible. If a story needs something new (a character, a place), add it to the
  bible first and say so to Harsh.
- Stories drawn from tradition or scripture stay respectful and close to the source; when
  tellings differ, say which one this follows.
- Say what each shot shows, plainly. The prompts describe pictures, not feelings ("he grins", not
  "he feels happy").
- No one speaks on screen (no lip-sync). The narrator tells the story; a character's line is
  heard off screen: set `"speaker"` on the shot, and frame them from behind, far away, or out of
  the shot while it plays.
