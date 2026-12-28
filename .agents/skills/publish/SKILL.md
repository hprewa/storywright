---
name: publish
description: "Prepare an episode or Short for posting (title, description, thumbnail, settings, end screen) and log how it does. Use once Harsh approves the edit. Never posts by itself."
---

# Publish

**In:** the approved master and Shorts, and the show's links (channel, the game's store page).
**Out:** a publish package (`publish.md`) Harsh posts from, and a line per video in the show's
`metrics.csv` each week.
**Approved by:** Harsh, who posts it himself.

## The package

- **Title:** under 60 characters, the hook first.
- **Description:** two lines on the story, then the links (the next episode, the game's store
  page), then credits: narrator, music, and the tools used.
- **Thumbnail:** one face, one clear feeling, readable at phone size. Made from a still. If the plan has light in it, that is drawn on last:
  `tools/light.py SHOW_DIR EPISODE_DIR thumbnail` says where the finished picture is.
- **Audience:** say whether the video is made for kids. If it is, the platform turns off comments
  and personalised ads; that is the rule, so set it truthfully.
- **AI label:** the platform asks whether a video has realistic altered or synthetic content.
  Answer it truthfully for each video; record the answer in the package.
- **End screen:** the next episode and the game's store page.

## Languages and platforms

The show's `launch.json` says which phases are live. Run
`python3 tools/launch.py check launch.json episode.json` and fix every line, then
`python3 tools/launch.py uploads launch.json episode.json` for what goes where.

- **YouTube** ("tracks"): one video with an audio track per language (multi-language audio),
  plus captions, a title and a description in each. The channel needs YouTube's advanced
  features for this; verify it early. Until then, the primary language goes out alone.
- **Bilibili** ("per_language"): one upload per language, with that language's mix and soft
  captions, and a title and description in that language. Every upload carries Bilibili's AI
  label: China's rules require visible labels on AI-made content, with fines for leaving them off.
  Bilibili reviews uploads before they go live; expect a delay, and read its creator rules
  before the first upload.
- **The China cut** tells the story as myth and adventure: no worship, prayer or ritual on
  screen, and no call to belief. China's rules bar overseas individuals from posting religious
  content. Check the cut against this before upload; if a scene can't be told that way, leave it
  out of the China version.
- Thumbnails carry no words, so one thumbnail serves every language.
- Every translation gets a native-speaker check before it goes out.
- Log watch time per language, to choose which language to add next.

## Metrics

Each week, per video: views, average view duration, the share watched, subscribers gained, and,
once there is a store page, wishlists from the link. Note what the next episode should change.

## Rules

- Nothing is posted, scheduled or uploaded without Harsh's approval of the exact title, text,
  thumbnail and video.
- Platform rules change; check the current rules for made-for-kids, AI content and religious
  content before the first post of a show on each platform, and before each new phase.
