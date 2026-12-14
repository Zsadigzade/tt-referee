"""Upper bound for events.from_track: feed the labelled ball positions in as if they were detections.

python scripts/markup_track_eval.py <scratch dir>   (copies data/markup and data/extended there)
The test markup only covers short windows around events, so rally accuracy here is a floor, not a target;
the bounce precision/recall are the useful numbers.
"""

import json
import shutil
import sys
from pathlib import Path

from tt_referee import evaluate

NAMES = [f"test_{i}" for i in range(1, 8)]


def main(root: Path) -> dict:
    (root / "detections").mkdir(parents=True, exist_ok=True)
    for d in ("markup", "extended"):
        if not (root / d).exists():
            shutil.copytree(Path("data") / d, root / d)
    for n in NAMES:
        ball = json.loads((root / "markup" / n / "ball_markup.json").read_text())
        track = {f: [p["x"], p["y"], 1.0] for f, p in ball.items() if p["x"] >= 0}
        (root / "detections" / f"{n}.json").write_text(json.dumps(track))
    r = evaluate.end_to_end(NAMES, root)
    return {k: r[k] for k in ("total", "judged", "correct", "accuracy", "bounce_precision", "bounce_recall", "bounce_f1")}


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), indent=1))
