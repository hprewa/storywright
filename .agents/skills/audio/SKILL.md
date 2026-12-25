---
name: audio
description: "Make an episode's sound: the narration in every language, the music bed and the effects, mixed so a new language only needs a new voice track. Use once the script is approved, alongside the shots."
---

# Audio

**In:** an `episode.json` that passes the check, the show's bible (the narrator's voice for each
language, how to say the names), and the picked takes (their own ambience).
**Out:** for each language a narration track and a final mix; one music-and-effects track
shared by every language; captions per language.
**Made by:** `python3 tools/narration.py episodes/NN-slug/episode.json episodes/NN-slug/audio/`
for the timed scripts and captions; `tools/voices.py` and `tools/music.py` on the API route; the mix is
`tools/assemble.py`.
**Approved by:** Harsh, by listening to each language's narration before the mix.

## Routes

The `narration` and `music` routes in `production.json`. Narration by API: the text-to-speech
model, line by line from the timed script (cheap: pennies an episode). By hand: the person runs
the same lines in a subscription app, or reads them aloud, and sends the files back named by shot
and language (`s03_hi.wav`). Music by API: a music model request per bed; by hand: the same
request in a subscription app, or a track from a library that allows it.

## The tracks

Keep them apart until the last step, so changing a language never means re-mixing the rest:
- **Narration, one per language.** The only track that changes between languages.
- **Music and effects (M&E):** the music bed, the takes' own ambience, and added effects.
  Made once and shared by every language.
- **Mix per language:** narration over the M&E track, with the music lowered while the voice
  speaks.

A game takes the first two as they are and plays them together: `tools/gamefiles.py`.

## Steps

1. Make the timed scripts and captions with `tools/narration.py`.
2. **Narration.** Either a text-to-speech model, or a person reading the timed script.
   - Text-to-speech: use the voice the show's bible names for the language, every episode, and
     describe the delivery in plain words ("a warm grandmother telling a bedtime story, slow").
     Generate shot by shot, so a line that runs long can be redone alone. Each line must end
     inside its shot's time. Where one language needs another pace or a word said with care, give the shot
     a `delivery` for that language; the words stay as approved.
   - A person: they read from the timed script; record the whole episode in one sitting.
   - A real person's voice is used or copied only with their clear, recorded consent.
3. Listen to every line. Names and feeling are where it slips; fix them in the bible's
   pronunciation notes, not by changing the words.
4. **Music.** A licensed bed: generated (a music model) or from a library that allows it on the
   platform. Record its source and licence in `takes.json`.
5. **Effects.** Keep the takes' own ambience, and add effects where a shot is silent or a blow needs weight. Find the
   frame where the blow lands, and place the effect on it in the plan (the shot's `sounds`: a file, when it starts,
   how loud). They come from a CC0 library, or are made from noise and tones with a few lines of code.
6. **Mix:** narration on top, the music ducked under it, the whole episode near -14 LUFS. The music sits low, for a
   narrator; a film without one sets `music_mix` in the plan. Measure the takes, the effects and the music apart:
   a loud take can bury the music where it matters most.
   `tools/assemble.py` checks it.

## Languages

- The picture is the same for every language: no lip-sync and no words in the picture, so a new
  language costs a translation, a narration track and captions, not new shots.
- Translations are written, not machine-pasted: each must read naturally aloud and fit its
  shot (the episode check counts words per language, at that language's pace).
- The primary language is made and approved first; others follow once the episode is locked.
