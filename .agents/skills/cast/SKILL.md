---
name: cast
description: "Make and keep the reference sheets for a show's characters, so every shot draws them the same. Use before the first shot of a new character, or when a face drifts."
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

## A second look

To take a cast into another look (a game's 2D art into a 3D film look, say), leave the first entries alone
and add new ones:

- `sheet_refs`: the character's first sheet, or a clean copy: a plain grey background, no colour swatches.
- `sheet_prompt`: "Turn this character into ... Keep the design exactly: ..." and then every part by name.
- One picture per entry. The four views come first. Close-ups of faces, or a pose with the wings spread, are
  a second entry that attaches the first one's picture.
- Characters who are new to both looks attach a finished sheet in the new look, for its style and build.
- A place that shots must match gets an entry too, with nobody in it and the light it has all episode.
- Check each sheet against its first-look source part by part before it is used.

## Rules

- One sheet per character and look, made once and reused for every episode. Never redraw a character
  for one shot; change the shot instead.
- A character shared with a game uses the game's own sheet as the style reference.
- Real people are never cast.
