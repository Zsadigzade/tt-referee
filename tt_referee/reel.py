"""Cut padded rally clips and concatenate them in chronological order."""

import math
import shutil
import subprocess
import tempfile
from pathlib import Path


def commands(match: dict, video: Path, out: Path, folder: Path, side=None, pad=0.5) -> list[list[str]]:
    if not math.isfinite(pad) or pad < 0:
        raise ValueError("pad must be finite and nonnegative")
    fps = match["fps"]
    calls = []
    for rally in match["rallies"]:
        if side and rally["predicted"] != side:
            continue
        start = max(0, rally["start"] / fps - pad)
        stop = (rally["end"] + 1) / fps + pad
        clip = folder / f"{len(calls)}.mp4"
        calls.append(["ffmpeg", "-nostdin", "-ss", f"{start:.6f}", "-i", str(video),
                      "-t", f"{stop-start:.6f}", "-c:v", "libx264", "-c:a", "aac", str(clip)])
    if not calls:
        raise ValueError("No matching rallies to include in the reel")
    calls.append(["ffmpeg", "-nostdin", "-n", "-f", "concat", "-i", str(folder / "clips.txt"),
                  "-c", "copy", str(out)])
    return calls


def render(match, video, out, side, pad):
    if not shutil.which("ffmpeg"):
        raise SystemExit("reel requires ffmpeg on PATH")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        calls = commands(match, video, out, folder, side, pad)
        (folder / "clips.txt").write_text("".join(f"file {i}.mp4\n" for i in range(len(calls)-1)))
        out.parent.mkdir(parents=True, exist_ok=True)
        for args in calls:
            subprocess.run(args, check=True)
