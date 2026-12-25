# Storywright spec

## What it is

A gated process that takes a story idea to a published animated video, with an agent doing the
writing, planning, checking and editing, and image and video models doing the picture. A show
can run alongside a game made with Ludwright and share its cast, so the videos build an audience
for the game.

The whole production runs from chat. The agent plans, writes, checks and edits; each model step
(reference sheets, stills, shots, narration, music) runs on one of two routes, chosen per show
and per episode by budget (below). Nothing needs a studio, a timeline editor or a team.

## Who it is for

Anyone making a story series with AI video who wants the same characters, voice and look from
episode to episode, on a small budget. The first show is a story series for a game made with Ludwright; it
lives in its own private repo.

## The pipeline

```
idea → story (episode.json) → cast (reference sheets) → shots (stills + video prompts)
     → Flow, by hand → intake (takes checked, picks made)
     → audio (narration per language, music, effects) → assemble (the cut, the mix)
     → publish (YouTube episode + Shorts, with a sound track per language)
```

Every arrow is a file. `episode.json` is the plan for one episode: its shots, their length,
their prompts, their narration and who appears in each. `takes.json` records every take that came
back from Flow, its model and version, and which one was picked.

## How it stays cheap

- Quality bar: the same faces and voice in every shot, and a clear story. Not studio polish.
- Plan in text first; a shot only gets made once its still is approved.
- Try at low resolution (360p or 720p), make finals at 1080p, and only for shots in the cut.
- Narration is a separate track, never the video model's voice, so it never changes.
- Every language shares the same picture. No lip-sync and no words in the picture, so a new
  language is a translation, a narration track and captions: a few pence, not new shots.
- 2 to 3 takes per shot at most. If a shot fails twice, rewrite the shot, not the prompt.

## Two routes, chosen by budget

Every model step runs one of two ways, and the files are the same either way:

- **API route:** the agent calls the model itself (Gemini API: image, video, speech and music
  models) and pays per use. Fast and hands-off; it costs money.
- **Hand route:** the agent writes prompt cards; the person runs them on their own subscription
  (Flow, the Gemini app, AI Studio) and brings the files back in chat or the show's Drive folder,
  named as the cards say. No extra money; it costs the person's time.

A show's `production.json` sets the route for each step (cast, stills, shots, narration, music),
its budget per episode, and how many tries and takes to allow. `tools/budget.py` turns that and
the episode plan into a cost per step: money for API steps, the number of generations to run
for hand steps, and what each hand step would cost by API. Over budget, it lists the API steps
most costly first, so it is plain which to move to the hand route. Prices live in `prices.json`,
dated and sourced, and are refreshed before a budget decision rests on them.

A step can change route between episodes, or for one batch, by changing one word; the cards,
plans, checks and file names stay the same.

## Parts and their gates

Each part has "done when" criteria. "Looks fine" does not move it forward.

### Part 0: kickoff
- Repo, licence, CI running `python3 -m unittest`.
- `tools/episode.py check` validates an episode plan; `tools/cards.py` turns it into prompt cards
  for the hand route; `tools/budget.py` estimates an episode's cost on the chosen routes.
- A test keeps media out of this repo, and `tests/test_skills.py` checks every skill loads (the
  Agent Skills format, quoted descriptions) and is reachable from Claude Code and the plugin.
- The director skill runs a show from chat and sets out a show's repo (its bible, cast,
  production and launch files, and an episodes folder).
- **Done when:** CI is green, and each planted fault in `tests/test_episode.py` fails the check with
  its own message.

### Part 1: story
- Skill `story`: from an idea and a target length to `episode.md` (the script, for reading) and
  `episode.json` (the plan, for tools).
- Shots are 8 s or less; narration fits its shot (2.5 words a second at most); the total is
  within 10% of the target.
- A plan with a fight or a chase names it (`fight`: the threat, the first and the last shot). The threat is there
  from the first shot, and in every shot after it: itself, or something of it, such as its shadow.
- **Done when:** a first episode of a real show passes the check and Harsh approves its script.

### Part 2: cast
- Skill `cast`: one reference sheet per character (front, three-quarter, side, back) in the
  show's style, made in Nano Banana with the style line and a style reference attached.
- `cast.json` lists each character, their sheet, a one-line look description and their voice.
- A show can have a second look beside its first: a game's flat 2D art and a 3D film look, say. The second
  look has entries and sheets of its own, made from the first look's sheets. An entry can carry its own words
  and pictures (`sheet_prompt`, `sheet_refs`), and a place that shots must match can have a sheet too.
- By hand, `tools/cards.py --sheets` writes a card for every sheet the episode still needs.
- **Done when:** Harsh approves every sheet the first episode needs, and the check finds every
  cast member a shot names.

### Part 3: shots (hand route first)
- Skill `shots`: a start still per shot, then the video prompt. Prompt cards (`tools/cards.py`)
  say for each shot what to attach, what to paste, the settings, and the file name to save the
  download as.
- Skill `intake`: takes come back named by shot (`s03_take2.mp4`); a tool checks each one's
  length, frame rate and size against the plan, and makes a contact sheet to pick from.
- **Done when:** every shot of the first episode has a picked take, recorded in `takes.json`
  with its model and version.

### Part 3b: audio
- Skill `audio`: narration per language (a text-to-speech model with the show's chosen voice,
  or a person reading), a music-and-effects track shared by all languages, and a mix per
  language. `tools/narration.py` writes each language's timed script and captions;
  `tools/voices.py` records the lines and `tools/music.py` the music, on the API route.
- **Done when:** the first episode has a narration track in its primary language that Harsh has
  listened to and approved, with every line ending inside its shot.

### Part 4: assemble
- Skill `assemble`: ffmpeg cut from `episode.json` and `takes.json`: trims, the transitions the
  plan asks for (dissolve, page turn, dip to black), scene sound that overlaps at every cut, the
  narration track, a music bed ducked under the voice, captions from the narration, a 16:9 master
  and a 9:16 crop for Shorts.
- For a film that plays inside a game (`tools/gamefiles.py`): the picture with its effects and no narration,
  as the Ogg Theora video Godot plays, and each language's narration and captions as files of their own. The
  picture and one narration, started together, are the master.
- Checks (in `tools/assemble.py`): length within 5% of the plan, loudness near -14 LUFS, no black or
  frozen stretch longer than half a second, no gap in the scene's sound at a cut and sound to the end,
  every line inside its shot and saying the plan's words, and a file that phones and browsers play.
- **Done when:** the first episode's master and two Shorts pass the checks and Harsh approves them.

### Part 5: publish
- Skill `publish`: title, description, thumbnail, tags, the audience setting (made for kids or
  not), the platform's label for AI-made content, and an end screen to the game's store page.
- Languages: on YouTube, one video with an audio track, captions, title and description per
  language, rather than a channel per language. Where a platform takes one language per upload
  (Bilibili), one upload per language, each with its own mix.
- A log of views, watch time and subscribers per video, so the next episode learns from the last.
- **Done when:** Harsh has posted the first episode himself from the prepared package, and the
  log has its first week.

### Part 5b: a phased launch in many languages
The audience is the world, added in phases so each one is done well before the next. A show's
`launch.json` lists its phases; `tools/launch.py check` says whether an episode carries every
language that is live, and `tools/launch.py uploads` says what goes to which platform.

| Phase | Languages | Platforms | Why this order |
| --- | --- | --- | --- |
| 1 Launch | English (primary), Hindi | YouTube | The show's own audience, and the world's most used language |
| 2 World | Spanish, Portuguese (Brazil), Indonesian | YouTube | Very large YouTube audiences; extra tracks on the same videos |
| 3 China | Simplified Chinese | Bilibili, and a YouTube track | YouTube is blocked in mainland China; Bilibili is its home of animation and games, and Chinese is the second language of Steam, where the game sells |
| 4 India | Tamil, Telugu, Bengali, Marathi | YouTube | Regional audiences with less crowded kids' content |
| 5 Next | chosen from the log (candidates: Russian, Japanese, Korean, German, French, Arabic) | by language | Where watch time and the game's wishlists point |

- A phase moves on when three episodes are out in every language of the phase, the log has four
  weeks of watch time per language, and Harsh approves. Earlier phases stay live: every new
  episode goes out in all their languages.
- Each language gets a native-speaker check of its translation and narration before it goes out.
- China has rules of its own (the publish skill has them): AI-made content must carry the
  platform's AI label, and religious content from overseas is restricted, so the China cut
  presents the story as myth and adventure, with no worship, prayer or ritual on screen.
- **Done when:** phase 1 is live for three episodes, and the log shows watch time per language.
  Each later phase is its own step in PROGRESS.md, with the same gate.

### Part 6: the API route
- The API route for each step: the card's prompt becomes a request, and the response is saved
  under the same file name a hand-route download would have. A monthly spend limit is set at the
  provider first, and the key lives only in the session environment or as a GitHub secret.
- Every API call records its model, version and cost in `takes.json`, and `tools/budget.py`
  compares the real spend with its estimate.
- Steps can move to the API route one at a time, as each is built; the others stay by hand.
- **Done when:** one episode has every step run through the API route, passing intake, with the
  real cost within 20% of the estimate.

## Out of scope for now

Lip-sync and on-screen dialogue (every voice is off screen: the narrator, or a character heard
but not seen speaking), 3D models and rendering (a 3D look is fine: it comes from the same image and video
models), live action, and any automatic posting.
