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
idea → beats (the script and the plan) → layout (the map, the sizes, every shot in rough)
     → rough cut (all of it moving, drawn in code: the last stage that is free) → keyframes (start and end stills)
     → animatic (the stills in time) → motion (takes between the stills) → edit (the cut) → sound → final review
     → publish (YouTube episode + Shorts, with a sound track per language)
```

Every arrow is a file, and a gate ("Stages", below). `episode.json` is the plan for one episode: its beats, its shots, their
length, their narration and who appears in each. `layout.json` says where everyone is and how big. `takes.json` records every
still and take that came back, its model and version, and which one was picked. `production.json` keeps every approval.

## Stages

A shot made in one step, from words and a character sheet, leaves the model to decide where everyone is, how big they are, and
how the shot ends. It decides afresh each time, so people change size, vanish and swap places between shots, however good each
shot is. So an episode is settled in stills first, and moved afterwards. And before the first still is paid for, all of it is played
as a rough film that is drawn in code: what is too long, who has nothing to do and what is shown twice can be seen there for nothing.

Every stage ends at a gate: its automatic checks pass, then Harsh approves. `tools/stage.py` keeps the order, runs the checks,
and records each approval with its date, Harsh's own words, and a seal of what was approved. If that changes later, the approval no
longer holds. The lines and voices of the first language are sealed, not those that follow in others, and of a character's faces those
that the episode shows, not those that other episodes add. The tools that spend money
refuse to run ahead of a gate. The beats, the layout and the rough cut can also be approved but for one picture: the stills of the
others are made meanwhile, and that one, with whatever shows the same moment, waits for its own approval.

| Stage | What is made | Checked by | Approved on |
| --- | --- | --- | --- |
| 1. beats | the script, and in the plan every moment a picture must show: who is where, facing what, in which pose, with which face, holding what; who is out of sight and where; the light; the state of things, and what has happened to everyone (dust, damage, tiredness); and what we hear: the line, if there is one, the music and the key sounds | `tools/episode.py check` (`tools/beats.py`, `tools/hear.py`) | the script |
| 2. layout | the place in metres (a map from above, the cameras, everyone's height), a cut-out or a stand-in for every pose, a rough frame for the start and end of every shot, to scale and lit from the place's own sun, the continuity sheet | `tools/layout.py check` | the layout pack (`tools/board.py layout`) |
| 3. roughcut | the whole episode moving, in code: the layout's cut-outs go through every shot's moves over the place, the camera makes its own, every shot has its true length and its join, short captions say what can't be drawn or heard yet, and a temporary voice says the lines (`tools/roughcut.py`) | `tools/moves.py`, and that the film shows the plan as it is now | the film, with a few plain questions beside it (`tools/board.py roughcut`) |
| 4. keyframes | a sheet for every new face and pose, a painted start still for every shot, an end still wherever the ending matters, and the thumbnail if it is a still of its own, made from the rough frames and the sheets (`tools/keyframes.py`) | `tools/scale.py stills`, `tools/takes.py stills` | the board (`tools/board.py keyframes`) |
| 5. animatic | the stills in time, with temporary voice, music and effects | `tools/animatic.py` | the film, watched at full speed |
| 6. motion | two to four takes of every shot, from its start still to its end still, without the light that the edit draws; and that light, laid over the picked ones (`tools/light.py`) | `tools/takes.py`, `tools/scale.py takes` | the picks, joined, beside their stills (`tools/board.py motion`) |
| 7. edit | the cut: on the move, without the settling frames, a flash over what no model can move, the light of the plan over its takes, a look on a shot whose light turns (`tools/grade.py`), and an earlier take in the place of a shot, if the person likes that one better (`picks.instead`, `tools/assemble.py`) | `tools/cuts.py`, `tools/light.py` | the cut |
| 8. sound | one continuous track: a bed, the music, an effect on every contact and for every key sound, the voices | `tools/cuts.py`, `tools/assemble.py` | the cut with its sound |
| 9. final | the finished film, held against the pass bar of its brief | all of the above, on the finished file | the film |

- **Nothing is paid for before the rough cut is approved:** no sheet, no still, no take and no voice, by API or by hand. Until then
  whoever has no sheet, and any place without a picture, is drawn in plain shapes (`tools/standins.py`). What is painted afterwards goes
  into the layout without a new approval, as long as nobody moves, and the layout's checks run again with it before the first still. The
  stills and the takes follow the rough cut: a still is painted over a rough frame that it went through, and a take is asked for the moves
  that it showed.
- **What we hear is planned with the beats,** not added at the end: every beat says its line, what the music does and its key sounds, and
  something new is heard in each. Words are few, since each is recorded again in every language: at most 12 in a line, and 30 for each
  minute. No lips move in a take, so a line comes from the narrator, or from somebody whose face we don't see while it is said.
- **Light is drawn, not filmed.** Beams, glows, flashes and impact frames are effects of a beat. The rough cut shows them, every still and take is
  asked for without them, and code lays them over the picked takes (`tools/light.py`, `tools/effects.py`): for nothing, at the very frame, and
  alike in every shot. The light of the place itself, such as the sun, is painted as before.
- **What the checks see.** That no light is asked of a model that the edit draws, and that none of it is missing in the cut; that the cuts don't come at an even beat; that a fight is cut fast, with a cut after every blow and one calm
  moment; that every beat says what we hear, and the words are few;
  that nobody is in a picture twice or does the same thing twice, that everyone who is seen has something to do, that a camera
  that moves says what it answers, and that no face we see is speaking; that everyone is placed, on their own side, in the
  picture and as big as the lineup says; that nobody vanishes, and every contact is on a picture; that nobody far off seems to
  touch someone near, that a pose holds what its beat says, and that the words of a picture name nobody who isn't in it; that
  a picture against the light is dark all over, with the sun in it, that the light doesn't jump at a cut inside one place, nor
  turn in a take, which the edit does better, and that the thumbnail shows the hero's face, big; that an upright cut from the
  middle of the film, if one will be made, keeps whoever each picture is about, and in every shot of a fight both faces and
  the threat, in the layout, the stills and the takes; that sizes, colours and marks hold in stills and takes; that a take
  still moves where it is cut, and nothing in it melts; that every cut can be seen, that every contact and every key sound has
  its effect, and the sound doesn't jump by 3 dB at any.
- **What they don't see.** Whether the acting is right, a foot slides, a move looks real, or a stranger can follow the story.
  A check that can't measure something says so, and the page to approve lists it.
- **What the person liked stays in the running.** A shot that replaces one they had marked "keep" is shown to them beside it at every gate, and
  in motion as soon as anything moves, until they have chosen. If the older one wins after all, the edit shows it in the place of the new
  one, and what was approved before the edit stays as it is.
- **Contact is always on a picture,** and nobody leaves without a picture that shows where they went.
- **What the model can't do** (flips, tumbles, two who grapple) is acted out by a person for it to copy, or hidden in a cut or
  a flash. The plan has to say which.
- **Every failed check is logged** (`tools/fingerprints.py`) with its stage, its name, the shot and what failed, also when the
  take it failed on is thrown away. What comes back three times becomes a lesson, and then a check a stage earlier.
- **Cost.** Two stills a shot, plus retries: about $5 to $15 for each minute of film by API, or the same pictures by hand on a
  subscription. They should save more than that in takes, since a fault seen in a still is never filmed.
- **Still to come:** the craft checks (among them the retell test) and the reference profile that the final review compares
  with. They were written elsewhere and aren't in this repo yet; the places for them are marked.
- An episode made before there were stages has no entry in `production.json`, and works as it did. One that was past the layout before
  there was a rough cut goes on without one.

## How it stays cheap

- Quality bar: the same faces and voice in every shot, and a clear story. Not studio polish.
- Plan in text first, then in rough frames and a rough cut that cost nothing, then in stills. A shot is only filmed between
  approved stills.
- Try at low resolution (360p or 720p), make finals at 1080p, and only for shots in the cut.
- Narration is a separate track, never the video model's voice, so it never changes.
- Every language shares the same picture. No lip-sync and no words in the picture, so a new
  language is a translation, a narration track and captions: a few pence, not new shots.
- 2 to 4 takes per shot. If a shot fails twice, rewrite the shot, not the prompt.

## Two routes, chosen by budget

Every model step runs one of two ways, and the files are the same either way:

- **API route:** the agent calls the model itself (Gemini API: image, video, speech and music
  models) and pays per use. Fast and hands-off; it costs money.
- **Hand route:** the agent writes prompt cards; the person runs them on their own subscription
  (Flow, the Gemini app, AI Studio) and brings the files back in chat or the show's Drive folder,
  named as the cards say. No extra money; it costs the person's time.

A show's `production.json` sets the route for each step (cast, stills, shots, narration, music),
its budget per episode (and another limit for a single episode, if it has one), and how many tries
and takes to allow. `tools/budget.py` turns that and the episode plan into a cost per step: money for API steps, the number of generations to run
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
  from the first shot, and in every shot after it: itself, or something of it, such as its shadow. In an episode made in
  stages, the layout's check looks for it in the rough frames, not only in the plan's words.
- An episode made in stages has its beats in the plan ("Stages"), and the check holds them across every cut.
- A fight goes to and fro: the beats say who is ahead (`ahead`), and in a fight of more than 20 seconds each side is, twice at least, or the
  fight says why it goes one way.
- A fight is filmed in exchanges, one take each, from blow to blow, and the plan says how the edit cuts them (`cuts`): into short pieces of
  what was filmed, some of them closer. The rough cut, the animatic and the edit cut them all alike.
- **Done when:** a first episode of a real show passes the check and Harsh approves its script.

### Part 2: cast
- Skill `cast`: one reference sheet per character (front, three-quarter, side, back) in the
  show's style, made in Nano Banana with the style line and a style reference attached.
- `cast.json` lists each character, their sheet, a one-line look description and their voice. An episode can have one of its own, for
  what is so in it alone.
- A show can have a second look beside its first: a game's flat 2D art and a 3D film look, say. The second
  look has entries and sheets of its own, made from the first look's sheets. An entry can carry its own words
  and pictures (`sheet_prompt`, `sheet_refs`), and a place that shots must match can have a sheet too.
- By hand, `tools/cards.py --sheets` writes a card for every sheet the episode still needs.
- Every face and pose the beats name is drawn on a sheet before a picture needs it, and after the rough cut is approved. No model is
  asked to invent one.
- Each character has a key colour, by which `tools/scale.py` measures them, or a note that says why they can't have one. In a finished
  still, an outline that runs exactly where the layout has it settles their size and place, whatever the light does to the colour.
- **Done when:** Harsh approves every sheet the first episode needs, and the check finds every
  cast member a shot names.

### Part 3: shots (hand route first)
- Skills `layout`, `roughcut`, `keyframes` and `shots`: the stages from the map to the takes ("Stages"). On both routes the request is
  written by a tool from the approved work. By hand, `tools/cards.py --keyframes` and `--motion` say for each picture and take
  what to attach, what to paste, the settings, and the file name to save the download as.
- Skill `intake`: stills and takes come back named by shot (`s03_take2.mp4`); tools check each one against the plan, the
  stills and the sheets, and put the take with the fewest faults first. Still to come: a contact sheet to pick from.
- An episode without stages has a start still per shot, then its video prompt (`tools/cards.py`).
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
  plan asks for (dissolve, page turn, dip to black, a flash of white), scene sound that overlaps at every cut, the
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
