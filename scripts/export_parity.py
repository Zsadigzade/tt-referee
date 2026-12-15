"""Export Python event + judge results for the live/ TypeScript parity test.

Writes live/parity/NAME.json (gitignored; derived from CC BY-NC-SA data, never commit it):
{name, fps, net_x, track, events (from_track on the whole track), rallies: [{start, end, server, winner, evidence}],
 table, auto: [match.build without labels, on every frame and on every 2nd and 4th (60 and 30 fps)]}
and live/parity/score.json: score.timeline for random matches, [{first, winners, states}].

    python scripts/export_parity.py --data C:/path/to/tt-referee/data test_1 test_2 ...
"""

import argparse
import json
import os
import random
from dataclasses import asdict
from pathlib import Path

from tt_referee import events, judge, labels, match, score


def _ev(e: labels.Event) -> dict:
    return dict(frame=e.frame, kind=e.kind, side=e.side, detail=e.detail)


def export(name: str, root: Path, fps: float = 120) -> dict:
    track = events.read_track(root / "detections" / f"{name}.json")
    nx, table = labels.net_x(name, root), labels.table_box(name, root)
    rallies = []
    for r in labels.load_video(name, root):
        winner, evidence = judge.verdict(events.rally_events(track, nx, r.start, r.end, r.server, fps))
        rallies.append(dict(start=r.start, end=r.end, server=r.server, winner=winner,
                            evidence=[_ev(e) for e in evidence]))
    auto = [match.build(name, {f // n: p for f, p in track.items() if f % n == 0}, Path("no-labels"), fps / n,
                        table=table) for n in (1, 2, 4)]
    return dict(name=name, fps=fps, net_x=nx, track={str(f): list(p) for f, p in track.items()},
                events=[_ev(e) for e in events.from_track(track, nx, fps)], rallies=rallies, table=table, auto=auto)


def scores() -> list[dict]:
    rng, out = random.Random(0), []
    for _ in range(40):
        first, winners = rng.choice(score.SIDES), rng.choices(score.SIDES, k=150)
        out.append(dict(first=first, winners=winners, states=[asdict(s) for s in score.timeline(first, winners)]))
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("names", nargs="*", default=[f"test_{i}" for i in range(1, 8)])
    p.add_argument("--data", type=Path, default=Path(os.environ.get("TT_DATA", "data")))
    p.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "live" / "parity")
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "score.json").write_text(json.dumps(scores()))
    for name in args.names:
        result = export(name, args.data)
        (args.out / f"{name}.json").write_text(json.dumps(result))
        print(f"{name}: {len(result['events'])} events, {len(result['rallies'])} rallies")


if __name__ == "__main__":
    main()
