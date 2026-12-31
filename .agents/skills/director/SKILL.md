---
name: director
description: "Run a Storywright show from chat: set up a new show, or make its next episode, trailer or Short one checked stage at a time (beats, layout, rough cut, keyframes, animatic, motion, edit, sound, final review, publishing), on the routes and budget the show sets. Use when the person asks to start a show, make the next episode, or continue one, or asks where an episode stands."
---

# Director

The entry point. It runs the stage skills in order, checks each stage with its tool, and stops
at every gate for the person's approval. SPEC.md ("Stages") is the source; AGENTS.md's rules hold.

## A show's repo

Each show lives in its own repo (private by default), with its media in the show's Drive folder:

```
bible.md          the world, the characters, the narrator, the style line, how to say the names
cast.json         one entry per character: id, name, sheet, look, voice
production.json   the route (api or hand) for each step, the budget per episode, a limit of its own for one that has another
                  (`budgets`), tries and takes, and the stage each episode is at, with every approval
launch.json       the launch phases: languages and platforms, and which phase is live
metrics.csv       views, watch time and subscribers per video, per week
episodes/NN-slug/ episode.md (the script), episode.json (the plan and its beats), layout.json and layout/ (the rough
                  frames), stills/, takes/, audio/, takes.json (every call and every pick), fingerprints.jsonl (every
                  check that failed), publish.md; a cast.json only if somebody is different in this one (skill `cast`)
```

## Setting up a show

Ask for the idea, the audience, the target length of an episode, the budget per episode, and
which steps the person will run by hand. Then write `bible.md`, `cast.json` (looks only, no
sheets yet), `production.json` and `launch.json` (phase 1 only to begin), and show them to the
person before any model is used.

## Making an episode

First a rough cut that costs nothing, then stills, then motion. Every stage ends at a gate: its checks pass, then the person approves. `tools/stage.py` keeps the
order and the approvals, and the tools that spend money refuse to run ahead of it.

| Stage | Skill | What the person approves |
| --- | --- | --- |
| beats | `story` | the script, who is where, holding and showing what, and what we hear, at every beat |
| layout | `layout` | the layout pack: the map, the sizes, every shot in rough |
| roughcut | `roughcut` | the whole episode as a rough moving film, at its true length. This yes lets the first picture be paid for |
| keyframes | `cast` for a new sheet, face or pose; `keyframes` | the board: the start and end still of every shot, in order |
| animatic | `assemble` | the stills in time with temporary sound, watched at full speed |
| motion | `shots`, `intake` | the picked takes |
| edit | `assemble` | the cut |
| sound | `audio` | the cut with its music, effects and voices |
| final | `assemble` | the finished film, against the pass bar of its brief |

Then `publish`: `tools/launch.py check`, and the package. The person posts it.

Two episodes can be made at the same time, on branches of their own. New characters, faces and measuring colours go into the show's
`cast.json`; if both branches need the same name for something else, one of them moves its own into its episode's folder before they are
joined. After joining, `tools/stage.py show` for every episode says whether all approvals still hold.

At every stage:

1. `python3 tools/stage.py show SHOW_DIR EPISODE_DIR` says where the episode is. Once the plan has beats, `start` begins it.
2. Do the stage's work with its skill. Before the first paid picture, and again before the first take, run `tools/budget.py`. Over
   budget: show the person the list it prints and let them choose. Never change a route or the budget yourself. If they name a limit for one
   episode, it goes under `budgets` in `production.json`, by the episode's folder, and every tool that pays for something stops there.
3. `tools/stage.py check SHOW_DIR EPISODE_DIR [FILE]` runs the stage's checks and logs what fails. Fix the cause, not the line.
4. Send the person what the stage made, on one page or as one film, with what the checks couldn't judge, and wait.
5. `tools/stage.py approve SHOW_DIR EPISODE_DIR STAGE "their words" [FILE]` records the approval. Only ever their own words. If
   they want changes, make them and send it again. "Yes to all but one picture" goes in with `--open=PICTURE`: go on with the
   others, and send that one again by itself.
6. Something approved has to change after all: `tools/stage.py back`, with the reason. The later approvals go with it.
7. `tools/fingerprints.py SHOW_DIR` lists the checks that keep failing. Three times is a lesson, and a check a stage earlier.

## Keep the show's look

An episode of a show that already exists uses the look in `bible.md` and the sheets the show already has. If anything points to
another look (a prompt, a reference clip, a look test), stop before the first paid picture and ask plainly: **the same look, or
a new one?** Put the look test beside a frame of the last episode, and say what a new look would redo (sheets, places, stills) and
roughly what that costs. A yes to a look test shown alone is no answer to this question.

## Rules

- One stage at a time; never skip a gate, even when a stage looks fine.
- On the hand route, say exactly what to run and what to send back, then wait for the files.
- Say where the episode stands in one line whenever the person returns: the stage, what you
  are waiting for, and the API spend so far against the budget. Add the paid tries per kept still
  (`stage.py show` prints them); well over one each means mending in code was skipped.
- What you show for approval has two lists: what breaks the story or the look, which gets another try, and
  "you may notice", which holds every other fault. Nothing on the second list is made again unless they ask.
- Add what each stage teaches to `LESSONS.md` here, dated, so the next show starts wiser.
