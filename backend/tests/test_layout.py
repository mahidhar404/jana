"""The data layout is a contract, not a convention.

`git ls-files` is the authority for what is tracked. `git check-ignore` is
the authority for what can be added. A string search of `.gitignore` can pass
while the rule order lets `data/chroma/` through.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

ALLOWED = frozenset({"data/README.md", "data/raw/.gitkeep"})

PRIVATE = (
    "data/chroma/chroma.sqlite3",
    "data/archive/jana-before-reset-2026-12-04.db",
    "data/models/gemma4-12b-base/config.json",
    "data/train/v1/manifest.json",
    "data/clips/example.mp3",
    "data/raw/Goethe-Zertifikat_B1_Wortliste.pdf",
    "data/raw/audio/example.mp4",
    "data/work/scratch.wav",
    "data/story_build.log",
    "data/jana.db",
    "data/notes.txt",
)


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    # git is the implementation of the ignore rules. The arguments are fixed.
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


def test_git_tracks_no_learner_data() -> None:
    listed = _git("ls-files", "data")
    assert listed.returncode == 0, listed.stderr
    tracked = {line for line in listed.stdout.splitlines() if line}
    assert "data/raw/.gitkeep" in tracked
    assert tracked <= ALLOWED


def test_private_data_matches_gitignore() -> None:
    for path in PRIVATE:
        result = _git("check-ignore", "-q", "--no-index", path)
        assert result.returncode == 0, path


def test_layout_files_are_not_ignored() -> None:
    for path in ALLOWED:
        result = _git("check-ignore", "-q", "--no-index", path)
        assert result.returncode == 1, path


def test_the_data_readme_names_every_private_directory() -> None:
    text = (ROOT / "data" / "README.md").read_text()
    for name in ("chroma", "archive", "models", "train", "raw", "clips", "work"):
        assert f"{name}/" in text


def test_the_structure_map_names_the_packages() -> None:
    text = (ROOT / "docs" / "STRUCTURE.md").read_text()
    for name in ("backend/", "agent/", "context/", "evals/", "train/", "web/", "data/"):
        assert name in text
