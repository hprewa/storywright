# Decisions

Append-only, newest at the bottom.

- 2026-12-24: Storywright is its own repo beside Ludwright, public under MIT. Why: making the
  videos is a different job from making the game (scripts, shots, edit, publishing), and it can
  serve shows with no game. Shows and their media stay in their own repos and Drive.
- 2026-12-24: The art steps (style line, reference sheets, lessons) are copied from Ludwright
  for now, and pulled into a shared module once both repos use them the same way. Why: a shared
  module from day one would slow both repos down before we know what is really shared.
- 2026-12-24: Shots are made in Google Flow by hand to start with, from prompt cards; the API
  comes in Part 6. Why: the subscription already covers Veo in Flow, so the first episodes cost
  nothing extra, and the cards are exactly what the API requests will need later.
- 2026-12-24: The quality bar is consistency and story, not polish: the same faces, one recorded
  narrator, and a clear story. Why: the aim is to get traction fast on a small budget.
- 2026-12-24: `episode.json` holds the plan and tools check it: shots of 8 s or less, narration
  at 2.5 words a second at most, the total within 10% of the target. Why: the agent writes the
  story; whether it fits is counted, not judged.
- 2026-12-24: Sound is kept as separate tracks: narration per language, and one music-and-effects
  track shared by all. Why: a new language then needs only a new voice track and captions, and
  a fix to the music never means re-recording a voice.
- 2026-12-24: One video carries every language (extra audio tracks, captions, titles), not a
  channel per language. Why: views, comments and the algorithm's learning stay on one video,
  and YouTube lets a creator upload their own dubbed tracks to it.
- 2026-12-24: Narration is a map of language to text in episode.json, checked against each
  language's own pace (words a second), and words are counted by spaces. Why: Hindi and other
  Indic scripts have combining marks a regex word count splits wrongly.
- 2026-12-24: The audience is the world, reached in phases: English and Hindi, then Spanish,
  Portuguese and Indonesian, then Simplified Chinese, then four Indian languages, then by data.
  Why: each phase is done well (translation checked, voice approved) before the next, and the
  order follows audience size and the game's sales: Chinese is Steam's second language.
- 2026-12-24: China goes through Bilibili, not Douyin. Why: Douyin is bigger (about 700 million
  daily users) but short-form; Bilibili is China's home of long-form animation and games, closest
  to YouTube, and in August 2026 its international app dropped the passport check that kept
  overseas creators out. Douyin can carry Shorts later if an account is possible.
- 2026-12-24: Platforms are described by how they take languages: "tracks" (one video, a track
  per language: YouTube) or "per_language" (one upload per language: Bilibili). Why: the
  assemble step then knows whether to make one master or one per language.
- 2026-12-24: The China cut tells the story as myth and adventure, with no worship, prayer or
  ritual on screen, and every upload carries Bilibili's AI label. Why: China's rules require
  labels on AI-made content, and its 2022 rules bar overseas individuals from posting religious
  content.
- 2026-12-24: The whole production runs from chat, and every model step has two routes: API
  (the agent calls the model and pays per use) or hand (the agent writes cards, the person runs
  them on their subscription and brings the files back). The route is set per step in the show's
  production.json and can change per episode. Why: budgets differ from show to show and month to
  month; the same files and checks serve both routes, so switching costs nothing.
- 2026-12-24: Costs are counted by a tool from dated prices in prices.json, not guessed. Why:
  the route choice is a money decision, and prices change; a dated, sourced price file is easy
  to refresh and to check.
- 2026-12-24: No on-screen dialogue and no lip-sync, for now. Every voice is off screen: the
  narrator, or a character heard but not seen speaking ("speaker" on a shot). The style line
  must ask for no dialogue, so the video model never adds voices. Why: lip-sync is a production
  of its own in every language; without it a new language stays a voice track and captions.
- 2026-12-24: The repo starts private, not public (this supersedes the first entry's "public").
  Why: Harsh's call, to keep the process to himself while it is young; the MIT licence stays in
  the repo for if it is ever shared.
- 2026-12-24: Storywright is packaged like Ludwright: skills in .agents/skills/, symlinked into
  .claude/skills/, and a Claude Code plugin manifest, with a director skill as the entry point.
  Why: the same shape works from chat in any show's repo, and a test checks every skill loads;
  two skills' descriptions held an unquoted ": ", which YAML can't parse, so they would not
  have loaded at all.
- 2026-12-24: The API route for images is built first, ahead of Parts 2 and 3 (tools/images.py). Why:
  the first show runs every step by API, so its sheets and stills can't be made without it.
- 2026-12-24: The image tool makes one image a call, only with --go, never retries by itself, and
  refuses when the spend recorded in takes.json plus this call is over the budget. Why: it spends
  real money; an estimate alone doesn't stop a loop or a run of bad tries.
- 2026-12-24: The video step (tools/shots.py) only animates a still named under picks in takes.json,
  and an agent adds one there only once Harsh has approved it. Why: "still first, then video" was a
  rule to remember; now the tool checks it, before the step that costs most.
- 2026-12-24: The voice step logs the exact words of every recording, and the edit refuses one whose
  words are no longer the plan's. Why: a script changed after its lines were recorded, and the old
  lines still fitted their shots, so nothing else would have noticed them in the cut.
- 2026-12-24: The edit can make a draft before every shot is filmed (`--review`): a missing shot shows
  as its newest still, or a card, marked "to come". Without it a missing take refuses. Why: the story,
  the voices and the sound can be judged early, and a draft can't pass for the finished cut.
- 2026-12-24: Two voices over one take are two shots of that take ("continues"), not two lines in one
  shot. Why: one line and one speaker per shot keeps the word count, captions and retakes simple.
- 2026-12-24: A grand voice ("effect": "sky") keeps its words dry: the weight is a quiet lower copy
  underneath, the echo is short and far below. Why: with the echo on the words, speech recognisers
  misheard them; the same recording without it was heard word for word.
- 2026-12-24: A take may be repaired by hand (a slip painted out, a smeared frame replaced). It is saved
  under its own name, next to the take it came from, and logged at no cost with what was changed. Why: a
  retake costs money and can bring a new flaw, and the log still shows what the model made.
- 2026-12-25: How a shot comes in is part of the plan ("transition"), centred on the cut. Why: every shot,
  line and caption keeps its time, so a cut can be softened without moving anything else, and
  tools/episode.py can check that it fits before the film is made.
- 2026-12-25: A dissolve or page turn needs film from both shots at once, and takes are as long as their
  shots, so the edit slows a take to cover it, to 80% of its speed at the least; below that it refuses. Every
  frame shown is one the model made. Why: made-up in-between frames can smear drawn outlines; a frame held
  now and then can't, and in calm shots it is hard to see.
- 2026-12-25: The scenes' sounds overlap by a second at every cut, without asking, and the edit fails if they
  leave a gap. Why: each take's sound faded out and the next one started a blink late, so the first film went
  silent for a moment at every cut. That made the cuts feel sudden, and no check had noticed.
- 2026-12-25: Only the frames two shots share go through a transition; every other frame reaches the film as it
  was filmed. The edit also fails a film that isn't plain H.264 (4:2:0) with AAC sound, or whose colours aren't
  marked as the takes' are. Why: ffmpeg's dissolve works in another colour format, and that format ended up in
  the finished file, which opened here but not on Harsh's device.
- 2026-12-25: A game gets the picture with its effects, and each language's narration, as files of their own
  (tools/gamefiles.py), mixed so that playing both at full volume is the finished film: the scenes are lowered
  under the lines of every language, and one limiter holds all the files down together. Why: the game changes
  the voice without a second copy of the picture, and does no mixing of its own; limited apart, the two would
  distort when played together.
- 2026-12-25: A game's picture is Ogg Theora with the settings in Godot's docs, and the tool counts its frames.
  Why: it is the only video Godot plays without an add-on, and ffmpeg before version 8 leaves out frames where
  nothing moves without a word: 80 of 1,638 in the first film.
- 2026-12-25: Captions made for a game follow the voice, not the shot. Why: a line that waits a second into its
  shot would be read before it is heard.
- 2026-12-25: How a line is to be said (`delivery`) can be set for each language; the words are never changed to
  fit. Why: the same line has more syllables in Hindi than in English, and four of the first twelve needed a
  direction the English didn't.
- 2026-12-25: A 3D look is in scope; 3D models, rigs and rendering are not. Why: Harsh asked for a 3D film look
  for a show's intro. It comes from the same image and video models, plans and checks as a 2D one; only the
  sheets and the style line differ.
- 2026-12-25: A second look gets cast entries and sheets of its own, made from the first look's sheets, each
  with its own words and pictures. Why: a sheet in the other look would pull a shot towards it, and the first
  look (a game's art) has to stay as it is.
- 2026-12-25: Faces, or a pose with the wings spread, are a second picture made from the first, not more figures
  on one sheet. Why: a sheet of eight poses came back with four of them wrong.
- 2026-12-25: Pictures by API use Nano Banana 3, not Nano Banana Pro, and the tests carry a price list of their own.
  Why: it is Google's newer image model at well under half the price ($0.05 against $0.13 at 2K). Four tests had
  yesterday's price baked in, so refreshing a price looked like a fault.
- 2026-12-25: The log records what a picture call really used, from the token counts in the reply, not the list price.
  Why: thinking and attached pictures are billed on top, and a budget that only counts the list price runs over.
- 2026-12-25: A shot can have an exact last frame as well as its start still (`ends` in the picks of `takes.json`).
  Why: it was the only thing that kept a costume as designed. Seven takes without one came back with jewellery on.
- 2026-12-25: A still is fixed one change at a time (`images.py fix`), from any picture, a frame of a take included.
  Why: a still made again from its prompt changes everything, also what was right.
- 2026-12-25: A person's filmed move is a guide for the movement alone, and the clip stays out of the show's repo.
  Why: it shows a real person, and nothing but the movement belongs in the film.
- 2026-12-25: Sound effects are placed in the plan, by the second from their shot's cut, and the plan can say how the
  music sits (`sounds`, `music_mix`). Why: a blow has to sound on the frame where it lands, also after the shots around
  it change length; and music kept low for a narrator is too weak for a film without one.
- 2026-12-25: The plan of a fight names its threat, and `tools/episode.py check` finds every shot that leaves it out
  (`fight`; `threat_seen` when only its shadow or beam shows). Why: in a first fight test the monster was missing from
  four shots of twelve. Each shot had passed on its own, and nobody noticed until Harsh watched it. Run on that plan, the
  check names the same four. The other four story checks stay with whoever watches the cut: a plan can't show whether a
  move goes on across it.
- 2026-12-25: An episode is made in eight stages, stills first (beats, layout, keyframes, animatic, motion, edit, sound,
  final), each with a gate, as Harsh asked in his change request CR-01 after a second fight test still looked made by a machine.
  Why: every fault he found came from making a shot in one step, from words and a sheet. The same way of working had solved it
  for game animation in Ludwright.
- 2026-12-25: Approvals live in the show's production.json, with the person's own words and a seal: a short sum of what was
  approved. images.py and shots.py refuse to run ahead of a gate, or on work that changed after it was approved. Why: a rule
  that only a skill states can be forgotten; a tool that won't spend the money can't.
- 2026-12-25: Places and sizes are worked out in metres and drawn as cut-outs pasted to scale, by a script, before anything is
  painted. Why: it costs nothing, it can be checked, and it is what the image model copies. This is not 3D rendering, which
  stays out of scope: the shapes are flat, and every picture in the film is still painted by the image model.
- 2026-12-25: A closer view is a crop of the wide one where it can be. Why: then places and sizes hold by themselves. A view
  from another side has to be painted first, and is checked by eye.
- 2026-12-25: Sizes are measured by a key colour in cast.json, as CR-01 asks, and someone is only flagged when both their
  height and their area are off by 15%. Why: a crouch changes the height and a turn changes the area, and neither is a mistake.
- 2026-12-25: Someone who can't be measured is listed for the eye, on the page that Harsh approves. Why: a check that stays
  silent about what it didn't look at says more than it knows.
- 2026-12-25: The request for a still or a take is written by a tool from the approved layout and beats; a shot can only add to
  it. Why: what was approved is then exactly what is asked for, on both routes.
- 2026-12-25: A staged take is filmed two seconds longer than its shot, and its last second is never used. Why: that is where
  a take slows down, and 10 cuts of 11 in the second test landed there.
- 2026-12-25: The takes' own sound is switched off in a staged episode. Beds run under the whole film instead. Why: every take
  brought another sound, and the level jumped at every other cut. An episode without stages keeps its takes' sound.
- 2026-12-25: In a fight, the layout's check looks for the threat in the rough frames themselves, whatever the plan's
  `threat_seen` says. Why: two shots of a real layout claimed a beam and feathers that weren't drawn, and Harsh had already
  been sent the pack.
- 2026-12-25: The request for a picture names only who and what its rough frame shows, and says what the coloured shapes in it
  stand for. Why: a model paints whatever is named, also after "no", and it can't guess that a pale ball is a flash of light.
- 2026-12-25: Every check logs what it finds, also when it is run on its own, and work that is still to do isn't logged. Why:
  a take that failed and was thrown away never reaches a gate, and those are the failures to learn from.
- 2026-12-25: Rule 12, the craft checks, the retell test's exact form and the reference profile are left as marked places.
  Why: CR-01 builds on them, but they are in none of the repos here, and a made-up version would look like Harsh's.
- 2026-12-26: Whoever stands in a dome or a shadow, and whatever is left of someone who burst, is judged by eye and not by the
  tools; the checks name them. Why: colours prove nothing there. A check that calls right things wrong blocks the gate, and
  soon nobody believes it.
- 2026-12-26: The plan check refuses a smiling face in front of a fight's threat, unless the beat says why. Why: Harsh found it
  in a finished film, and it came back in the next plan, where it costs nothing to find.
