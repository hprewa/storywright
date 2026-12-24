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
2. Give Harsh the sheet prompt for the image model, with the style reference attached:
   "Character reference sheet for <name>, <look>, in exactly the same art style as the attached
   sheet: <style line>. Front, three-quarter, side and back views, full body, plain light
   background, the same layout as the attached sheet. Not a photo, not realistic, no text."
3. Check the sheet that comes back against the look line and the style reference. If it looks
   like a photo, add "flat cel-shaded cartoon" and try again.
4. Record it in `cast.json`: id, name, sheet (its Drive path or name), look, voice.

## Rules

- One sheet per character, made once and reused for every episode. Never redraw a character for
  one shot; change the shot instead.
- A character shared with a game uses the game's own sheet as the style reference.
- Real people are never cast.
