# Progress

## Part 0: kickoff
- [x] 0.1 Spec, rules, skills and lessons written (kickoff pack, 2026-12-24)
- [x] 0.2 `tools/episode.py check` and `tools/cards.py`, with tests and planted faults
- [x] 0.2b `tools/budget.py` and `prices.json`: cost per step on the chosen routes
- [x] 0.2c Director skill, skill symlinks, plugin manifests and `tests/test_skills.py`
- [x] 0.3 Repo created (private), CI green on main (2026-12-24)
- [x] 0.4 Harsh approves Part 0 (2026-12-24)

## Staged production (CR-01): stills first, then motion

Built on the branch `cr-01-staged-production`; everything here waits for Harsh.

- [ ] S.1 The stages and their gates: `tools/stage.py`, and paid tools that refuse to run ahead of one. Built and tested
- [ ] S.2 Beats in the plan, checked across every cut (`tools/beats.py`), and cuts that don't come at an even beat. Built and
      tested
- [ ] S.3 The layout: skill, `tools/layout.py`, the map, the lineup, the rough frames and the pack. Built and tested. Harsh
      reviewed the first pack (2026-12-26); what the review needed is in: light from the place's own sun, cameras that move, long
      shots with moments on the way, and checks for what seems to touch, what a pose holds and who is named. Harsh found order,
      places and sizes right in the second pack (2026-12-26), and two pictures of a grip and the thumbnail not yet. What that needed
      is in too: a thumbnail that is a still of its own, a sun per camera, whole pictures against the light, people held by a point of
      a pose, shadows with a shape, and light that falls instead of a line round everyone. The third pack came back for the upright cut
      and the ending (2026-12-26). In now: a check of the upright cut on the layout, the stills and the takes, every picture shown cut
      that way, a light of its own for a camera, no jump of light at a cut, and poses with a sheet of their own. The fourth pack is
      approved but for one picture (2026-12-26), and an approval can now say so (`--open`)
- [x] S.3b The rough cut, before anything is paid for: skill, `tools/roughcut.py`, `tools/moves.py`, stand-ins for whoever has no sheet
      yet (`tools/standins.py`), and a page with four plain questions. Built and tested, and tried on the layout of a finished episode;
      merged by Harsh (2026-12-28)
- [x] S.3c What we hear, in every beat: `tools/hear.py`. The lines are few and short, the shots, the rough cut and the music's request follow
      the beats, nobody speaks while we see their face, and every key sound needs its effect in the sound stage. Built and tested; merged by
      Harsh (2026-12-28)
- [x] S.3d Fights that are cut fast: an exchange is one take, and the edit cuts it into short pieces (`cuts`), in the rough cut, the animatic and
      the film alike. The approval of the beats asks for the rhythm. Built and tested, and tried on one take of a finished fight; merged by
      Harsh (2026-12-28)
- [x] S.3e Fights that go to and fro, as real ones do: the beats say who is ahead, the approval of the beats asks that each side is, twice at
      least, and the page of the rough cut shows it, shot by shot. Built and tested; merged by Harsh (2026-12-28)
- [x] S.3f A limit of its own for an episode (`budgets` in production.json), at which every tool that pays for something stops. Built and tested;
      merged by Harsh (2026-12-28)
- [x] S.3g What the first episode with a long fight needed for its layout and rough cut: palms, names for spots given in numbers, poses that change just
      before a blow and not half-way, things in the cast that have no face, captions that hide nobody, and pages that can still be read: a map for
      every few shots, both heroes in the table of the fight, one list of questions. Built and tested; merged by Harsh (2026-12-28)
- [ ] S.3h Episodes that share their characters and are made at the same time: the approval of a layout holds only the faces that its own beats show,
      and an episode can have a `cast.json` of its own for what is so in it alone (a face of the same name, the colour that finds somebody in
      its places). Built and tested, and tried on a copy of a show in which two such episodes were joined (2026-12-30); waiting for Harsh
- [ ] S.4 The keyframes: skill, `tools/keyframes.py`, the board. Built and tested. A real episode's stills are made (2026-12-26),
      each as an edit of its rough frame, but for three that wait for the approval of one picture. What that needed is in too: requests
      that say what stays before what changes, and a size check that looks at outlines where the light changes the colours
- [ ] S.5 The animatic: `tools/animatic.py`. Built and tested, and tried on a real episode's rough frames
- [ ] S.6 Motion: the shots skill rewritten, takes filmed between two stills, `tools/scale.py` and `tools/takes.py`. Built and
      tested, and tried on the takes of the test that Harsh turned down; no staged take filmed yet
- [ ] S.6b Light that is drawn in code over a take: beams, glows, flashes and impact frames (`tools/effects.py`). Tried on one shot of a finished
      fight, and Harsh made it the rule (2026-12-28). In now: a beat says what is `filmed` without its light, the rough cut shows the light, stills and
      takes are asked for without it and refused if they aren't, `tools/light.py` drafts it for each picked take from the plan and draws it, and
      the edit stops where some is missing. Built and tested, and tried on a take of that fight; no shot filmed without its light yet.
      Mended (2026-12-30): it stopped with an error at a light that begins exactly half-way between two beats, or in the beat of a blow
- [ ] S.6c Sizes and state in the takes, from Harsh's review of the first staged fight that was filmed (2026-12-29): `tools/scale.py takes` measures every
      piece of every take and flags two who touch and drift apart in size, what has happened to somebody (dust, damage, tiredness) stands in the
      beats and goes into the requests, and the still board and the new page of the takes (`tools/board.py motion`) list it beside every
      picture. Three lessons with their rules. Built and tested, and run on the small takes of that fight; waiting for Harsh
- [ ] S.7 Edit and sound: `tools/cuts.py`, the flash, one bed under every cut. Built and tested, and tried on three real films. New: a
      look that turns the light of a shot (`tools/grade.py`, 2026-12-26), asked for in the review of the fourth layout pack
- [ ] S.7b The edit may show an earlier take in the place of a shot (`picks.instead`), for when the person likes the older one better: as long
      as what it replaces, with their words as the reason, and with the plan and the approvals before it unchanged. Built and tested, and used
      once on a real fight (2026-12-31); waiting for Harsh
- [ ] S.8 Failed checks are logged, and what keeps coming back is named: `tools/fingerprints.py`. Built and tested
- [ ] S.9 The craft checks (rule 12), the retell test and the reference profile: waiting for the file from Harsh
- [x] S.10 A first film made through all nine stages, approved by Harsh: a fight of 35 seconds (2026-12-31). It is part of a longer video,
      whose other shots have begun at the first stage

## Part 1: story
- [x] 1.1 Story skill used on a first episode of a real show (2026-12-24; script waits for approval)
- [x] 1.2 Script approved by Harsh; plan passes the check (2026-12-24)
- [ ] 1.3 The story across the cuts: the five checks from Harsh's review of a first fight test, in `LESSONS.md` and
      the story and assemble skills, and one of them in `tools/episode.py check` (`fight`). Built and tested;
      waiting for Harsh

## Part 2: cast
- [x] 2.1 `cast.json` and a sheet per character the episode needs
- [x] 2.2 Sheets approved by Harsh (2026-12-24)
- [x] 2.3 A second look: sheets with their own words and pictures, and `tools/cards.py --sheets` for the hand
      route (the first eight sheets made with it approved by Harsh, 2026-12-25)

## Part 3: shots
- [x] 3.1 Start stills approved (2026-12-24)
- [ ] 3.2 Intake tool: checks takes (`tools/takes.py`) and shows them on one page beside their stills (`tools/board.py motion`). Built for staged
      episodes, and tested; waiting for Harsh
- [x] 3.3 Every shot has a picked take in `takes.json` (2026-12-24)
- [ ] 3.4 Holding a character and a movement: an exact last frame, sheets and a person's filmed move go with a shot
      (`tools/shots.py`), cards for the moves (`tools/cards.py --moves`), and one change at a time to a still or a take
      (`fix`). Built and tested; waiting for Harsh

## Part 3b: audio
- [x] 3b.1 `tools/narration.py`: timed script and captions per language (kickoff pack)
- [x] 3b.2 The narrator's voice chosen per language, in the show's `cast.json` (English; 2026-12-24)
- [x] 3b.3 Primary-language narration approved, in the finished cut; music and effects track made, as part of
      the game files (2026-12-25)
- [x] 3b.4 A second language in the same cut: Hindi recorded for the first episode, with directions of its own
      where a line needs them (approved by Harsh, 2026-12-25)

## Part 4: assemble
- [x] 4.1 `tools/assemble.py`: the 16:9 master, and a marked draft before every shot is filmed (2026-12-24)
- [ ] 4.1b 9:16 crop for Shorts, with captions
- [ ] 4.1b2 A film made upright (9:16) from the start: the layout, the rough cut and the animatic, with their checks and pages, are built and
      tested (2026-12-31), and the edit joins films of that size, with a computer's voice for lines not recorded yet; still to
      do: `scale.py` takes a thing in the hero's colour for the hero in shots without him, `takes.py` looks for the head of whoever hangs
      upside down at their top, and the light (`effects.py`)
- [x] 4.1b3 A finished film, or a stretch of it, as a shot of the edit, and a picture on a card (2026-12-31)
- [x] 4.1c Softer cuts: dissolves, page turns and dips set in the plan, and scene sound that carries over
      every cut; a gap in it is now a fault, and so is a file phones can't play (2026-12-25)
- [ ] 4.1d Sound effects on their frames, and how the music sits, set in the plan. Built and tested; waiting for Harsh
- [x] 4.2 Length, loudness, black-frame and frozen-picture checks, each shown failing (2026-12-24)
- [ ] 4.3 Episode and two Shorts approved (the first episode's cut is, 2026-12-25; it opens a game, so it has
      no Shorts)
- [ ] 4.4 Speech check: a recogniser hears every word of the finished mix (by hand on the first episode)
- [x] 4.5 A game's files (`tools/gamefiles.py`): the picture with effects and no narration as .ogv, one
      full-length narration (.ogg) and captions (.srt) per language; played in Godot 4.8 (2026-12-25)

## Part 5: publish
- [ ] 5.1 Publish package and checklist
- [ ] 5.2 First episode posted by Harsh; first week logged

## Part 5b: phased launch in many languages
- [x] 5b.0 `tools/launch.py`: checks a show's phases and an episode against them (kickoff pack)
- [ ] 5b.1 Phase 1, Launch (English, Hindi; YouTube): three episodes out, four weeks logged
- [ ] 5b.2 Phase 2, World (Spanish, Portuguese, Indonesian; YouTube tracks)
- [ ] 5b.3 Phase 3, China (Simplified Chinese; Bilibili account, AI label, China cut checked)
- [ ] 5b.4 Phase 4, India (Tamil, Telugu, Bengali, Marathi; YouTube tracks)
- [ ] 5b.5 Phase 5 languages chosen from the log

## Part 6: API route
- [ ] 6.1 Spend limit set at the provider; key in the session environment only
- [x] 6.2 API route for narration (`tools/voices.py`), costs recorded in `takes.json` (2026-12-24)
- [x] 6.3a `tools/images.py`: sheets and stills by API, within the budget (2026-12-24)
- [x] 6.3b `tools/shots.py`: shots by API, from approved stills only (2026-12-24)
- [x] 6.3c API route for music (`tools/music.py`) (2026-12-24)
- [ ] 6.4 One episode fully by API; real cost within 20% of the estimate
