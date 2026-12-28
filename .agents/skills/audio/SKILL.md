---
name: audio
description: "Make an episode's sound: the narration in every language, the music, and an effect on every contact, built as one continuous track under the whole film, so that a new language only needs a new voice track. Use for the voices once the script is approved, and for the sound stage once the cut is."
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

## The sound stage

In an episode made in stages the sound is built once the cut is approved, as one track that runs under all of it. The takes'
own sound is not used at all: every take comes with another one, and the film jumped at every cut. What to build was settled with the
story: `python3 tools/hear.py episodes/NN-slug/episode.json` prints every line, every turn of the music and every key sound, with its time.

- **A bed under everything:** the place itself (wind, water, birds), running on over every cut (`beds` in the plan).
- **The music,** made for the length and the turns of the approved cut. The plan's `music` names the instruments, the mood and the
  pace; its turns come from the beats, and `tools/music.py` puts them in with their times.
- **An effect on every contact,** on the frame where it lands (the shot's `sounds`). The check names any contact nobody hears.
- **An effect for every key sound of a beat.** It says which one it makes (`"for": "a long hiss"`), in the shot's `sounds` or in the
  plan's `beds`, and the check names those that nothing makes. Let somebody who doesn't know what each is say what they hear: a hiss made
  in code was taken for a machine gun.
- **The voices** on top.
- **Check:** `python3 tools/cuts.py FILM.mp4 EPISODE_DIR` finds every cut where the level jumps by 3 dB or more. Carry a sound
  over the cut, or bring the next one in earlier. If a jump is meant (silence after a slam), say why in the shot's `jump`.
- **Approved by:** Harsh, on the film with its sound: `tools/stage.py approve ... sound "Harsh's words" FILM.mp4`.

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

1. Make the timed scripts and captions with `tools/narration.py`. The lines were kept few when the story was written (skill `story`):
   one that doesn't fit is made shorter, never faster.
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
5. **Effects.** Find the frame where a blow lands, and place the effect on it in the plan (the shot's `sounds`: a file, when
   it starts, how loud). They come from a CC0 library, or are made from noise and tones with a few lines of code. (An
   episode made without stages keeps its takes' own ambience, with effects where a shot is silent or a blow needs weight.)
6. **Mix:** narration on top, the music ducked under it, the whole episode near -14 LUFS. The music sits low, for a
   narrator; a film without one sets `music_mix` in the plan. Measure the takes, the effects and the music apart:
   a loud take can bury the music where it matters most.
   `tools/assemble.py` checks it.

## Languages

- The picture is the same for every language: no lip-sync and no words in the picture, so a new
  language costs a translation, a narration track and captions, not new shots.
- Translations are written, not machine-pasted: each must read naturally aloud and fit its
  shot (the episode check counts words per language, at that language's pace).
- The primary language is made and approved first; others follow once the episode is locked. Adding one leaves
  that approval as it is. No gate watches the others, so each is approved by listening to its own film, and
  Harsh's words go into `episode.md`.
