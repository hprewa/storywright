"""Turn the light of a shot in the edit, with a colour look, instead of asking a video model for it.

    python3 tools/grade.py PICTURE LOOK.cube OUT.jpg      # try a look on a picture

A model that is to change the light partway through a take changes the place and the people along with it, and does it
differently in every take. A grade turns it at the very frame it should, the same way every time. So a shot in which the light
turns is painted and filmed in the light it starts in, and episode.json says when the look comes in, in seconds from the cut:

    "camera": ["yard", "yard, at dusk"], "grade": {"look": "cast/looks/dusk.cube", "from": 0.5, "to": 1.5}

Its two cameras have the same view, and the second one says what the light is in the end (layout.json). The film shows nothing
of the look before "from", and all of it after "to". A look is a table of colours, a .cube file, as every grading program writes
it: a 17-point one is fine enough. Hold the graded end against the first picture of the next shot, and change the look, not the
pictures, until the light is the same in both.

What goes to a painter as the end of such a shot, or onto a board, is its still with the look on it: STILL_graded.jpg, made
afresh each time.
"""

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from images import Refused  # noqa: E402

# what a clip's colours are written in, and what ffmpeg calls it. Older ones write a look's colours in the oldest of them all unless
# they are told; a clip in that one isn't here, since a newer ffmpeg would mark it as something else if it were named
MATRICES = {"bt709": "bt709", "smpte240m": "smpte240m", "fcc": "fcc", "bt2020nc": "bt2020"}


def named(path):
    """A file's name inside an ffmpeg filter: whatever ffmpeg would read as a sign of its own is marked, once for each time it is read."""
    for signs in (r"([\\':])", r"([\\'\[\],;])"):
        path = re.sub(signs, r"\\\1", str(path))
    return path


def filters(look):
    """The look itself, in more steps than the eye can see, or every colour would come out a shade darker."""
    return f"format=gbrp16le,lut3d=file={named(look)}:interp=tetrahedral,"


def turned(look, start, frames, marks, name):
    """The filters that bring a look in over a clip, from frame `start` on and over so many `frames`, ready to go before another one.
    The clip itself runs on below, so before the look nothing of it is touched, and its colours stay marked as they are (`marks`)."""
    space = MATRICES.get((re.search(r"colorspace=(\w+)", marks) or ["", ""])[1])
    back = f"scale=out_color_matrix={space}:out_range=tv," if space else ""
    return (f"split[was{name}][look{name}];[look{name}]{filters(look)}{back}format=yuva420p,fade=t=in:s={start}:n={frames}:alpha=1[now{name}];"
            f"[was{name}][now{name}]overlay=format=yuv420,")


def still(picture, look, out):
    """Put a look on a picture. Returns the path of the new one."""
    picture, look, out = Path(picture), Path(look), Path(out)
    if not look.is_file():
        raise Refused(f"there is no look {look.name}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:  # two who make it at once don't meet in one half-written file
        made = Path(tmp) / "graded.jpg"
        run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(picture), "-vf", f"{filters(look)}format=yuvj444p", "-frames:v", "1",
                              "-update", "1", "-q:v", "2", str(made)], capture_output=True, text=True)
        if run.returncode or not made.is_file():
            raise Refused(f"the look {look.name} can't be put on {picture.name}: {run.stderr[-300:].strip()}")
        os.replace(made, out)
    return out


def shown(show, frame, file):
    """A picked still as the film shows it: with the look on it, if the edit turns its light (tools/beats.py)."""
    file = Path(show) / file
    return still(file, Path(show) / frame["look"], file.with_name(f"{file.stem}_graded.jpg")) if frame.get("look") else file


def main(argv):
    if len(argv) != 4:
        print("usage: grade.py PICTURE LOOK.cube OUT.jpg")
        return 2
    try:
        print(f"wrote {still(*argv[1:])}")
    except (Refused, OSError) as e:
        print(f"refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
