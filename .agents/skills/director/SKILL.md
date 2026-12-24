---
name: director
description: "Run a Storywright show from chat: set up a new show, or make its next episode, trailer or Short one checked stage at a time (story, cast, shots, intake, audio, assemble, publish), on the routes and budget the show sets. Use when the person asks to start a show, make the next episode, or continue one, or asks where an episode stands."
---

# Director

The entry point. It runs the stage skills in order, checks each stage with its tool, and stops
at every gate for the person's approval. SPEC.md is the source; AGENTS.md's rules hold.

## A show's repo

Each show lives in its own repo (private by default), with its media in the show's Drive folder:

```
bible.md          the world, the characters, the narrator, the style line, how to say the names
cast.json         one entry per character: id, name, sheet, look, voice
production.json   the route (api or hand) for each step, the budget per episode, tries and takes
launch.json       the launch phases: languages and platforms, and which phase is live
metrics.csv       views, watch time and subscribers per video, per week
episodes/NN-slug/ episode.md (the script and a stage checklist), episode.json (the plan),
                  cards.md, takes.json, audio/, publish.md
```

## Setting up a show

Ask for the idea, the audience, the target length of an episode, the budget per episode, and
which steps the person will run by hand. Then write `bible.md`, `cast.json` (looks only, no
sheets yet), `production.json` and `launch.json` (phase 1 only to begin), and show them to the
person before any model is used.

## Making an episode

Keep a checklist of the stages at the top of `episode.md` and tick each one as its gate passes.

1. **Story** (skill `story`): script and plan. Gate: `tools/episode.py check`, then the person
   approves the script.
2. **Cast** (skill `cast`), only for characters with no sheet yet. Gate: the person approves
   each sheet.
3. **Budget:** `tools/budget.py production.json episodes/NN-slug/episode.json launch.json`.
   Over budget: show the person the list it prints and let them choose. Never change a route or
   the budget yourself.
4. **Shots** (skill `shots`): stills first, then video, on each step's route. Gate: the person
   approves each still before its video.
5. **Intake** (skill `intake`): every take checked and a pick per shot. Gate: the person
   confirms the picks.
6. **Audio** (skill `audio`): narration in every live language, music, effects. Gate: the
   person listens to the primary language's narration and approves it.
7. **Assemble** (skill `assemble`): the cut, the mix, captions, Shorts. Gate: the person
   approves the master and each Short.
8. **Publish** (skill `publish`): `tools/launch.py check`, then the package. The person posts it.

## Rules

- One stage at a time; never skip a gate, even when a stage looks fine.
- On the hand route, say exactly what to run and what to send back, then wait for the files.
- Say where the episode stands in one line whenever the person returns: the stage, what you
  are waiting for, and the API spend so far against the budget.
- Add what each stage teaches to `LESSONS.md` here, dated, so the next show starts wiser.
