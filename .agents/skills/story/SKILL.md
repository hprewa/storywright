---
name: story
description: "Write one episode of a show, from an idea and a target length to a script (episode.md) and a checked plan (episode.json) with every beat: who is where, facing what, holding what, showing which face, and what we hear. Use when starting an episode, trailer or Short."
---

# Story

**In:** the show's bible (who the characters are, the world, the narrator, the style line), the
idea for this episode, and its target length.
**Out:** `episode.md` (the script, for Harsh to read) and `episode.json` (the plan, for tools),
in the show's repo under `episodes/NN-slug/`.
**Checked by:** `python3 tools/episode.py check episodes/NN-slug/episode.json`.
**Approved by:** Harsh, on the script and its beats: the first gate (`tools/stage.py`).

## Steps

1. Write the story as 5 to 7 beats first: the hook, the problem, two or three turns, the end, and
   what pulls the viewer to the next episode (or the game).
2. Break each beat into shots of 8 seconds or less. One idea per shot; cut on action. **Vary their lengths:** cuts at an even beat
   look machine-made. Let an arrival or a clash run for five seconds, and keep the blows short (the check finds an even beat). A
   long shot can name the moments on its way (`"beats": ["b1", "b2", "b3"]`), and its camera can move (`"camera": ["wide",
   "closer"]`). In a fight or a chase, keep to "Story across the cuts" in `LESSONS.md`, and name the `fight` in the plan (the header
   of `tools/episode.py`), so that the check finds any shot the threat is missing from.
3. **Write the beats down** (`beats` in the plan; the header of `tools/beats.py` says how). A beat is a moment a picture must
   show. For each one: where everyone is, which way they face, their pose and the face they make, what they hold and where, who
   is out of sight and where they went, who touches whom, the light, and the state of things (a door, smoke in the air). **What has
   happened to somebody goes there too, under their own id:** `"state": {"hero": "dust on his back, breathing hard"}`. It stays on
   them, through every cut, until a beat says something else, or "none". Then say for each shot which beat it starts and ends on.
   Write every beat's sentence so that it stands on its own, with names: it goes into the requests, and a model doesn't know who "he"
   is. Where a close view has only a part of the beat in it, the shot says what that picture shows (`shows`). A shot starts on the
   beat the last one ended on, unless something covers the change. Read the beats alone, in order: the whole story has to be there.
   Say too what everyone does from one beat to the next (`does`), and what a camera that moves answers (`reacts_to`): the rough cut
   shows it, and the takes are asked for it.
4. **Say what we hear in every beat** (`hear`; the header of `tools/hear.py`): its line, if it has one, what the music does, and one to
   three key sounds, such as "a long hiss" or "the jaws slam shut". A beat where nothing at all is heard says why (`silence`). Then
   `python3 tools/hear.py PATH/episode.json` tells all of it in order, with its times. Read that with your eyes off the pictures: the
   story has to come through.
5. **Few words.** Every line is recorded again in every language, so write one only for what no picture and no sound can tell: a name,
   a secret, time that has passed. At most 12 words in a line and 30 for each minute of film (the check counts), and 2.5 a
   second, read slowly. Write them last, and leave most beats without one.
6. Fill `episode.json`: for each shot its picture, cast, beats, camera and narration, and
   how it comes in when that isn't a straight cut (`"transition"`; the header of `tools/episode.py`).
   Titles and cards are `"made_in": "edit"`. The prompts are written from the beats, later.
7. If the episode goes out in more than one language, list them in `languages` (primary first)
   and write narration as a map of language to line. Write the primary language first;
   translate once the script is approved, so each line reads naturally and still fits its shot.
8. Name the picture that will stand for the episode where viewers choose it (`thumbnail`), so that it is made for the job. It
   needs the hero's face, big, and what the hero is up against. If no shot shows both, make it a still of its own, with a camera
   and poses of its own (the header of `tools/beats.py`).
9. Run the check and fix every line it prints. Begin the stages (`tools/stage.py start`), give Harsh the script with what we hear in
   it, and record the answer with `tools/stage.py approve ... beats "Harsh's words"`.

## Rules

- The first 5 seconds must hook: a strong picture or a question, never a slow title.
- Keep to the show's bible. If a story needs something new (a character, a place), add it to the
  bible first and say so to Harsh. Where a brief and the bible differ, such as on who may die, settle it before the
  beats go out, and ask about it by name.
- Stories drawn from tradition or scripture stay respectful and close to the source; when
  tellings differ, say which one this follows.
- **Everyone reacts to what is happening.** In a beat where someone is in danger, nobody smiles, stands idle or looks away. The
  check finds the smile (say `why`, if it is meant). For the rest, read every beat and ask what each of them is doing about it.
- **In a fight, every beat says what the opponent does as well as the hero.** It advances when it is winning, strains when it is losing,
  and reacts when it is hit. A boss that only stands and fires reads as a machine.
- **A fight goes to and fro, like a real one.** Each side has the upper hand twice at least, and the beats say from when on (`ahead`): the
  check counts. Give it half of the film or more. They size each other up, fake and miss; they grab, shove, fall, and need a moment to get up;
  someone heavy can't stop at once; nobody is caught by the same trick twice; they tire and breathe hard, and the dust stays on them. Write all
  that down in the beat it happens in (`state`, under their id). Said only in the beat's sentence, it is gone after the next cut.
  Look up how the real animal attacks and what it does just before, and let the opponent fight like that. The end comes from a slip or an
  opening. A fight that goes one way says why (`one_way`, beside its `threat`).
- **A fight is cut fast, and filmed in exchanges.** An exchange runs from one blow to the next, and whoever takes the blow reacts in
  between. It is one shot and one take, since no take costs less than three seconds, and the edit cuts it into short pieces (`cuts`; the
  header of `tools/beats.py`): wide on the blow, close on the face that takes it, wide again on the answer. Cut within a second after every
  blow, let no three pieces in a row be equally long, and hold a calm moment for three seconds or more: the two of them circling, or the
  breath before the last blow. The check counts all of that. A fight that is meant to be slow says why (`slow`, beside its `threat`).
- **Light is drawn by the edit, not filmed.** A beam, a glow, a flash or an impact frame is an effect of its beat (`effects`; the headers of
  `tools/layout.py` and `tools/beats.py`), and the beat says in `filmed` what the camera sees without it: "He holds up his staff, and
  braces himself." The rough cut shows the light, nobody asks a model for it, and it looks the same in every shot. The check finds a beam
  or a glow without its `filmed`, and any light that would still be asked for in words.
- **Do it the way the real animal does,** or the real person. A heron grips its fish, lifts it, flicks it up and swallows it: four
  pictures. A beak that just shuts round someone looks fake.
- **A move no model can do** (a somersault, a flip, a tumble, two who grapple) is either acted out by a person for the
  model to copy (`move`), or split, so that a cut or a flash hides its middle (`split`). The check finds the words.
- Say what each shot shows, plainly. The prompts describe pictures, not feelings ("he grins", not
  "he feels happy").
- No one speaks on screen (no lip-sync). The narrator tells the story; a character's line is
  heard off screen: say `"by"` in the beat and `"speaker"` on the shot, and frame them from behind, far away, or out of
  the shot while it plays. The rough cut's checks find a face that speaks.
