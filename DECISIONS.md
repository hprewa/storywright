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
- 2026-12-26: The plan check refuses an even beat: with eight shots or more, one of them has to last at least twice as long as the
  middle one. Why: Harsh found a steady tick of cuts in two versions of one film, and a plan shows it before anything is drawn.
- 2026-12-26: A camera that moves is two cameras on the map, one for the start of the shot and one for its end, and the request for
  the take says how it goes from the one to the other. Why: then both ends are measured like any other picture, and nobody has to
  describe the move.
- 2026-12-26: A long shot names the moments on its way, and the layout draws them, but no still is made of them. Why: a clip is held
  by its two ends; the middle is there for the eye, and in the words of the request.
- 2026-12-26: The rough frames are lit from the place's own sun: a front in shade, a bright edge, shadows along the ground. The
  request says the same in words. Why: Harsh saw figures lit from the front before a low sun, and they looked pasted on. A model
  copies the light of what it is given.
- 2026-12-26: Someone can be only a dark shape in a shot (`dark`). Their size is then judged by eye, and no face is asked for. Why: a
  shape against the sun has no colour to measure, and no face to see.
- 2026-12-26: Whether someone is in a picture goes by their outline, not by the box round it. Why: a monster was counted as there by
  the empty corner under its wing.
- 2026-12-26: The layout check compares how far off two people are when they seem to touch. Where someone's feet can be seen on the
  ground it says nothing, since anyone can tell there. Why: a monster far out over a river seemed to nuzzle the hero on a roof.
- 2026-12-26: A pose says where its picture has each thing that someone holds (`props`), and once one of a person's poses does, all of
  them must. Why: the check used to compare the beats with each other, and the cut-out showed something else. A pose that is left out
  by mistake would let the same fault through.
- 2026-12-26: `thumbnail` in the plan names the still that will stand for the episode. Why: it is chosen while its picture can still be
  made for the job, and the page to approve marks it.
- 2026-12-26: A shot can say in words of its own what one of its pictures shows (`shows`), and the layout check refuses a picture
  whose words name someone of whom it shows nothing. The layout lists what else the beats call people (`also`). Why: a beat is the
  whole moment, and a close view of it has only a part. Words that somebody chose are better than a tool that cuts sentences out.
- 2026-12-26: Those words are under the seal of the beats. Why: they are what a model is told in place of the beat's own, so a change
  to them after the approval has to be approved too.
- 2026-12-26: `tools/keyframes.py ... --rough` prints every request with the rough frames in place of the stills to come. Why: three
  faults of a layout could only be seen there, and the requests used to be printed one by one, when each was about to be paid for.
- 2026-12-26: The thumbnail can be a still of its own: a beat, a camera, a cast, poses and words, in none of the shots. It is drawn,
  checked, asked for, counted in the budget and approved like any other still, and the first in its cast must show their face, at
  least half as tall as the picture. Why: Harsh found the hero's back on it. A shot is made for the story, and that picture for
  whoever has to choose the film.
- 2026-12-26: A camera can have a sun of its own (`sun`). Why: with the true one, the monster could not have it behind its head in the
  one picture that was meant for it. Films cheat it the same way, and the map still says where it really stands.
- 2026-12-26: Looking into the light belongs to a camera (`against`), and then the place and everyone in it are dark. The check refuses a
  dark person before a place that is lit as usual, unless they are far off, and such a camera without the sun or the dark in its
  picture; a finished still is measured too. Why: one black figure in a sunny yard looked painted black.
- 2026-12-26: Someone can be held by a point of another's pose (`held`), and is drawn there from every camera. Why: figures are flat
  boards that face the camera, so one spot on the map can't be in a monster's jaws for two of them.
- 2026-12-26: A shadow can have the shape of whoever casts it (`as`), and fall on named things only (`on`). Why: a soft dark patch makes
  a picture darker, and nobody sees whose shadow it is.
- 2026-12-26: In the rough frames the sun's light falls on everyone from above and from its own side, on their own colours, and fades; only a
  dark shape has a thin edge all round. The requests ask for light that falls on everyone and never say "edge" there. Why: the even
  line looked cut out, and a model copies what it is shown. The shadow at the feet is as flat as the camera sees the ground.
- 2026-12-26: The request for a picture against the light says that the picture before it is in another light. Why: it said "the same light"
  of a sunny one, and that would have lit the dark shapes from the front again.
- 2026-12-26: In a take, whoever goes out of sight or comes into it, as the beats say, may look smaller on the way, and a speck of their
  colour somewhere isn't them once they are gone. Why: behind a door frame they are half covered, and the check called that a jump in
  size. A jump before they go is still found, and so is someone who shrinks to nothing with no word of it in the beats.
- 2026-12-26: The takes that the tests make up were brought in line with the new light, and no limit of a check was touched. The shaking
  camera starts half a second on, and a part that melts goes right across the body. Why: the good take had been cut where its camera
  was nearly at rest, and a melted part that kept the light on its side still had something to see.
- 2026-12-26: An upright cut from the middle of the film is measured, if the layout says that one will be made (`upright`): 9/16 of the
  height wide, the same for every shot. In every picture it keeps nine tenths of what is seen of whoever the picture is about, or their face
  if they are broader than the cut, and the place where two touch. In each shot of a fight it shows, at one end at least, both faces and
  something of the threat. Why: Harsh cut the third layout upright, and the hero was gone from four places; the check found faults in
  five more shots. One fixed cut is stricter than one that follows the action, but a Short can be cut from it without another look at every
  shot.
- 2026-12-26: A shot can say whom a picture is about, for either end (`about`), and otherwise that is the first in its cast. Why: the
  camera may go from one person to another, and the check has to know who must be kept.
- 2026-12-26: A camera can have a light of its own, in words (`light`), and the check refuses a cut inside one place where the light
  changes, unless a transition covers it. Why: the sky jumped from orange to blue in the middle of one move. `gap` doesn't cover it: that
  very cut had one.
- 2026-12-26: Two cameras with the same framing and another light make the light turn in the shot. The requests say that it turns, and
  that the camera stands still. Why: it needs nothing new, and both ends are drawn and approved like any other.
- 2026-12-26: Someone right in front of the sun may be dark in a place that is lit as usual, with a third of their own light left. Why:
  Harsh wanted the giant dark against the sky, and the hero's lit face before it. The older rule was made for a dark figure beside the sun.
- 2026-12-26: The light round a dark shape ends above its feet, and every request asks that whoever stands on the ground stands firmly on
  it. Why: a pale line under the feet made a giant float, and a model copies what it is shown.
- 2026-12-26: A pose can be made of light (`shines`), and have a sheet of its own (`sheet`). Why: a monster that is set free is neither
  shaded nor black, and its usual sheet would have made it both.
- 2026-12-26: A flat thing on the map can hang in the air, for a shadow to fall on, and then it isn't drawn on the map from above. Why: a
  painted roof reached further than the plain one, so the shadow ended in the middle of the thatch.
- 2026-12-26: `still_refs` can be for one end of a shot only. Why: the picture of a grip would have gone with the start still too, where the
  jaws are still open.
- 2026-12-26: A request tells the state of a thing that has a place on the map, such as a door, only when the camera sees it there. Why:
  "door shut", said of a close view with no house in it, asks for a door.
- 2026-12-26: The beats and the layout can be approved with a picture left open (`stage.py approve ... --open=`), which is approved by
  itself later. Until then neither it nor any other picture of its moment can be made, and only what no other picture uses may change.
  The gate after the keyframes stays shut meanwhile. Why: Harsh said yes to 34 pictures of 35. Taking that for a no costs a whole new
  pack, and taking it for a yes would have painted the wrong grip. The same moment waits too, since its picture is made from this one.
- 2026-12-26: The light of a shot is turned in the edit (`grade`: a look, and from when to when), and the layout check refuses a shot that
  has a take do it. This takes back "it needs nothing new" of the same day. Why: Harsh called it a risk to have a video model change the
  light partway through a clip, and a look is the same in every take, starts on the frame it should, and can be changed afterwards for nothing.
- 2026-12-26: Such a shot keeps its two cameras, one view in two lights. The layout and the board show its end as the film will; it is
  painted, checked and filmed in the light of the first; and the next start still is made from that end with the look on it. Why: what is
  approved is what will be seen, and what is measured is what was made.
- 2026-12-26: A look is a `.cube` file. Why: every grading program writes and reads it, ffmpeg needs nothing new for it, and one table does
  for the stills, the animatic and the film.
- 2026-12-26: Approvals from before a look existed keep their seals: a look is part of a seal only where a shot has one. Why: a new feature
  must not take back what was approved.
- 2026-12-26: What a painter gets wrong about someone's clothes is kept with them in cast.json (`wears`), and every still request says it, the
  feet only where they show. Why: the sheets that came back without jewellery all said "bare arms, bare wrists", and nobody should have to
  remember that for thirty pictures.
- 2026-12-26: A still request asks the painter to finish the rough frame, and says first what stays (the camera, the place, everyone's spot
  and size) and then what changes (how they are painted). Why: asked to "paint it as one finished picture", the model moved the camera in
  half as far again. Asked this way, it has kept every frame since.
- 2026-12-26: Whoever stands dark before the sun goes into a request without their sheet and without their face. Why: a sheet is painted in
  daylight, and the painter took the light along with the colours, twice. Their outline is in the rough frame, and dark it stays.
- 2026-12-26: A shot can be marked `continuous`, with what hides its join. It then has no start still of its own: it goes on from the end still
  before it. Why: long takes are made of several clips, since a clip that has to end on a set picture can't run past 10 s. `cuts.py` called a
  join that nobody can see a stutter, and the even-beat check counted joins as cuts.
- 2026-12-26: In a finished still, whoever's colour is wrong or proves nothing gets a second look: does their outline run exactly where the
  layout has it, and nowhere else as well? Then size and place are right. Why: amber light, a blue glow and a gold dome made the colour check
  call people too big, too small or misplaced in 6 of the first 32 stills, and all of them were right. An approval can't be recorded while
  a check fails, so a check that cries wolf stops the work. In 24 pictures that were framed another way, the outlines cleared nobody.
- 2026-12-26: Someone who is hidden only "shows" where their colour is solid. Why: the leaves of a tree had the colour of a girl's skirt. Of a
  real person at least a third of the colour lies in patches that it fills, of those leaves a tenth.
- 2026-12-26: The hue of a nearly grey colour counts for less. Why: amber light turned dark violet feathers by 28 degrees and more, which is about
  6 steps of 255 in any channel, and nobody sees that. Teal or brown feathers are still found, and strong colours are judged as before.
- 2026-12-26: The keyframe board can be made while a picture still waits for its approval: its rough frame stands there, and says so. Why: the
  finished ones can be looked at in the order of the film right away. The gate stays shut until every still is there; a still that is only
  missing still stops the board.
- 2026-12-26: At a `continuous` join no spare second is filmed, and both clips are used right up to the picture they share. Why: the second that
  is filmed at both ends and thrown away would have made the film skip two seconds at a join that nobody should see. A clip is also told
  nothing about someone in disguise: "by the end the python is out of the picture" was in the words for a shot of a hill.
- 2026-12-26: `shots.py fix` takes `--final`: a rehearsal is made again at the final resolution. Why: a second take from the same words is another
  take, with other mistakes. Asked to show the same video in high definition, the model kept its movement, and a rehearsal costs a third.
- 2026-12-26: `called` in cast.json is what a video model hears instead of someone's name. Why: at the name of a god it put on the jewellery of a
  thousand paintings, whatever the still showed. "The small blue boy" wears what the still shows.
- 2026-12-26: A picture under picks, `joins` is where a clip starts when the one before it isn't used up to its still. Why: some takes were right until
  the last few frames and then jumped to the still. Cut before the jump, the next clip has to go on from there.
- 2026-12-28: A shot where nobody has a colour of their own passes the size and colour checks, and every check of its takes says "by eye: nobody
  in it can be measured", also when cast.json gives the reason. Why: the check stopped with an error, and that stopped the motion gate for the
  whole episode. A failure would have shut the gate for good over something no tool can judge; a silent pass would have looked like "all is well".
- 2026-12-28: `cuts.py` counts a cut only where one frame changes far more of the outlines than the frames on either side of it. Why: a bush that
  swept past the lens, and two beams that flickered, were called more than 50 cuts in one film, and no edit can be approved while a check fails.
  There a real cut changed at least 50 times as much as its neighbours, a sweep or a flicker at most 1.5 times. In the rough cut one flicker
  reached 3.5. The line is at 2.5, so that a real cut in the middle of a fast move is still found: a rare flicker may still be named.
- 2026-12-28: A `continuous` join that lies in the dark or in a flash is no fault, and a shot made of two takes that meet in a flash says so in
  `joined`. A straight cut to black, before a title, is a cut like any other. Why: the check called all three faults.
- 2026-12-28: An approval of the sound or the final film seals the lines and voices of the first language only. Why: the other languages follow once the
  episode is locked, and each one that was added made the finished film look changed, though not a frame or a sound of it was. A warning that is
  wrong every time stops being read. The others have no seal of their own: each is approved by listening to its film, noted in `episode.md`.
- 2026-12-28: The rough cut is a stage of its own, between the layout and the keyframes, and nothing is paid for before it is approved: no sheet,
  still, take, voice or music, by API or by hand. Why: Harsh asked for it. The episode before took 96 paid tries for 22 stills, and whoever had
  nothing to do in a shot was found in a paid take.
- 2026-12-28: Whoever has no sheet yet is a stand-in made of plain shapes, kept in the computer's folder for temporary files, and no still is asked
  for with one. Why: a sheet costs money, so without stand-ins nobody new could be in a rough cut. And a drawing that lies in the show's folder
  is taken for a sheet sooner or later.
- 2026-12-28: The layout's approval lists what wasn't painted then (`unpainted`), and that can go in later without a new approval. Before the
  first still the layout's checks have to pass with it. Why: otherwise the first sheet would end the approval of the layout, and of the rough
  cut with it. But a painted pose can have its hand elsewhere than the stand-in had.
- 2026-12-28: A face whose sheet isn't made yet is no fault of the layout any more. The still that needs it is refused instead. Why: the same.
- 2026-12-28: The rough cut's approval holds the order of the shots, their beats and cameras, what everyone does and what the camera answers, but
  not the lengths. Why: no still depends on a length, and the animatic is there to tune them. They are locked with that one.
- 2026-12-28: An episode that was past the layout before there was a rough cut goes on without one, until it is taken back to the layout or further.
  Why: otherwise a film that only waits for its last yes would have to go back to its beginning.
- 2026-12-28: The temporary voice is the free one inside ffmpeg (`flite`), in English only; in any other language the lines are only written. Why:
  it is there for the length of a line, costs nothing and needs nothing installed.
- 2026-12-28: At most two captions stand in the rough cut at a time. More of them take turns, each while the one it is about is in the picture. Why:
  five at once were too small to read on a phone, and gone before anyone could.
- 2026-12-28: Where the camera looks past the picture of a place, the picture is mirrored for a fifth of its size, and beyond that the place is drawn
  in plain shapes behind a soft edge. Why: stretched points looked like a fault of the film. Plain shapes say what is true: nobody has painted
  that part yet.
- 2026-12-28: What we hear stands in the beats (`hear`): the line, the music, the key sounds. The shots still hold the lines that are recorded, in
  every language, and the check compares the two. Why: a beat is read and approved as a moment, picture and sound together, while a line needs a
  time and a place in a shot. One of the two alone would leave out something that a tool or a person needs.
- 2026-12-28: What we hear isn't part of what the approval of the beats seals. Why: no picture hangs on it. A better idea for a sound must not take
  back stills that are paid for, and the sound stage judges it by ear.
- 2026-12-28: At most 12 words in a line and 30 for each minute of film, in the first language; a plan's `rules` can say otherwise. Why: Harsh asked
  for few words, since each line is recorded in every language. The first finished film had 90 a minute, the newest 22.
- 2026-12-28: Every beat needs something new to be heard, or a word on why it is silent. Why: "the music goes on" in every beat would pass a check and
  plan nothing.
- 2026-12-28: The rough cut writes the music and the sounds on the screen, and doesn't play any. Why: a made-up beep is judged as a bad sound, and a
  word as what is meant.
- 2026-12-28: Someone in the picture may say a line as long as their mouth can't be seen: from behind, as a dark outline, or less than a fifth as
  tall as the picture. Why: that is how the shots of an off-screen voice were framed before there was a check, and nobody can miss lips they can't see.
- 2026-12-28: A plan in which no beat says what we hear still passes `episode.py check`, with a note, but new beats aren't approved without it. Why:
  a finished episode must not start to fail.
- 2026-12-28: A fight is filmed in exchanges, one take from blow to blow, and the edit cuts that take. Why: Harsh asked for it, and a take costs at
  least three seconds. From blow to blow, because a contact has to be on a still, and only at its two stills does a model put one where it is
  wanted.
- 2026-12-28: A piece is a part of the filmed picture, not a camera of its own. Why: another camera needs stills and a take of its own. A crop is free,
  can be judged in the rough cut, and needs no new approval of the layout. At most twice as close, or too few points are left.
- 2026-12-28: The times inside a shot that is cut count what happens in it, and not the film. Why: the take is asked for by them, and a cut that moves
  must not change what was filmed.
- 2026-12-28: What two cuts have between them is measured as it is seen, so a join that nobody sees counts for nothing, in the check for an even
  beat too. Why: a fight of ten shots had four cuts to the eye.
- 2026-12-28: In a fight, half of what is seen between two cuts lasts 2 seconds at the most, a cut comes within a second after a blow, a fight of more
  than five pieces has one of 3 seconds or more, and three in a row are never nearly as long as each other. Why: it is Harsh's rule in numbers. They
  are a first guess, to be moved when a fight that feels right fails, and `slow` lets a fight be.
- 2026-12-28: The approvals of the beats and of the rough cut ask for that rhythm, and `episode.py check` only where the beats say what we hear. Why: a
  finished episode must not start to fail.
- 2026-12-28: takes.json says where the pieces lie in the picked take, and where a closer one has its middle; the plan says how long they are. Why: a
  blow lands a few frames off, and a head is never quite where it was drawn, but the lengths were approved.
- 2026-12-28: Beams, glows, flashes and impact frames can be drawn in code over a take, as a trial that nothing else uses yet. Why: Harsh asked to
  see it on one shot of a fight before it becomes a rule. A model draws a light when and where it likes, and another one in every take.
- 2026-12-28: A light that is drawn covers what is behind it, and isn't just added to it. Why: a green beam added to an orange sky is yellow.
- 2026-12-28: While a beam burns, the rest of the picture gets darker, and what is near the beam takes on its colour. Why: against a bright sky no light
  looks bright, and a light that shines on nothing looks pasted on.
- 2026-12-28: The second frame of an impact has another paper, and isn't the first one with light and dark changed round. Why: a whole picture that
  goes from dark to light and back is a flash more, and children watch.
- 2026-12-28: More than three flashes in a second are refused. Why: that is the limit that the web's guidelines give for people whom flashes can
  bring a fit on (WCAG 2.3.1).
- 2026-12-28: Drawn light is the rule: beams, glows, flashes and impact frames are drawn over the takes, and no model is asked for them. Why: Harsh saw
  the trial and said "drawn effects be one the rule as it's cheap to test".
- 2026-12-28: A beat says in `filmed` what the camera sees without its light, and that marks a beat that goes by the rule. Why: a model paints whatever
  is named, also after "no", so the sentence with the light in it can't go out. And an episode that was painted with its light stays as it is.
- 2026-12-28: Words such as "beam", "lightning" and "sparks" are refused in a request, and "glow" and "shine" aren't. Why: eyes glow and wet stones
  shine, and that is painted. An effect says `painted` and why, if a model is to paint it after all.
- 2026-12-28: The plan's light is drafted for a take from the layout, and put right by eye in a file of points. Why: nobody in a take stands quite where
  they were drawn, and a tool that follows a mouth by itself would have to be checked by eye all the same.
- 2026-12-28: What is drawn over a take is named after the take and not after its shot. Why: two shots that go on in one take have one light, and
  another pick has none until somebody has looked at it.
- 2026-12-28: The approval of the edit holds the light too, by what is in its files. Why: a beam that moves is another picture, and it was the cut that
  was approved. Without any light the seal is what it was, so that the approvals of finished episodes hold.
- 2026-12-28: A flash or an impact belongs to the first shot that reaches its beat, and a flash goes on after the cut. Why: a blow is seen once, and a
  light that stops dead at a cut shows the cut.
- 2026-12-28: In a fight the beats say who is ahead, and each side has to be, twice at least. Why: Harsh asked for fights that go to and fro and last
  longer ("fight doesn't end this fast, so let's replicate real scenario of real fight"). A script can't judge a fight, but it can count its turns.
  Up to 20 seconds a fight needs none, and `one_way` says why another one has none.
- 2026-12-28: Whoever helps against the threat is on one side with the hero. Why: a friend who steps in turns the fight as much as the hero does.
- 2026-12-28: The request for a clip says that feet never slide, unless its own words have somebody pushed, slipping or falling. Why: a shove would
  have been asked for and forbidden in one breath. Not tried on a paid take yet.
- 2026-12-28: An episode can have a limit of its own, by its folder in `production.json`, and the show's budget holds for the others. Why: Harsh sets one
  at the start of each episode, and one figure for all would either stop a finished episode's next Short or let the new one spend too much.
- 2026-12-28: A limit for an episode that doesn't exist stops every paid call. Why: with its folder written wrong, the episode would go on with the
  show's higher limit, and nobody would know.
- 2026-12-28: A place can have palms: a bare trunk, and leaves at the top only. Why: a grove of round trees hides everyone who fights in it.
- 2026-12-28: Whoever stands on a spot given in numbers is said to be at the nearest one that has a name. Why: in a long fight hardly anybody stands on
  a named spot, and the map and the pages said nothing of where they went.
- 2026-12-28: Poses change half-way between two beats, but those of a blow or a flash only just before it. Why: in the first long fight every kick
  was seen a second before it hit.
- 2026-12-28: A thing that moves, such as a tree that falls, is in the cast, and its face is "none". Why: only what is in the cast can go anywhere,
  and a model was about to be asked for the tree's expression.
- 2026-12-28: The captions of the rough cut stand in the corner where they hide the least of anyone, and a face counts most. Why: they lay over the
  very people whose doings were to be judged.
- 2026-12-28: In a place with many beats the steps are drawn on several maps, a few shots on each. Why: sixty beats of a fight on one map were a
  heap of numbers.
- 2026-12-28: In the table of a fight, whoever is ahead of the threat at some time stands on the side of the hero. Why: one hero was knocked down and
  another fought on, and the page had nothing to say of that side for seven shots.
- 2026-12-28: The page of the rough cut has one list of questions, and only counts the poses and the cameras that wait to be painted. Why: it is
  answered from a phone, and a hundred lines stood between the film and the shots.
- 2026-12-29: In a take, two who touch are measured beside each other, and flagged at more than 20%. Why: when the camera moves in, everybody gets
  bigger, and one size by itself can't tell that from a boy who has grown. Two who touch are as far away as each other, so between them the camera
  cancels out. That is Harsh's rule, and his figure. On two takes made for the test, one of a boy who grows and one of a camera that comes
  nearer, the check from before said the same of both.
- 2026-12-29: Every piece of a take is measured by itself, in the take's own seconds, every half second and at its cuts, and the best of three looks
  in a row counts. Why: a take can be right in its wide piece and wrong in the close one, nobody sees what lies between the two, and one blurred
  picture isn't a fault.
- 2026-12-29: A pair is held against the start still, and if it doesn't fit that, against the end still, both of them always against the same one. Why:
  someone who lies in the first picture and stands in the last changes in height without growing. Mixed, one from the first and the other from
  the last, nearly anything fitted.
- 2026-12-29: If a height says too big and the area says too small, neither has grown: one of them has moved. Why: a stretched arm and a crouch did
  that in takes that were right.
- 2026-12-29: Two touch if the beats say so, and also if the map puts them side by side and they meet in the picture. Why: many blows and rides stand in
  the plan as places, not as a contact.
- 2026-12-29: The last bit of somebody who is going behind a door or another person isn't measured, nor are specks of a colour. Why: a child who had
  nearly gone inside was called too small beside the giant, and grains of bark made an animal as tall as the tree.
- 2026-12-29: Somebody may have a key colour that they share with things around them, if `unkeyed` says so, and it counts only beside whoever they
  touch. Why: without any colour no pair with them could be measured at all; counted everywhere, it said dozens of times that they had vanished.
- 2026-12-29: What has happened to somebody stands in the beats under their own id, and stays until a beat says something else. Why: written once in a
  sentence it was gone after the next cut, and written into every beat it would be forgotten in one.
- 2026-12-29: The requests for stills and takes say it by themselves, and so does the change of one thing in a take, or its sharp version. Why: each of
  those is a new take, and whatever isn't asked for again can be gone from it.
- 2026-12-29: It isn't part of what the beats and the layout seal. Why: it moves nobody, the pictures that show it are approved themselves, and a plan
  that is already being filmed can still get it without all its approvals falling.
- 2026-12-29: Nothing measures dust. It is listed beside every picture, for the eye. Why: it has the colour of the ground, and of skin in the shade; a
  check that guesses would be trusted.
- 2026-12-29: The takes have a page of their own: the film, and each shot beside its start still, with a moment of every piece. Why: they were judged
  from the film alone, at full speed, and there a boy who grows for a second and a coat that is clean again go by unseen.
- 2026-12-29: That page shows what the checks found as a number at each shot, to be opened. Why: a phone would have shown a hundred lines before the
  first picture.
- 2026-12-30: The moment at which one beat takes over from the one before is worked out in one place (`moves.Way.turns`), and the light goes by it.
  Why: it was worked out twice, with two roundings. In a real fight a beam began at 0.65 seconds by the one and a hair later by the other, and
  the light tool stopped with an error, which would have kept the gate of the edit shut. The light in the beat of a blow stopped it as well: the
  rough cut has that beat only from just before the blow, and the light was looked for from half-way on.
- 2026-12-30: Of the faces in `cast.json`, the approval of a layout holds those that the episode's own beats show, and no others. Why: a character
  is in many episodes, and the pack shows only the faces that this one needs. When two episodes were joined, each one's new faces of the same
  boy ended the approval of the other's layout, though not a picture of it had changed.
- 2026-12-30: A layout that was sealed the old way, with every face, still holds, and is sealed the new way when the next approval is given. Why:
  the person shouldn't be asked for a yes again because a tool has changed. The new seal is written only at a moment when the old one is found
  to fit, so it can't cover up a change.
- 2026-12-30: An episode can have a `cast.json` of its own, and what stands there of somebody goes before the show's. Why: two episodes made at the
  same time had each drawn a face called "determined" for the same boy, and each finds him by another blue, because other things stand around
  him. One file can't hold both, and whichever had given way would have lost its approval or its measurements.
- 2026-12-30: A line about somebody whom the show's cast doesn't have is refused in it, unless it is a whole entry with a sheet. Why: with the name
  written wrong nothing would happen, and nobody would know.
- 2026-12-31: The edit may show earlier takes in the place of planned shots (`picks.instead` in `takes.json`), and the plan and every approval before
  the edit stay as they are. Why: the person liked a fight of the first test better than the one that had gone through all the stages. Written into
  the plan as if they had been staged, the old takes would have failed the checks of the beats, the layout and the rough cut, rightly, and either
  the checks or the record would have had to be bent. What the person did decide is a matter of the edit, and is recorded as that.
- 2026-12-31: Such a stretch lasts exactly as long as the shots that it replaces, and plays at the speed it was filmed. Why: nothing after it moves,
  so the approved timing, the sounds and the music hold; and whoever wants another length changes the plan, which is a decision of its own.
- 2026-12-31: "why" is required, and it is shown wherever the stage is shown. Why: a film that shows something else than its plan has to say so, and
  who wanted it, or the next session puts it "right" again.
- 2026-12-31: A shot with a line, a wordless voice or a look can't give way to an earlier take, and neither can one that the next shot goes straight
  on from. Why: nobody has needed it yet, and it is refused with a plain sentence, not half done.
- 2026-12-31: Seals that were given before this hold. What an approval of the edit holds changes only for an episode that has such a stretch, and
  then it holds the old takes' own bytes too. Why: a person isn't asked for a yes again because a tool has changed.
- 2026-12-31: A film's shape is said once, in its plan (`settings.aspect`, 16:9 or 9:16), and the layout draws and measures everything in it. Why: a
  wide film with an upright cut and a film that is made upright are two things. The first has a frame inside the frame, the second has one frame,
  and every size, crop and check goes by its width.
- 2026-12-31: In an upright film the middle of a face, with a little for its edge, and the place of a blow stay out of the bottom 25% and the last
  15% at the right. The two shares can be changed in the layout ("clear"). Why: the place it is shown in puts its buttons and its text there, and
  gives no exact measure of them, so the first is what the person asked for and the second is chosen.
- 2026-12-31: A stand-in may borrow a picture that the show has, turned over or drawn on. Why: a boy who hangs upside down with butter in his hand
  can't be judged in ovals and lines, and a sheet for him costs money that isn't approved yet.
- 2026-12-31: A shadow over somebody is drawn lighter on them, and falls on the ground at their feet too; a light that comes out of a face is drawn
  as a veil over it. Why: in both the rough picture hid the face, which is what the picture was about.
- 2026-12-31: The outline of a shadow has at most 3000 rows. Why: one that lies right at a camera's feet asked for a picture of 160,000, and the
  check stopped with an error.
- 2026-12-31: The edit can show a finished film, or a stretch of it, as a shot (`film`), at its own speed and with its own sound, which may ring on.
  Why: a video is built around a scene that was finished and approved first, and it should come in untouched. A take's sound is mirrored where it is
  short, and faded over its cut; a finished film's isn't.
- 2026-12-31: Such a film must have the shape of the new one, or it is refused. How a wide film is framed for an upright one, shot by shot, stays
  with the show for now. Why: a crop from the middle would be the easy way, and cuts off whoever stands at the side. One show has done it once; a
  tool for it can come when a second one needs it.
- 2026-12-31: A rough cut isn't out of date when the bytes of a film in it change, only when its place in the plan does. Why: some of its shots may
  be filmed again after the approval, as every take is.
- 2026-12-31: A rough film that is upright is 720x1280, and the finished one 1080x1920. Why: the first is watched once on a phone and sent there,
  the second is what is posted.
- 2026-12-31: In an upright rough cut what we hear is written below the shot's number, in short rows, and all stand-ins share one caption. Why:
  there is no room beside it, and two lines about what isn't painted yet pushed out what everyone does.
- 2026-12-31: A sheet is wide, 16:9, whatever shape the episode has, on the API route and on the cards; `sheet_aspect` in the show's cast file makes
  one another shape. Why: several views stand beside each other on it, and an upright episode would have squeezed them into a narrow picture.
- 2026-12-31: In an animatic a camera that moves in glides over the start still for seven tenths of the shot, then melts into the end still. A camera
  that goes back, or leaves the picture, still cuts. Why: a cut in the middle of a camera move hides what the animatic is there to judge, its pace,
  and what lies outside the start still isn't painted.
- 2026-12-31: How far it glides is measured on the two stills, along the way the layout gives. Why: in one show the layout's way was right for whoever
  stands near, but the painted house behind them grew less, so the picture jumped back when it melted.
- 2026-12-31: `--scratch` lets a computer say the lines that aren't recorded yet, English only, and the tool names each one. Why: how long a line
  takes decides the length of its shot, and nothing is recorded before the sound stage.
- 2026-12-31: `assemble.py --review --scratch` lets a computer say the English lines that have no recording, as the animatic does. Why: small takes
  are judged as a film with its pace, and the lines are only recorded at the sound stage. It needs `--review`, and never becomes a pick.
- 2026-12-31: A take is booked at what its reply says was used, as a still already was. Why: the price by the second leaves out what is sent and what
  the model thinks. One take thought for $0.59, and a budget that doesn't see that isn't one.
- 2026-12-31: Someone who is out of sight in both stills of a shot isn't measured in its takes; only what is twice as big as anything in their colour
  in those stills counts as them, and is said to turn up. Why: a door in the hero's blue was called the hero in shots he isn't in.
- 2026-12-31: Whose face lies in the lower half of the file of their pose hangs upside down, and has their head at their bottom. Why: a closer piece
  that shows it was said to cut it off.
- 2026-12-31: A shot that shows a finished film lists that film's own cuts ("cuts", in its seconds). Why: the edit's check held every one of them for
  a fault. A listed cut that isn't seen is a fault too, so the list can't hide a wrong film.
- 2026-12-31: The checks of the sound and the final stage set the film's shape from the plan first, as making the film does. Why: the first upright
  film to get there passed when it was made, and its own stage then called the upright films inside it another shape.
- 2027-01-01: A hidden person's colour that somebody else in the picture has on their own sheet or faces is no proof that the hidden one shows. Only
  the colours nobody else there has are; without those it goes to the eye. Why: a close-up of a monster's yellow eyes was called the yellow cloth of
  the hero inside it, and a stage that was right could not be approved.
- 2027-01-01: The request for a take whose shot has a "size" says who changes size, instead of "Everyone keeps their size". Why: a shot in which
  somebody grows asked for that and for its opposite.
