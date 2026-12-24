"""This repo holds no media: images, sound and video live in each show's own repo or Drive."""

import subprocess
import unittest
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
MEDIA = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tga", ".psd", ".exr",
    ".wav", ".ogg", ".mp3", ".flac", ".opus", ".m4a", ".aac",
    ".mp4", ".mov", ".webm", ".mkv", ".avi", ".ogv",
}


def problems(paths):
    return [f"{p}: media goes in the show's own repo or Drive"
            for p in paths if PurePosixPath(p).suffix.lower() in MEDIA]


def tracked():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
        return out.stdout.split()
    except (OSError, subprocess.CalledProcessError):
        return [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]


class NoMedia(unittest.TestCase):
    def test_check_catches_media(self):
        self.assertEqual(len(problems(["shots/s01_take1.mp4", "cast/hero.PNG", "notes.md"])), 2)

    def test_repo_has_no_media(self):
        self.assertEqual(problems(tracked()), [])


if __name__ == "__main__":
    unittest.main()
