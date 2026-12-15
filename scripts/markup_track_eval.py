"""Upper bound for events.from_track: feed the labelled ball positions in as if they were detections.

python scripts/markup_track_eval.py   (works in a temporary copy, so data/detections is never touched)
The test markup only covers short windows around events, so rally accuracy here is a floor, not a target;
the bounce precision/recall are the useful numbers.
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tt_referee import evaluate

NAMES = [f"test_{i}" for i in range(1, 8)]


def main(root: Path) -> dict:
    (root / "detections").mkdir()
    for d in ("markup", "extended"):
        shutil.copytree(Path("data") / d, root / d)
    for n in NAMES:
        ball = json.loads((root / "markup" / n / "ball_markup.json").read_text())
        track = {f: [p["x"], p["y"], 1.0] for f, p in ball.items() if p["x"] >= 0}
        (root / "detections" / f"{n}.json").write_text(json.dumps(track))
    r = evaluate.end_to_end(NAMES, root)
    return {k: r[k] for k in ("total", "judged", "correct", "accuracy", "bounce_precision", "bounce_recall", "bounce_f1")}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(main(Path(tmp)), indent=1))
