# Lessons for making shots

What making real shots has taught, dated. Read it before writing prompts, and add to it when a
take teaches something new. Copied in part from Ludwright's animation lessons
(`spikes/ai-animation/LESSONS.md` there), which were learnt on game moves.

## Story across the cuts

From Harsh's review of a first fight test (25 Dec). Every shot had passed on its own; the story broke between them.
Watch every cut at full speed, not just each shot on its own.

- **The threat is on screen before the hero reacts to it.** The test opened on the hero's leap, while the monster
  hung in the air doing nothing. Begin with the monster going for someone, then the hero seeing it, then the leap.
- **Put cause and effect in the same shot wherever possible.** The shield went up in one shot and the blow fell in
  the next, so for a second he was holding off nothing.
- **The threat is in every fight shot:** its head, legs, a wing, its beam or its shadow. It was missing from four of
  twelve. Name it as the plan's `fight`, and `tools/episode.py check` finds the shots that leave it out.
- **A move that carries across a cut keeps the same direction, speed and arc. If that doesn't work, make it one
  shot.** A leap filmed as two shots hung at the roof's edge, then came in from the side on the ground.
- **In a fight, every beat says what the opponent does as well as the hero.** It advances when it is winning, strains when it is
  losing, and reacts when it is hit. In one fight it reared up once and then stood and fired like a fixed cannon: a boss that only
  stands and fires reads as a machine. (28 Dec)
- **Don't show the same action twice from two sides.** He ran in with the camera behind him, and then ran in again, seen from inside.
  Each take was right, and the cut made him do it twice. (28 Dec)
- **A fight goes to and fro, and takes its time.** Harsh sent back a story whose fight was over after one good idea: real ones don't end that
  fast. Let the lead change hands several times, each turn coming out of the one before, and give the fight half of the film or more. The
  beats say who is ahead, and the check counts it. (28 Dec)
- **Take the moves from real fights.** The two size each other up, fake, and miss more often than they hit. They grab, shove and fall, and
  getting up takes a moment. Someone heavy can't stop at once, and that is the smaller one's chance. Nobody is caught by the same trick twice.
  They tire, breathe hard, and stay as dirty as they got. And it ends on a slip or an opening, not on one more blow that is somehow bigger.
  (28 Dec)
- **Cut a fight fast, and let it rest once.** Short shots between each blow and whoever reacts to it, a calm moment held long, and never an
  even beat: so Harsh asked, after a fight of 55 seconds in which only four cuts could be seen. Within a second after a blow there is a cut,
  most pieces last two seconds at the most, and one is held for three or more. The approval of the beats asks for it. (28 Dec)
- **Film an exchange as one take, and cut it in the edit.** A take costs at least three seconds, and each has a second more at both ends.
  Five pieces of a second each are 15 seconds of video when they are filmed one by one, and 7 as one exchange. (28 Dec)
- **Draw the light of a fight in the edit, and film the fight without it.** Beams that a video model made were others in every take, changed
  their shape within a shot, and hit a moment too late. Drawn in code they cost nothing, come at the very frame, and are alike on both sides
  of a cut. Harsh saw one shot of a fight made this way and made it the rule. The rest of the picture has to answer the light: it gets a
  little darker, and whoever is near takes on its colour. (28 Dec)
- **State doesn't carry itself.** Dust, damage and tiredness written into the story vanish from the pictures, because each take starts from its
  approved still and the model adds no lasting dirt on its own. Put the state into each start still from the moment it happens, or add it in
  code over the takes, and check that the picture shows it. (29 Dec)
- **Someone who is grabbed or swallowed is either fully hidden or fully visible, never half in.** But don't hide the bite in
  the cut: in the second test that looked as if he had vanished. Show it in a quick close-up of its own, which starts with him
  whole between the open jaws and ends with them shut.

## Stills first, then motion

From Harsh's review of a second fight test (25 Dec). The story now read; it still looked made by a machine. Every fault had
one cause: each shot was made in one step, from words and a sheet, so nothing held where everyone was, how big they were, or
how one shot ended and the next began. SPEC.md ("Stages") is the cure, and these are the faults it is for.

- **Show the place first.** The film opened on the monster about to land, with the hero nowhere in sight. The next shot had
  him on a roof, as if it were another scene. One wide picture has to hold them all, or something must tie the two views
  together, such as a shadow that passes over both.
- **Fix sizes in metres, not in words.** The hero changed size from shot to shot, and after one cut he was as big as a hut.
- **Show the moment they touch.** He vanished in a puff of dust, and nobody saw the bite. Dust or a cut may hide what comes
  after the contact, never the contact.
- **A somersault in the air looked unreal.** Split such a move: a flash that the edit draws, a cut inside it, and then he lands.
  The eye fills in the rest. (Still to be proved in a finished film.)
- **A face asked for in words is made up.** "Surprised" turned a menacing monster into a comic bird, halfway through a shot.
  Draw every face on a sheet first, and say what must not change: the shape of the head, the colour of the eyes.
- **Watch what everyone else is doing.** The hero smiled while children were being attacked, and stood idle just before he
  was eaten. Give everyone a face and a pose in every beat. The next plan still had him smile, with the monster at his back:
  `tools/episode.py check` finds a smile now, but not someone who stands idle.
- **Say where each prop is, in every beat.** A flute wandered between his hand and his belt.
- **A take slows down at its end.** Ten cuts of eleven landed on an almost still picture, so the film kept stopping and
  starting. Film a second more at both ends, and never use the last one.
- **Every take comes with another sound.** The level jumped by 3 dB or more at six cuts of eleven. Leave that sound out, and
  lay one bed under the whole film.

## The layout

From Harsh's review of a first layout (26 Dec), and from putting it right.

- **Cuts at an even beat look machine-made.** Seventeen shots, none longer than two and a half seconds, came at a steady one to two
  seconds. The same beat had made the film before it feel that way. Let some shots run: the threat's slow arrival, or the clash in one long
  shot. `tools/episode.py check` finds it now.
- **Do it the way the real animal does.** A beak that shuts round a boy who stands on the ground looks fake. A heron grips
  its fish, lifts its head, flicks the fish up and swallows it, and each of those can be a picture.
- **A giant makes the hero a speck.** Beside a threat ten times his height the hero was often under a tenth of the picture's height
  in the wide shots: too few points to keep his face. Take the widest shot first, and bring the giant down until the hero is big
  enough there. At seven times his height it is still a giant.
- **What is far off can seem to touch what is near.** The monster stood out over the river, and in the picture its head lay right
  beside the hero on the roof. The check compares how far away they are now. Where it can't be helped, let only its shadow show.
- **Light the cut-outs like the place.** Lit from the front, before a low sun, they looked pasted on. Now everyone's front lies in
  shade, the light falls on them from the sun's side, and long shadows fall towards the camera. Keep that light thin on legs and
  beaks: as broad as elsewhere, it covered them.
- **A pose can contradict the plan.** The beats had the prop in the hero's hands, and his cut-out had it at his belt, in the very shot
  meant for the thumbnail, on a page that Harsh had already been sent. Every pose says what its picture holds now (`props`).
- **Don't ask for the face of someone who is seen from behind.** The request for one shot sent the hero's face along, though the camera
  stood at his back. A pose that shows a back says so (`back`).
- **A picture of only a part of a moment needs words of its own.** Nothing but the monster's shadow was to pass over the hero, and the
  request said that the monster flew low over the river. A model paints whatever is named. The shot says now what its picture shows
  (`shows`), and the check finds the names of whoever isn't in it.
- **Read every request before the first one is paid for.** They cost nothing to print, with the rough pictures in place of the
  stills to come (`tools/keyframes.py ... --rough`). That is how the last three were found. Looking at the pictures alone had
  missed them all.

From Harsh's second review of that layout (26 Dec), and from putting it right. The order, the places and the sizes were right by then;
what was left was whether a picture sells its moment.

- **A grip needs air.** The jaws were shut and lay in front of the boy, and it read as a near miss. What makes it a grip: jaws open as
  wide as his waist is thick, the boy folded over the lower one, and clear air under his feet.
- **Against the light means the whole picture.** Only the monster had been painted black, in a yard that was lit as usual, and there was
  no sun: it read as a black bird. Now a camera is against the light, not a person, and the check wants the dark and the sun in it.
- **Put the sun where the picture needs it.** From near the ground a low sun stands behind a giant's ankles. Give that camera a sun of
  its own. Or go far off with a long lens: then the giant's head reaches the sun, and the yard still looks the same size.
- **From above the hero's head, a giant steps back.** The camera has to be near the ground for it to tower.
- **The picture that sells the film needn't be in it.** The shot was right for the story, and showed the hero's back. The thumbnail is a
  still of its own now, from the same moment and place, with his face to us.
- **An even pale line round someone is not light.** It was meant as the sun's bright edge, and looked like scissors. Light comes from one
  side, is strongest there, fades into the shade, and never reaches the far side or the underside. Ask a painter for light that falls on
  everyone, not for a bright edge.
- **A model paints the best-known corner of a place.** Asked for the small far hut, it painted the near one, with its garland and its
  pots, since that one is large in the picture it was given. Hold every painted place against the map.
- **It won't darken a place much.** Asked for the yard as one dark shape against the sun, it painted the sun and still showed every
  colour of the hut. Darkening the finished picture by hand costs nothing.
- **A rough collage is the best way to ask for a contact.** The figures pasted together at their true sizes, and one request: paint this
  boy anew, as one whole boy, at the same place and just as small. The grip was right at the first try, and so was the next one.

From Harsh's third review of that layout (26 Dec), and from putting it right. Both faults had been in it from the first pack.

- **If a Short will be cut from it, look at the cut in the first layout.** The brief asked for the action in the middle third, and nobody
  had drawn what an upright cut keeps. In eight of seventeen shots, and in the thumbnail, it lost the hero, the threat or a face. The check
  measures the cut now, in the layout, the stills and the takes, and the page to approve shows every picture cut that way.
- **For two who are far apart, put one in front of the other.** The camera goes low behind the hero, and the giant stands over him: both
  fit a tall, narrow picture, and the giant towers in the wide one too.
- **Hold the beats against the show's bible, not only against the brief.** The brief had the monster burst, and the bible lets nobody die on
  screen. It stood in the notes as an open question through three packs. Settle it before the beats go out, say how, and ask about it by name.
- **A grip has two sides.** The lower jaw was right, and the upper one floated behind his head: he looked scooped up. Look at each half of
  whatever holds somebody, and see it touch.
- **Right in front of the sun, dark is right for one figure alone.** It fails anywhere else in a sunny yard (above). Leave it a third of its
  own colours, so that feathers and eyes still show, and let the light round it end above its feet: a pale line there made it float.
- **Colour the finished picture by hand for another light.** The sky went from orange to blue in the middle of one swallow. One copy of the
  painted wide view, turned to amber, serves every close view cut from it: no place moves, and it costs nothing.
- **Let the light turn in a shot, not at a cut.** Then something on screen can cause it, such as a shadow that falls over the hero.
- **A shadow that tells something needs a shape and a clear edge.** A soft dark patch is only a stain. If the painted roof ends further
  out than the one on the map, trace its edge, or the light lies there right beside the shadow.
- **For a new state of someone, send a flat picture of the pose.** The monster set free came out right at the first try: its own sheet, and a
  flat drawing of the pose with its glow turned gold, "only for the pose, the calm face and the sparks".
- **After every change to a layout, read the requests again.** The picture before was said to have "the same light", though it had turned.
  The black sheet still went along with the monster that had become light. And close views without a hut in them said "door shut".

From Harsh's fourth review of that layout (26 Dec), which approved all of it but one picture.

- **Look at a rough figure as one body.** To get the grip right, the boy was put together from parts: his body hung upside down, and his
  head sat on it the right way up. Each part was right, and nobody can bend like that. A painter copies it, or makes up a cure of its own.
  Before a guide goes out, ask whether a person could hang like that, and follow the line from the head to the feet.
- **Change only what was wrong.** The hang in the pack before had been fine, and only the upper jaw was too high. Redrawing the whole
  grip put right one thing and broke another.
- **Don't ask a video model to turn the light.** It has to repaint the place while it moves the people. Film the shot in one light, and
  put the other one on in the edit, with a look that comes in on the shadow that causes it.
- **Try a look on faces and skin, not only on the sky.** A look that makes a pale sky amber did the same to pale blue skin. Leave out what
  is clearly blue, and hold the graded picture beside the first one of the next shot.

From Harsh's look at the finished cut (31 Dec), in which the clash of the two lights was weaker than the one of the first test.

- **A frame that makes a fine thumbnail can be dead as a shot.** The new clash was one long shot from behind the hero, with the monster dark before
  the sun: a strong still, and in motion a back and a monster that hardly stirred. Measured, 5% of the picture changed from one frame to the
  next, against 14% in the older one. For every shot that is held, plan what goes on changing in it, and measure that against the version before.
- **Two powers that push against each other are filmed from the side, with both faces in the picture.** Then both strain, the place where they
  meet goes to and fro, and everyone sees who is winning. From behind one of them there is only one face, and it is far away.
- **Light that is drawn over a take has to fall on people too.** Thin beams laid over a take left the faces, the ground and the smoke as they
  were. The older ones were thick and lit both faces, and that made them strong.

## The rough cut

From playing the layout of a finished episode as a film, in code (28 Dec).

- **Write down what everyone does, and why the camera moves, before anything is painted.** The plan of that episode had no place for either,
  in any of its fifteen shots. Played as a film, a shot shows at once who only stands there, which its stills never did.
- **A camera that goes past the edge of the painted place shows at once.** It did in four of the fifteen shots. A video model makes that part
  of the place up, so move the camera less, or have a wider picture made.

## Checking pictures by script

- **Compare shapes, not colours, to find a cut.** Two shots of one place share their colours, and a white flash changes every
  colour and no shape. (25 Dec)
- **Compare with what the layout shows, not with a number.** A check for "red eyes" asked for six red points. The comic bird
  had eight: a red speck in each white eye. The approved layout showed 1,451 there. (25 Dec)
- **Try a check on the film that went wrong.** That one passed its own tests, and let through the very picture it was built
  for. (25 Dec)
- **A plan can claim what its picture doesn't show.** Two shots of a layout said that the threat was there, by its beam or its
  feathers, and neither was drawn. The check had only read the words. Where there is a picture, check the picture. (25 Dec)
- **Try it on pictures that are right, too.** On a layout's own rough frames the size check called eight things wrong: a golden
  dome and a shadow change everyone's colours, and loose feathers look like the bird they came from. Such people are listed
  for the eye now. (26 Dec)
- **Measure one colour that nobody else has.** Someone whose colour is also the grass's, or who is hidden behind others,
  can't be measured. Let the check say so, and look at those by eye. (25 Dec)
- **Set that colour on a picture lit like the scene, not on the sheet.** In the shade half of a boy's clothes fell out of its range,
  and he measured up to a quarter too small. (26 Dec)
- **Make a still as small as a take before comparing the two.** A thin arm loses more of its colour in a small video than in a big
  still, as if it had shrunk. (26 Dec)
- **Ask who is really in the picture.** The box round a cut-out has empty corners: a monster counted as there by the air under its
  wing. And where only its shadow showed, its colour was looked for in the roof. (26 Dec)

- **A real take has the face somewhere else than the plan.** In the first one that was cut into closer pieces, as a try, the monster's head was
  a third of the picture higher than planned, and the piece meant for it cut it off. `tools/takes.py` finds that for whoever has a colour of
  their own. For the others, look at every closer piece. (28 Dec)

## Stills (the image model)

- **Say "animated", every time.** Without it, a new character came back as a photo of a real
  person. The style line now says "stylised 2D animated cartoon, not a photo, not realistic", and
  a style reference is attached. (24 Dec)
- **Attach the reference sheet of everyone in the shot.** Faces drift between shots without it.
- **One subject per image.** A sheet of eight poses came back with four of them wrong.
- **Choose the view once.** Asked for side-on, the model drew three-quarter anyway; plan shots
  around the view it draws well instead of fighting it.
- **Check arms and legs.** The model often swings the arm and leg on the same side together.
- **Name every loose part** (hair, scarf, feather, prop) and where it is, or it moves or vanishes.
- **Ask for the build as well as the style.** With only "the same art style", one adult came back with
  a realistic body beside big-headed characters; "copy its cartoon proportions exactly" fixed it. (24 Dec)
- **Exact counts don't hold.** Asked twice for seven serpent heads, the model drew six, then five.
  Choose the count it draws the same in every view, and write that into the look line. (24 Dec)
- **Dress the extras.** "Two guards" in an ancient prison came back in modern police uniforms. Give
  everyone without a sheet their period and clothes. (24 Dec)
- **Say eyes open or closed.** A child "lying under a quilt" was drawn asleep, and a king "looking up"
  had his eyes shut. (24 Dec)
- **Make the first still of a place, then attach it** to every later shot there. The room matched down
  to the pots on the shelf. (24 Dec)
- **The sheet doesn't carry every part.** With the sheet attached but the hair bun and feather not
  named, a still came back without them. Name each one in the prompt as well. (24 Dec)
- **Never name what must stay a secret.** A python that lay as a hill with a cave was named in the request, and a small snake came
  back in the cave. The request now calls it a hill (`disguise`), and its sheet stays out. (26 Dec)
- **Keep what was right when you fix what was wrong.** A fix of two faces also took the patch off a calf and put a shawl on a boy. The
  two tries line up, so take only the faces from the new one, with a soft edge. It costs nothing. (26 Dec)
- **Say "nothing modern".** Asked for lamplight in an ancient hut, the model hung glass lanterns. On a
  plain wall a slip like that can be painted out for nothing; check the background first. (24 Dec)
- **A reference picture brings everything in it along.** The picture of the room already had the baby on
  the bed, so the model kept that one and drew a second in the father's arms. Attach a view without the
  part you are adding, or take the extra out with one edit. (24 Dec)
- **Edit one view at a time.** An edit asked of a whole sheet came back unchanged.
- **A prompt that mentions the forehead puts a mark on it,** even to say it is bare. Leave the word out, and zoom in
  on every new face. (25 Dec)
- **One face to a picture, from that person's own sheet.** Three children's faces were asked for in one picture, from three sheets.
  Two of them came back as twins, one of those without the red clothes that he is known by. (26 Dec)
- **A new view of a place you have:** draw it flat from the map first, everything where it belongs, and send that with the painted
  wide view. A low view and a high one came back with everything in its place. The model copies those flat shapes to the letter: a
  round hut that was drawn square came back square. (26 Dec)
- **A changed form keeps its shape.** When a character changes, into gold or light or something set free, make the new form from the character's
  own sheet, so viewers know it's the same one. Made from a prompt alone, it comes out as a different creature. (29 Dec)
- **To correct one thing, attach a close crop of it,** not the whole wide view: with that one along, half of the picture was set out
  like it. (26 Dec)
- **Count the pictures you send along.** Google's docs say that Nano Banana 3 takes up to 14 in one request, and keeps up to 4
  characters and 10 things alike. A wide shot with five characters and their faces already came to 12. (26 Dec)
- **Fix in code before repainting.** Before another try is paid for, try what is free: move, scale, crop, shade or recolour the part,
  or paste it in from another still. Repaint only what code can't fix. A paid try also changes things that were right. Two episodes
  of one show took 1.1 and 2.1 paid tries per kept still; `tools/stage.py show` counts them. (28 Dec)
- **Name only what the picture shows.** Someone who has gone indoors, a door that isn't in the view, "no dust": each is a
  word that asks for the thing. Asked for a face that was out of the picture, the model moved the camera until it had one.
  (25 Dec)

## Shots (the video model)

- **Every request names the camera's move, what it is a reaction to, and what everyone in the frame does.** Whoever isn't given
  something to do stands there, and a camera without a reason drifts. (28 Dec)
- **A hard turn of the camera melts the place, so hide it:** a bush that passes close to the lens, or a burst of light that fills the
  picture. The new view is there when it clears. (28 Dec)
- **"The camera stands still for three seconds, then glides", with who goes where,** kept everyone's size right and stopped people
  from turning up twice. (28 Dec)
- **Start every shot from an approved still** (Frames to Video). It is the strongest hold on faces.
- **The model fills the time it is given.** Ask for the length the shot needs; a 2-second beat in
  an 8-second take gets padded with acting nobody asked for.
- **The first half-second is often a hold** while the model eases in; plan to trim it.
- **It adds what the prompt forbade**: shadows, a slow zoom. Expect it and plan the cut around it.
- **It acts.** Ask for a small action and it may play it big; say how small ("a quick glance").
- **Half-circle turns and big body changes often fail.** Split them into two shots or cut away.
- **A take can redraw a character** (thinner, older, other clothes). Check each take against the
  sheet before it goes in the cut.
- **A moving camera invents what the still doesn't show.** Asked to rise along a palace's walls, the
  model grew two huge new towers. For buildings, hold the camera and move the weather. (24 Dec)
- **It can add jewellery to a character** halfway through. In flat colours it helped to say what stays bare "exactly
  as in the first frame, for the whole shot". (24 Dec)
- **A character who looks like someone famous gets their usual costume.** In the 3D look, one was dressed in the
  necklace, bangles and forehead mark of a thousand paintings, however the prompt was worded: forbidding them and
  never mentioning them both failed, and so did an edit of the finished take. A clean picture for the exact last
  frame as well as the first (`ends` in `tools/shots.py`) helped most: the first three shots made that way were clean.
  In the next seven, thin bands still came back in three. (25 Dec)
- **A giant shrinks to fit the picture.** Asked to stand up, it came back a third smaller, in the take and again in a
  still that asked for its legs "exactly as big as they are". Asking for less worked: the body stays where it is, cut
  off by the edge, and only the neck and head move. Its sheet was left out, since that shows the whole figure. With
  that picture as the exact last frame, the next take held the size. (25 Dec)
- **Sizes drift inside a take.** The stills can be right and the take still wrong: in close and medium pieces the model evens sizes out, so a
  small child's head grows to match an animal's. Where two characters touch, they're the same distance from the camera, so their sizes must
  keep the stills' ratio. Measure every piece of every take against its shot's start still with the cast's key colours, and again on the sharp
  versions, since each is a new take. (29 Dec)
- **Put the last frame far from the first.** With two poses close together, a great leap came back as a small hop.
  (25 Dec)
- **Say what the shot before left behind.** A door that was shut in one shot stood open in the next. (25 Dec)
- **Say exactly how many people there are, and count them in the take.** A fourth child came out from behind the
  hero. (25 Dec)
- **Say what has to happen first.** A door shut on the last child while he was still outside. "Only when he is out
  of sight inside does the door shut" is an order; "they run in and the door shuts" is not. (25 Dec)
- **A blow slows down before it lands.** Measured, a striking head was fastest almost half a second before it came
  to rest. Leave out frames towards the end, so that it is fastest where it hits. (25 Dec)
- **A quick snap** tells that someone was swallowed better than showing it slowly. But the jaws have to be seen closing on
  him: a cloud of dust in place of that moment looked as if he had vanished. (25 Dec)
- **Compare the last frame with the first.** A face gained a painted mark half a second in. In flat
  colours a slip like that can be painted out frame by frame for nothing, and a smeared in-between frame
  can be replaced by its neighbour. (24 Dec)
- **Keep hands clear of things.** A hand reaching into a pot was drawn passing through it, in both
  takes. Film the moment after: the hand already out, away from the pot. (24 Dec)
- **"No dialogue"** in every prompt, unless a line is meant; narration is recorded separately so
  the voice never changes.
- **No words in the picture.** Titles, captions and logos go in during the edit.

## What we hear

From the plans of three finished films (28 Dec).

- **Plan the sound with the story, not at the end.** The newest had 21 beats and a list of 16 shots, all of them about pictures, and its 61
  effects were worked out when the picture was done. Say in every beat what we hear, while it is still words, and something new each time: a
  line, a turn of the music, a key sound.
- **Few words.** The first film had 102 of them in twelve lines over 68 seconds, and each line had to be fitted and recorded again in every
  language. The newest told its story with 33 words over 89 seconds, and recording its four lines in a second language cost two cents.
  `tools/hear.py` counts them.
- **Let somebody who doesn't know what a sound is say what they hear.** A hiss that was made in code was taken for a machine gun, and a roar for
  a car.

## Voices (the speech model)

- **Check every take with a speech recogniser, better two.** They hear a swallowed word or a slurred
  name that a script on screen hides. Check the finished mix the same way. (24 Dec)
- **Echo hides words.** See the "sky" effect in `tools/assemble.py` for weight without it. (24 Dec)
- **Give a name in its own script** as well as spelled by sound: the model says it more truly. (24 Dec)
- **Listen for a name that lands near a rude word** in another language. Reword the line so the name isn't
  last, or use a longer form of the name; asking for another vowel made it worse. Check it in the finished
  mix as a phone plays it, where a name that was clear on its own can still slip. (24 Dec)
- **Trim the silence before asking for a faster read.** Asked for "about four seconds", the model still
  took five; half a second of that was quiet. (24 Dec)
- **Keep a direction short.** A note on how to say the last word made the voice stop before it. The same note
  among the plan's pronunciations did not. (25 Dec)
- **A solemn voice doesn't hear "in four seconds".** "Twice as fast as usual" took it from six to four, and it
  stayed deep and calm. (25 Dec)
- **Listen to how a name ends.** A final "sh" was first recorded as "s". Measured, an "sh" is strongest around 4 to 5
  kHz and an "s" around 8. (25 Dec)
- **Let a recogniser hear a word you know is right before trusting it on one you doubt.** Alone, a one-syllable
  name was misheard even in the best recording. (25 Dec)
- **Ten recordings a minute** is the first paid tier's limit; more are refused, at no cost. (24 Dec)

## Music and effects

- **Plan the cuts on a beat.** Shots of whole and half seconds suit 120 beats a minute, half a second each. Asked for
  exactly that, with what happens at each time, the music model kept both: the drums stopped and came back within a
  third of a second of the plan. (25 Dec)
- **The last phrase may be cut off.** The track is exactly as long as asked, wherever the tune has got to. (25 Dec)
- **A beat is easy to move by a little.** Lengthen a held note, or take out two beats where the music around them sounds
  most alike, and the big hit lands on its frame. (25 Dec)
- **Time the blows by choosing frames.** Film a second more than the shot needs, then leave frames out until each
  hit falls on the beat. Nothing is made up in between, and in quick moves a missing frame is hard to see. (25 Dec)
- **A new opening for a track that is already right:** ask for one in the same key and at the same beat, and join
  the two on a drum hit. (25 Dec)
- **A blow is felt after a blink of quiet.** Music and effects hold their breath for a tenth of a second and come back on the frame of the blow. One
  clash lay on its frame and sounded soft, because the roar before it was as loud as the clash. (31 Dec)
- **A take's own sound can be an effect.** A monster's growl and screech came out of its takes, cut loose and put on
  their frames like any other effect. (25 Dec)
- **A small speech detector finds words nobody asked for** in a take or a track, offline and for nothing (Silero).
  First let it hear a film with a narrator, so that you know it works. (25 Dec)

## Working

- **What was marked "keep" is laid beside what replaces it, at every gate, until the person has chosen.** The clash of a fight was marked
  "keep" in a first test. A review of the next layout made one long shot of it, which went through the stills, the takes and the cut, and each
  of them was approved for what it was. Nobody laid the two next to each other until the person did, and the first was "much better". What is
  approved step by step isn't approved against what it replaced. (31 Dec)
- **Keep the show's look.** An episode of a show that already exists uses the look in its bible and the sheets it has. If anything
  points to another look (a prompt, a reference clip, a look test), stop before the first paid picture and ask plainly: the same
  look or a new one? Show the look test beside a frame of the last episode, and say what a new look would redo and roughly what it
  costs. A whole painted version of an episode was thrown away after $16.73 when this was missed. (28 Dec)
- **Only a fault that breaks the story or the look gets a retake.** The rest go under "you may notice", and the person decides. (28 Dec)
- **Two to four takes.** If a shot fails twice, rewrite the shot, not the prompt.
- **Try at low resolution, finish at 1080p**, and only for shots that made the rough cut.
- **Check every cut as well as every shot.** Two good shots of the same room jumped: a child lay on the bed
  facing us, then sat with their back to us. Plan where each person is and which way they face from one
  shot to the next, and look at both sides of every cut. (24 Dec)
- **Check the file as well as the film.** The first film with dissolves was saved in a colour format (4:4:4)
  that Harsh's device refused, while every tool here, and even a desktop browser, played it. The edit now
  checks the format; after any change to how films are made, compare the file with one known to play. (25 Dec)
- **Look at the test run on GitHub after every push.** Its machine moved to a newer ffmpeg by itself. There a still kept its
  own range of light in the film, which phones may not play, and near-black turned black. Here every test passed. (26 Dec)
- **Play a game's files in the engine itself.** Godot runs without a screen (`xvfb-run`, with
  `--audio-driver Dummy`) and can record each sound bus. Compare the recordings, not the clocks: that sound
  driver runs slow, a virtual sound card adds a delay of its own, and saving a screenshot stalls the
  picture. (25 Dec)
- **Test a browser game in a browser, slowed down.** On the desktop all was well. In the browser build a slow
  machine broke up the picture's own sound, a stall of a second left the voice that far ahead, and a start
  without a tap left it seconds behind. The assemble skill has the cure for each. (25 Dec)
- **A cut sounds sudden before it looks sudden.** Let each scene's sound run on under the next, and leave
  about a second between two lines that sit on either side of a change of place. (25 Dec)
- **Plan the transitions before filming, and film a second more than the shot needs.** A dissolve uses film
  from both shots. Without any to spare, takes had to be slowed by 6 to 17%, which only calm shots can
  hide. (25 Dec)
- **Check which models are still there before writing cards.** Google's help pages took Veo 3.1 Fast and Quality
  out of Flow on 5 December 2026 and Nano Banana Pro on the 22nd. That leaves Omni Flash 1.2 and Veo 3.1 Lite
  for video, and Nano Banana 3 for pictures, which use no credits there. (25 Dec)
- **A painting attached for a place keeps the result a painting.** Asked twice to rebuild one in 3D, the model gave
  back a painting. It worked with only a finished 3D character sheet attached for the look, and the place described in
  words. (25 Dec)
- **Ask for a different build in numbers.** Characters made from the same sheet come out as twins. "Taller and thinner"
  did nothing; "four and a half heads tall, a smaller head, a long oval face" did. (25 Dec)
- **A picture costs more than its list price.** The model's thinking and the attached pictures are billed too, which
  made a 5-cent picture 6 to 7 cents. The log now takes the cost from the reply. (25 Dec)
- **Look at a picture before paying for the next step made from it.** A still with a badly painted patch became the
  start of another one before anyone had looked. (25 Dec)
- **A command that changes the plan and then spends has to stop if the change fails.** One didn't, and two takes
  were filmed the old way. Read the free dry run every time: it lists what is sent. (25 Dec) It happened again a day later: a
  picture was paid for after the script before it had crashed. Chain the two, so that the second can't run alone. (26 Dec)
- **Clean up leftovers in boxes set by hand.** A clean-up by colour alone rubbed out a prop and filled in the gaps
  beside the arms. Small boxes that follow the body, and only fill inside its outline, left almost nothing to see. Where
  even that smeared a hand, starting the shot a fifth of a second later was the better cure. (25 Dec)
- **Draw the skin on across a band instead of recolouring it.** Recolouring left traces. Taking the arm just above
  and just below the band, and sliding the two along until they meet, left none. (25 Dec)
- **Enlarge a flaw before calling it small.** "A pixel or two" at the wrists turned out to be a band in every frame.
  Look at the forehead, arms, wrists and ankles three times enlarged, in every frame that is used. (25 Dec)
- **While the camera is still, one part of a take can be repaired from its other frames:** a doorway, a corner that
  something swept across. Look at what stands there in the frame you copy from; once it was the hero's own foot. (25
  Dec)
- **Forty video requests a day** is Google's limit on the first paid tier, small trials included. Film the shots
  that matter most first. A refused call costs nothing: one that was told to wait 18 hours went through half an hour
  later. (25 Dec)
- **Two characters far apart don't fit in a 9:16 crop,** which is under a third of the picture. If a Short is to be
  cut from a wide film, plan its framing with the shots. (25 Dec)
- **Compare like with like when matching a colour.** One measure took in the floor's shadows and the other didn't, so
  the first correction went far too dark. Measure the same thing in both pictures, then look. (25 Dec)
- **Every take gets a look before it's used.** One file in a batch of twelve was a duplicate, and
  one was the wrong shot.
- **Ask a painter to finish the rough frame, not to paint a picture after it.** Asked to paint a layout "as one finished
  picture", the model moved the camera in by half. Asked to finish this frame of a film, told first what stays and then
  what changes, it kept the place where it was in every still. (26 Dec)
- **A sheet painted in daylight lightens whoever stands dark before the sun.** Leave it out of the request, and darken by
  hand what still comes back grey. (26 Dec)
- **What a rough frame leaves out or covers, the painter makes up:** a second leaf to an open door, another colour for its
  frame, a foot that hangs over the water. Compare what never changes with the other stills, and put it back from the one
  that has it right. (26 Dec)
- **Small figures come back wearing things.** "Bare neck, bare arms and bare wrists" held for the big ones; one that was 200
  pixels tall got a necklace, and others a band in the hair. Enlarge every figure, hair too, before another still is made
  from the picture. (26 Dec)
- **What strikes a see-through shield ends up poking through it.** Draw the shield's rim and light in front of it, and the
  flash at its tip; a take that starts from a pierced shield would pierce it too. (26 Dec)
- **A still that keeps its frame can be mended exactly, and for nothing.** The rough frame drawn with and without a person, a
  shadow or an effect gives the mask. (26 Dec)
- **Before the board, lay one person from every still side by side, enlarged.** In the order of the film it showed what no
  single picture did: a flute that was there, then a stub, then red, a mark on a forehead, gold in his hair. (26 Dec)
- **Light changes everyone's colours, and never their outline.** A check that measures by colour cries wolf in amber light, a
  blue glow or a gold dome. In a still that kept its rough frame, look at whether the outlines run where the layout has them. (26 Dec)
- **Look at everyone enlarged again after the last mend.** A mend can leave what a take would copy: a spark laid over an arm
  read as a thread tied round it, and a patch that was too wide broke the edge of a hand. Cover what is wrong and no more,
  with what lies right beside it. (26 Dec)
- **Look at a repair on every frame it touches, enlarged and beside the raw take.** A shoulder had been looked at on a few frames, and in motion,
  where half a second goes by unseen. The repair had made it worse: a patch of sky was coloured like skin, and a side was cut off straight. That
  stayed in every version of the film, until the final review held every frame of it against the take. (31 Dec)
- **What something hid in a drawing is missing from the cut-out.** A beak had lain over an upper arm; in the rough frame the
  arm floated beside the chin, and the picture had gone out for approval like that. Look at every cut-out alone and enlarged,
  and paint in what is missing before it is laid into a frame. (26 Dec)
- **Tell a video model what to show, never what to leave out.** "No mark on his forehead" painted one there, and "the blue boy's skin is bare"
  turned his friend blue. (26 Dec)
- **Describe a shadow as a flat patch of shade.** "A huge winged shadow glides over them" put the creature itself into the picture. And give
  each of a group their own way from start to end: three children who changed places came back as four. (31 Dec)
- **Look at the sharp version as if it were a new take.** Smoke became a snake, and eyes that shut for a moment stayed shut. Say what doubtful
  things are, and when. (26 Dec) It can add marks, jewellery, fangs or another colour. The cure is free: enlarge the small take with an
  upscaler that runs here, and put it back where the two disagree. (28 Dec)
- **To mend faces in an approved shot, send the shot itself.** Cut to its new shape and with cut-outs of the approved stills beside it, it comes back
  with the same moves at the same moments, so its sound and cuts hold, for less than half of what a new take costs. What it tells differently is
  left out: lay only the person who was meant into the approved picture. (31 Dec)
- **A sharp version forgets faint light.** A golden glow was in the small take, but not in the words that went with it, and the sharp one left it out. Name every light in the request. The enlarged small take put it back for nothing, from a cut on. (31 Dec)
- **A clip can jump to its last still in the final frames.** Lay the last 17 frames side by side: a hero shrank by half in three of them. (26 Dec)
- **Count the day's requests, not only the money.** The video model takes 40 a day, and the sharp versions need one each. (26 Dec) It also
  takes no more than 8 a minute, so send a batch in small groups. (28 Dec)
