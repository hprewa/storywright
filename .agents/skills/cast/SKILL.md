---
name: cast
description: "Make and keep the reference sheets for a show's characters: how they look, every face they will need, and every pose, so that every shot draws them the same. Use before the first shot of a new character, when a story needs a new face or pose, or when a face drifts."
---

# Cast

**In:** the show's style line, a style reference (an existing sheet, or the game's hero sheet),
and a one-line look for each character.
**Out:** `cast.json` in the show's repo and one sheet per character in the show's Drive folder.
**Approved by:** Harsh, sheet by sheet.

## Routes

The `cast` route in `production.json`: by hand, give the person the sheet prompt and the style
reference to run on their subscription; by API, send the same prompt and attachment to the image
model and save the result. Either way the sheet is approved before any shot uses it.

In an episode made in stages a new sheet is paid for only once the rough cut is approved (skill `roughcut`). Until then whoever is new
stands in the layout in plain shapes, at their true size, so the story can still change without a sheet going to waste.

## Steps

1. Write each character's look in one line: age, build, face, hair, clothes and colours, one
   detail people remember them by.
2. By hand, `python3 tools/cards.py --sheets SHOW_DIR SHOW_DIR/episodes/NN-slug` writes a card for each
   sheet the episode still needs; send them to Harsh with the pictures to attach. The usual prompt:
   "Character reference sheet for <name>, <look>, in exactly the same art style as the attached
   sheet: <style line>. Front, three-quarter, side and back views, full body, plain light
   background, the same layout as the attached sheet. Not a photo, not realistic, no text."
3. Check the sheet that comes back against the look line and the style reference. If it looks
   like a photo, add "flat cel-shaded cartoon" (in a 3D look, "hand-sculpted animated film character")
   and try again.
4. Record it in `cast.json`: id, name, sheet (its Drive path or name), look, voice.

## Every face and pose, before it is needed

A model asked for an expression in words invents one: a menacing monster told to look surprised became a goofy cartoon bird.

- **Expression sheets.** List every face the beats name (`face`), and draw each on a sheet made from the character's own: the
  same head at the same angle, a few faces to a sheet, and nothing else changed. One person to a sheet: three children asked for
  in one picture came back as twins. Say what must stay: a threat that is shocked is still a threat. Cut each face out to a
  picture of its own, and name it under `expressions` in `cast.json`:
  `{"shocked": "cast/faces/giant_shocked.jpg"}`. Harsh approves them like any other sheet.
- **What is so in one episode only** goes into a `cast.json` in that episode's folder, with the character's id and only what differs:
  `{"cast": [{"id": "giant", "expressions": {"shocked": "cast/faces/giant_shocked_2.jpg"}, "unkeyed": null}]}`. It goes before the show's; `null`
  takes something away. It is for two cases: another episode has a face of the same name on another sheet, or other things stand around
  somebody there, so that another colour finds them (`tools/scale.py measure SHOW_DIR PICTURE EPISODE_DIR` tries it). All else belongs in the show's.
- **Poses.** One picture for each pose the beats name, on a plain background, whole, in the view the camera has.
  `tools/layout.py cut` takes it off its sheet (skill `layout`). Two poses to a sheet came out well; eight didn't. Say where the
  camera stands and what they hold: a view from behind needs a drawing of its own.
- **A key colour,** so that tools can measure them: a colour nobody and nothing near them has (`key`; the header of
  `tools/scale.py`). Try it with `tools/scale.py measure`, on a rough frame too: in the shade a colour is darker. If there is
  none, say why in `unkeyed`; then they are checked by eye. If they share theirs with something around them, like a dark coat among
  dark trunks, give them both: the colour is good enough to hold them against whoever they touch.
- **A changed form is made from their own sheet.** Whoever turns to gold or light, or is set free as something else, gets an entry of their own
  with the first sheet in `sheet_refs`. The words say what changes, and that all the rest stays: the head, the ears, the build, the size.
  Lay the two sheets side by side before anything is made with the new one, and ask whether a child would know that it is the same one.
  From words alone it comes out as a different creature.
- **What a painter gets wrong about their clothes** (`wears`): someone who looks like a famous figure is given their jewellery. Say what
  is there, "bare arms and bare wrists", and every still is asked for it (the header of `tools/keyframes.py`).
- **Marks:** the small things that make them who they are, such as red eyes (`marks`; the header of `tools/takes.py`).

## A second look

To take a cast into another look (a game's 2D art into a 3D film look, say), leave the first entries alone
and add new ones:

- `sheet_refs`: the character's first sheet, or a clean copy: a plain grey background, no colour swatches.
- `sheet_prompt`: "Turn this character into ... Keep the design exactly: ..." and then every part by name.
- `sheet_aspect`: only if the sheet should not be wide (16:9), such as a tall sky for an upright episode: "9:16".
- One picture per entry. The four views come first. Close-ups of faces, or a pose with the wings spread, are
  a second entry that attaches the first one's picture.
- Characters who are new to both looks attach a finished sheet in the new look, for its style and build.
- A place that shots must match gets an entry too, with nobody in it and the light it has all episode. Another view of it is made
  from a flat sketch, drawn from the map, and the painted wide view.
- Check each sheet against its first-look source part by part before it is used.

## Rules

- **Keep the show's look.** Look for every character, place and pose in the show's `cast.json` first, and use the sheets that are
  there. A sheet in another look is made only after the person has said, in answer to a plain question, that they want a new
  look (skill `director`, "Keep the show's look").
- One sheet per character and look, made once and reused for every episode. Never redraw a character
  for one shot; change the shot instead.
- A character shared with a game uses the game's own sheet as the style reference.
- Real people are never cast.
