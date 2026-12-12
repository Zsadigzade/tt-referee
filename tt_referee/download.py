"""Download OpenTTGames markup (+ optional videos) and Extended OpenTTGames labels into data/."""

from __future__ import annotations

import shutil
import urllib.request
import zipfile
from pathlib import Path

OSAI = "https://lab.osai.ai/datasets/openttgames/data"
EXTENDED = "https://raw.githubusercontent.com/moamal01/table_tennis_data/main/data/raw/game_data"
NAMES = [f"game_{i}" for i in range(1, 6)] + [f"test_{i}" for i in range(1, 8)]


def _get(url: str, dest: Path) -> None:
    """Stream url to dest via a .part file, so an interrupted run never leaves a half file."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    print(f"  {url}")
    with urllib.request.urlopen(url, timeout=60) as r, open(part, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    part.replace(dest)


def fetch(names: list[str], videos: bool, root: Path = Path("data")) -> None:
    for name in names:
        if name not in NAMES:
            raise ValueError(f"unknown video {name!r}; expected one of {NAMES}")
        print(name)
        markup = root / "markup" / name
        if not (markup / "events_markup.json").exists():
            zpath = root / "zips" / f"{name}.zip"
            if not zpath.exists():
                _get(f"{OSAI}/{name}.zip", zpath)
            with zipfile.ZipFile(zpath) as z:
                z.extractall(markup)  # extractall strips absolute and ".." paths
        ext = root / "extended" / f"{name}.json"
        if not ext.exists():
            split = "train" if name.startswith("game_") else "test"
            _get(f"{EXTENDED}/{split}/{name}.json", ext)
        mp4 = root / "videos" / f"{name}.mp4"
        if videos and not mp4.exists():
            _get(f"{OSAI}/{name}.mp4", mp4)
