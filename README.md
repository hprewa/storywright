# Storywright

A gated process for making animated story videos with agents: episodes, trailers and Shorts,
one step at a time, stills first and motion after. It sits beside [Ludwright](https://github.com/hprewa/ludwright), which makes
the games; a show and its game can share one cast.

The agent writes, plans and checks. The picture comes from image and video models: Nano Banana
for character sheets and stills, and Veo or Gemini Omni for the shots. The voice comes from
a text-to-speech model or a person, and an episode can go out in several languages over the
same picture. Each of those
steps runs by API (the agent calls the model and pays per use) or by hand (the agent writes
prompt cards, you run them on your own subscription, such as Google Flow, and send the files
back in chat). The show picks the route per step, by budget; `tools/budget.py` does the sums.

Before anything is paid for, the story is settled in pictures that are drawn in code: a map with everyone's place and
size, a rough frame for every shot, and a rough cut in which all of it moves at its true length. Before anything is
filmed come painted start and end stills, and those stills in time with temporary sound. Each stage has its own checks,
and waits for a person's approval.

Shows live in repos of their own, with their media in a Drive folder. This repo holds only the
process: skills, tools and their tests. CI fails if an image, sound or video is committed here.

Start with `AGENTS.md` (how to work here), then `SPEC.md` (what we build and why) and
`PROGRESS.md` (where we are). `DECISIONS.md` logs every non-obvious choice.

```
python3 tools/episode.py check examples/thirsty-crow/episode.json   # exit 0: the plan holds
python3 tools/cards.py examples/thirsty-crow/episode.json           # prompt cards for Flow
python3 tools/cards.py --sheets SHOW_DIR SHOW_DIR/episodes/01-name  # cards for the sheets still to make
python3 tools/cards.py --moves PATH/episode.json                    # cards for the moves a person films
python3 tools/narration.py examples/thirsty-crow/episode.json out/  # timed script + captions, per language
python3 tools/stage.py show SHOW_DIR EPISODE_DIR                    # which stages are approved, and what comes next
python3 tools/layout.py check SHOW_DIR EPISODE_DIR                  # who is where, how big, and what each camera sees
python3 tools/board.py layout SHOW_DIR EPISODE_DIR OUT.html         # the layout on one page, to approve
python3 tools/hear.py SHOW_DIR/episodes/01-name/episode.json        # what we hear in every beat: lines, music, key sounds
python3 tools/moves.py SHOW_DIR EPISODE_DIR                         # who does what in every shot, and why the camera moves
python3 tools/roughcut.py SHOW_DIR EPISODE_DIR en OUT.mp4           # the layout as a moving film, before anything is paid for
python3 tools/board.py roughcut SHOW_DIR EPISODE_DIR OUT.mp4 OUT.html  # that film with a few plain questions, to approve
python3 tools/keyframes.py SHOW_DIR EPISODE_DIR                     # the stills it needs, and what to send for each
python3 tools/animatic.py SHOW_DIR EPISODE_DIR en OUT.mp4           # the stills, timed, with temporary sound
python3 tools/takes.py check SHOW_DIR EPISODE_DIR s01               # a shot's takes, the one with the fewest faults first
python3 tools/scale.py takes SHOW_DIR EPISODE_DIR                   # how big everyone is in every piece of the picked takes
python3 tools/board.py motion SHOW_DIR EPISODE_DIR FILM.mp4 OUT.html  # the picked takes beside their stills, to approve
python3 tools/grade.py PICTURE LOOK.cube OUT.jpg                    # try a look: another light, put on in the edit
python3 tools/light.py SHOW_DIR EPISODE_DIR s01                     # the plan's beams, glows, flashes and impacts, over the picked take
python3 tools/effects.py TAKE.mp4 EFFECTS.json OUT.mp4              # the same for any film, from a list of your own
python3 tools/cuts.py FILM.mp4 EPISODE_DIR                          # every cut: seen, on the move, and no jump in the sound
python3 tools/launch.py check examples/thirsty-crow/launch.json examples/thirsty-crow/episode.json
python3 tools/launch.py uploads examples/thirsty-crow/launch.json examples/thirsty-crow/episode.json
python3 tools/budget.py examples/thirsty-crow/production.json examples/thirsty-crow/episode.json examples/thirsty-crow/launch.json
python3 -m unittest discover -s tests                               # all checks
```

## Using it

In Claude Code, open a show's repo and ask the director for the next step, or install Storywright
as a plugin (it is private, so Claude Code needs your GitHub access to read it):

```
/plugin marketplace add hprewa/storywright
/plugin install storywright@storywright
/storywright:director
```

The repo is private for now. LICENSE (MIT) is there for if it is ever shared.
