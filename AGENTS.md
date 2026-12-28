# Storywright: how to work here

Read `SPEC.md` before any work. It is the source of truth. Then read `PROGRESS.md` and do only
the next unchecked item.

## Steps and gates

- One step per feature branch. Every step ends with something Harsh can watch or run.
- Stop at the end of each part for Harsh's approval. Do not merge to main without it.
- Log every non-obvious choice in `DECISIONS.md`: append-only, newest at the bottom, dated.
- Update `PROGRESS.md` after every step.

## Rules

1. Tools decide, the agent writes. Timing, word counts, file checks and lengths come from
   `tools/`, never from an agent saying "it fits".
2. State lives in files: `episode.json` is the plan, `takes.json` the picks. Not chat.
3. One change per step, with its own test; every earlier test keeps passing.
4. A new check is shown failing on a broken plan before it is trusted.
5. Record the model and version of every still and take (`model` on each take).
6. No media here. Images, sound and video live in the show's own repo or Drive.
7. Stay general. Nothing in this repo names one show, its characters or its places; a show
   brings its own cast, style line and story. The example in `examples/` is a public-domain fable.
8. Secrets (API keys) only as GitHub secrets or session environment, never in code or chat.
9. Never post or upload anything without Harsh's approval of the exact title, text and video.
10. Two routes for every model step, set in the show's `production.json`: API (you call the
    model, within the budget `tools/budget.py` checks) or hand (you write the cards; the person
    runs them on their subscription and brings the files back). Never switch a step to the API
    route, or raise a budget, without Harsh saying so.
11. No one speaks on screen. Voices come from the audio step, off screen; no lip-sync.
12. (Kept for the craft checks that the staged production builds on. They aren't in this repo yet.)
13. An episode is made in stages, stills first (SPEC.md, "Stages"). Nothing is made ahead of its gate, nothing is paid for before
    the rough cut is approved, an approval is only ever recorded in Harsh's own words, and no picture or clip is made from words alone.

## Skills

Skills live in `.agents/skills/`, one folder each, in the Agent Skills format. Claude Code
reaches them through symlinks in `.claude/skills/`, and as a plugin through `.claude-plugin/`;
`tests/test_skills.py` checks both. Start with the director, which runs the others in order:

- `.agents/skills/director/SKILL.md`: set up a show, or make its next episode, stage by stage
- `.agents/skills/story/SKILL.md`: the script and the checked plan, beat by beat
- `.agents/skills/cast/SKILL.md`: reference sheets for the characters, their faces and poses, in each look a show has
- `.agents/skills/layout/SKILL.md`: the map, everyone's size, every shot in rough, and the continuity sheet
- `.agents/skills/roughcut/SKILL.md`: the layout as a moving film, for free, and the yes that lets the first picture be paid for
- `.agents/skills/keyframes/SKILL.md`: the start and end still of every shot, by hand or by API
- `.agents/skills/shots/SKILL.md`: the motion between approved stills, by hand or by API
- `.agents/skills/intake/SKILL.md`: check what came back and pick the takes
- `.agents/skills/audio/SKILL.md`: narration per language, music, effects, and one continuous sound for the film
- `.agents/skills/assemble/SKILL.md`: the animatic, the cut, captions, Shorts and a game's files
- `.agents/skills/publish/SKILL.md`: the package per platform and language, and the metrics

Each SKILL.md says what goes in, what comes out, which tool checks it, and what Harsh approves.
`LESSONS.md` holds what has been learnt making real shots; read it before writing prompts.
