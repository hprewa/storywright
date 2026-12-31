"""Find the cuts in a film, and check each one: is it where the plan has it, does the picture stop dead before it, does
the sound jump at it?

    python3 tools/cuts.py FILM.mp4 [EPISODE_DIR]     # exit 1 if a check fails; with the episode, against its plan

A cut is found by its shapes: how much of one frame's outline is still there in the next. Two shots of one place share
their colours, so a check of the colours misses the cut between them; and a white flash changes every colour and no
shape. A flash or a dip counts as a cut only when the outlines after it are others than before it. Something that sweeps past
the camera, or a light that flickers, changes the outlines on every frame: a cut is one change that stands out from those next to it.

- cuts: every cut the plan has is seen, and there are no others. A cut nobody can see looks like a stutter, and one the
  plan doesn't have was made by the video model, inside its take. A flash or an impact that the edit draws where the plan has it is no cut,
  and may hide one.
  A join the plan marks as "continuous" (tools/beats.py) is the other way round: there a cut that shows is the fault. One that
  lies in the dark or in a flash doesn't show. A shot made of two takes that meet in a flash says what it is in "joined". A shot that shows a
  finished film ("film", tools/assemble.py) says where that has its own cuts, in its own seconds: "cuts": [5, 7.25].
- settle: just before a cut the picture still moves. A generated take slows down at its end; a cut there makes the film
  stop and start. Movement is measured where the picture moves most, against the shot's own.
- jump: the half second after a cut is within 3 dB of the half second before it. Where someone speaks, only what is
  under the voice counts.

A shot that means to end still says why in "holds" ("he freezes, listening"), one that means to start loud or quiet in
"jump" ("silence after the gate slams"): the plan explains it, and the check lets it be.
"""

import array
import math
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble  # noqa: E402
import beats  # noqa: E402
import episode  # noqa: E402
import fingerprints  # noqa: E402
import images  # noqa: E402
from images import Refused  # noqa: E402

FPS, WIDE, HIGH = 24, 160, 90
SAME, FADE = 0.7, 0.8  # what two frames of one shot share of their outlines, at the least: both ways round, and the better way
OUT = 2.5  # how many times more of the outlines a cut changes than the frames on either side of it do
FEW = 0.4  # a frame with less than this share of the outlines round it is washed out: a flash, a dip
NEAR = 3  # frames: how far a cut may be from where the plan has it
BLOW = 8  # frames: how far from its planned moment a drawn impact may change the picture
BLOCKS = 32, 18  # the parts of the picture whose movement is measured
SLOW, STILL, LAST = 0.5, 8, 4  # the share of a shot's own movement, and the least at all (of 255), in its last frames
JUMP, WINDOW, RATE = 3, 0.5, 16000  # dB; seconds on either side of a cut; samples a second
ALL = (1 << 8 * WIDE * HIGH) - 1
LEFT = int.from_bytes((b"\x00" + b"\xff" * (WIDE - 1)) * HIGH, "big")
RIGHT = int.from_bytes((b"\xff" * (WIDE - 1) + b"\x00") * HIGH, "big")


def raw(path, *args):
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), *args, "-"], capture_output=True)
    if run.returncode:
        raise Refused(f"can't read {path}: {run.stderr.decode()[-300:]}")
    return run.stdout


def outlines(path):
    """The outlines of every frame, each as one number with a byte per point."""
    points = bytes(255 if n > 60 else 0 for n in range(256))
    data = raw(path, "-an", "-vf", f"fps={FPS},scale={WIDE}:{HIGH}:flags=area,format=gray,edgedetect=low=0.08:high=0.2:mode=wires",
               "-f", "rawvideo", "-pix_fmt", "gray")
    size = WIDE * HIGH
    return [int.from_bytes(data[at:at + size].translate(points), "big") for at in range(0, len(data) - size + 1, size)]


def count(shape):
    return shape.bit_count() // 8


def wider(shape, by=2):
    """Outlines drawn thicker, so that something may move a little and still lie on its own."""
    for _ in range(by):
        shape |= (shape >> 8) & LEFT | (shape << 8) & RIGHT
        shape |= (shape << 8 * WIDE) & ALL | shape >> 8 * WIDE
    return shape


def shared(a, b, by=2):
    """How much two frames' outlines have in common, both ways round: 0 no more than by chance, 1 all of the one is in the other."""
    out = []
    for one, other in ((a, b), (b, a)):
        thick = wider(other, by)
        chance = count(thick) / WIDE / HIGH
        out.append((count(one & thick) / max(count(one), 1) - chance) / max(1 - chance, 0.01))
    return out


def another(a, b, by=2):
    """Are these frames of two different pictures? While one fades, what is left of it still lies on what was there."""
    both = shared(a, b, by)
    return sum(both) / 2 < SAME and max(both) < FADE


def sudden(shapes, n):
    """Does the picture change at frame n far more than just before and just after? In a cut it does."""
    def change(k):
        return 1 - sum(shared(shapes[k - 1], shapes[k])) / 2
    return change(n) > OUT * max((change(k) for k in (n - 1, n + 1) if 0 < k < len(shapes)), default=0)


def slid(shape, across, down):
    """The outlines moved over the picture, for a camera that went on moving while nothing could be seen."""
    for step, mask, times in ((8, LEFT if across > 0 else RIGHT, abs(across)), (8 * WIDE, ALL, abs(down))):
        for _ in range(times):
            shape = (shape >> step if (across if step == 8 else down) > 0 else shape << step) & mask
    return shape


def hidden_cut(before, after):
    """Are the pictures on either side of a flash two different ones, however far the camera moved behind it?"""
    return all(another(slid(before, x, y), after, by=4) for y in range(-9, 10, 3) for x in range(-12, 13, 3))


def washed(shapes):
    """The runs of frames that are washed out, as [first, last]: far fewer outlines than the frames round them."""
    many, runs = [count(s) for s in shapes], []
    for n, now in enumerate(many):
        round_it = sorted(many[max(0, n - 24):n + 25])
        if now < max(40, FEW * round_it[len(round_it) * 3 // 4]):
            if runs and runs[-1][1] == n - 1:
                runs[-1][1] = n
            else:
                runs.append([n, n])
    return runs


def found(shapes):
    """Every cut, as (first, last): the frames it may lie on. That is one frame, unless a flash or a dip hides it."""
    out, hidden = [], set()
    for first, last in washed(shapes):
        hidden.update(range(first, last + 2))
        if first > 0 and last + 1 < len(shapes) and hidden_cut(shapes[first - 1], shapes[last + 1]):
            out.append((first, last + 1))
    return sorted(out + [(n, n) for n in range(1, len(shapes)) if n not in hidden and another(shapes[n - 1], shapes[n]) and sudden(shapes, n)])


def movement(path):
    """How much the picture moves on each frame, where it moves most: the mean of its busiest tenth, from 0 to 255."""
    wide, high = BLOCKS
    data = raw(path, "-an", "-vf", f"fps={FPS},scale={wide * 10}:{high * 10}:flags=area,format=gray,tblend=all_mode=difference,"
               f"scale={wide}:{high}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray")
    size, busiest = wide * high, wide * high // 10
    each = [sum(sorted(data[at:at + size])[-busiest:]) / busiest for at in range(0, len(data) - size + 1, size)]
    return [0.0] + each  # nothing moves on the first frame


def settles(moves):
    """How a stretch of film ends: (does it slow to a stop, the movement of its last frames, the shot's own)."""
    own = sorted(moves)[len(moves) * 3 // 4]
    last = sum(moves[-LAST:]) / LAST
    return last < max(STILL, SLOW * own), last, own


def sound(path):
    """The film's sound as samples, mixed to one channel. Empty if it has none."""
    try:
        data = raw(path, "-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le")
    except Refused:
        return array.array("h")
    return array.array("h", data[:len(data) // 2 * 2])


def loud(samples, spoken=False):
    """The level of some samples, in dB. Where someone speaks, the level of what is under them: that of the quiet moments."""
    part = RATE // 20
    if spoken and len(samples) >= 4 * part:
        parts = sorted(loud(samples[at:at + part]) for at in range(0, len(samples) - part + 1, part))
        return parts[len(parts) // 4]
    return 10 * math.log10(sum(s * s for s in samples) / max(len(samples), 1) / 32768 ** 2 + 1e-9)


def planned(plan):
    """[(shot, first frame, last frame + 1, how it comes in)] for each shot, and for each piece of a shot that is cut (beats.cut_up). How:
    "cut", "on" (the same picture goes on, so no cut is seen), or the name of its transition."""
    return [(shot, round(at * FPS), round((at + shot["seconds"]) * FPS), episode.transition(shot)[0] or ("on" if goes_on else "cut"))
            for shot, at, goes_on in beats.cut_up(plan)]


def struck(plan):
    """The frames of the film at which the plan has a flash or an impact (beats.strikes): the picture changes there, and it is no cut."""
    out, at = [], 0.0
    for shot in plan["shots"]:
        out += [(at + (moment if moment < 0 else beats.shown(shot, moment))) * FPS for _, moment in (beats.strikes(plan, shot) if shot.get("beats") else [])]
        at += shot["seconds"]
    return out


def misplaced(seen, shots, pale=(), blows=()):
    """Cuts the plan has and the film doesn't show, and the other way round, as lines of text. `pale`: its washed-out frames. `blows`: where the
    edit draws a flash or an impact; the real take has its blow a little sooner or later."""
    out, drawn = [], {c for c in seen for at in blows if c[0] - BLOW <= at <= c[1] + BLOW}
    known = set(drawn)
    for shot, first, _, how in shots:
        half = round(episode.transition(shot)[1] / 2 * FPS)
        near = [c for c in seen if c[0] - NEAR - half <= first <= c[1] + NEAR + half]
        known.update(near)
        shows = [a for a, b in near if a == b and (a, b) not in drawn]
        if shot.get("continuous") and shows:
            out.append(f"{shot['id']}: the join to it is meant to be continuous, but a cut shows at {shows[0] / FPS:.2f} s")
        gone = any(a - NEAR - half <= first <= b + NEAR + half for a, b in pale)  # white, or black, right there
        if how == "flash" and not near and not gone:
            out.append(f"{shot['id']}: the flash that brings it in, at {first / FPS:.2f} s, isn't there")
        if how == "cut" and not near and not gone and not any(abs(at - first) <= BLOW for at in blows):
            out.append(f"{shot['id']}: the picture hardly changes at the cut to it, at {first / FPS:.2f} s, so it looks like a stutter: "
                       "run the two as one shot, or change the view more")
        film = shot.get("film") or {}
        for t in film.get("cuts", ()):
            at = first + round((t - film.get("from", 0)) * FPS)
            its = [c for c in seen if c[0] - NEAR <= at <= c[1] + NEAR]
            known.update(its)
            if not its and not any(a - NEAR <= at <= b + NEAR for a, b in pale):
                out.append(f"{shot['id']}: the finished film it shows should have a cut at {t:g} s, {at / FPS:.2f} s into this one, and none is seen")
    for c in seen:
        if c not in known:
            shot = next((s for s, first, end, _ in shots if first <= c[0] < end), shots[-1][0])
            if shot.get("joined") and c[0] < c[1]:
                continue
            out.append(f"{shot['id']}: there is a cut inside it, at {c[0] / FPS:.2f} s, that the plan doesn't have")
    return out


def stops(moves, shots):
    """The cuts before which the picture stops, as lines of text."""
    out = []
    for (shot, first, end, _), (after, _, _, how) in zip(shots, shots[1:]):
        inner = moves[first + 1:end]
        if how != "cut" or shot.get("holds") or len(inner) < 2 * LAST:
            continue
        slow, last, own = settles(inner)
        if slow:
            out.append(f"{shot['id']}: the picture has almost stopped at the cut to {after['id']}, at {end / FPS:.2f} s "
                       f"(it moves {last:.0f} there, {own:.0f} in the shot): cut earlier, on the move")
    return out


def jumps(samples, shots):
    """The cuts at which the sound jumps, as lines of text."""
    out, window = [], round(WINDOW * RATE)
    for (last, *_), (shot, first, _, _) in zip(shots, shots[1:]):
        at = round(first / FPS * RATE)
        before, after = samples[max(0, at - window):at], samples[at:at + window]
        if not before or not after or shot.get("jump"):
            continue
        spoken = bool(last.get("narration") or shot.get("narration"))
        change = loud(after, spoken) - loud(before, spoken)
        if abs(change) >= JUMP:
            out.append(f"{shot['id']}: the sound jumps {change:+.1f} dB at the cut to it, at {first / FPS:.2f} s")
    return out


def checks(path, plan):
    """{"cuts": [...], "settle": [...], "jump": [...]}: what is wrong at the cuts of a film, as lines of text."""
    shots, shapes = planned(plan), outlines(path)
    return {"cuts": misplaced(found(shapes), shots, washed(shapes), struck(plan) if "beats" in plan else ()), "settle": stops(movement(path), shots),
            "jump": jumps(sound(path), shots)}


def alone(path):
    """The cuts of a film without a plan, and what is wrong at them, by the same measures."""
    seen, moves = found(outlines(path)), movement(path)
    edges = [0, *(sum(c) // 2 for c in seen), len(moves)]
    return {"shots": [{"id": f"shot {n + 1}", "seconds": (b - a) / FPS} for n, (a, b) in enumerate(zip(edges, edges[1:]))]}


def main(argv):
    if len(argv) not in (2, 3):
        print("usage: cuts.py FILM.mp4 [EPISODE_DIR]")
        return 2
    try:
        plan = assemble.as_cut(episode.load(Path(argv[2]) / "episode.json"), images.load_takes(argv[2]))[0] if len(argv) == 3 else alone(argv[1])
        wrong = checks(argv[1], plan)
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    if len(argv) == 3:
        fingerprints.logged(argv[2], "edit", {k: lines for k, lines in wrong.items() if k != "jump"}, argv[1])
        fingerprints.logged(argv[2], "sound", {"jump": wrong["jump"]}, argv[1])
    print(f"{len(plan['shots'])} shots, {sum(1 for s in planned(plan) if s[3] != 'on')} cuts or transitions")
    for name, lines in wrong.items():
        print(f"{name}: " + ("ok" if not lines else f"{len(lines)} to fix"))
        print("".join(f"  {line}\n" for line in lines), end="")
    return 1 if any(wrong.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
