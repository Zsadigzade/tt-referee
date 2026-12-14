"""Run with python -B scripts/false_bounce_report.py from the repo root."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tt_referee import evaluate, events, judge, labels
from tt_referee.events import (
    DEBOUNCE, LOOK, MIN_MOVE, SMOOTH_RADIUS, Event, _segments, _smooth,
)

DATA = ROOT / "data"
REFERENCE = json.loads((ROOT / "reports/e2e.json").read_text())


def trial(track: dict[int, tuple[float, float, float]], net_x: float, fps: int = 120) -> list[Event]:
    """Detect turns independently in each continuous segment."""
    radius = max(1, round(fps * SMOOTH_RADIUS))
    step = max(1, round(fps * LOOK))
    events = []
    for start, points in _segments(track):
        xs, ys = (_smooth(axis, radius) for axis in zip(*points))
        last = {}
        for i in range(step, len(points) - step):
            x, y = xs[i], ys[i]
            before, after = x - xs[i-step], xs[i+step] - x
            if min(abs(before), abs(after)) < MIN_MOVE:
                continue
            if before * after < 0:
                if not (xs[i-1] < x >= xs[i+1] or xs[i-1] > x <= xs[i+1]):
                    continue
                kind = "hit"
            elif ys[i-1] < y >= ys[i+1] and y - max(ys[i-step], ys[i+step]) >= MIN_MOVE:
                kind = "bounce"
            else:
                continue
            # Net crossings are ignored by the rally judge.
            if kind in last and i - last[kind] < fps * DEBOUNCE:
                continue
            last[kind] = i
            events.append(Event(start + i, kind, "left" if x < net_x else "right"))
    hits = {h.frame + d for h in events if h.kind == "hit" for d in range(-step, step + 1)}
    return [e for e in events if e.kind != "bounce" or e.frame not in hits]


def sequence(es):
    return " ".join(f"{e.frame}{e.kind[0].upper()}{(e.side or '?')[0].upper()}"
                    for e in [e for e in es if e.kind != "net"][-7:])


def run(detector, gaps=None):
    rows, errors = [], []
    matched = total = truth = correct = 0
    for name in REFERENCE["by_video"]:
        ball = {int(f): p for f, p in json.loads((DATA / "detections" / f"{name}.json").read_text()).items()}
        markup = json.loads((DATA / "markup" / name / "ball_markup.json").read_text())
        nx = labels.net_x(name, DATA)
        for r in labels.load_video(name, DATA):
            track = {f: ball[f] for f in range(r.start, r.end + 1) if f in ball}
            pred = [Event(r.start, "serve", r.server)]
            pred.extend(e for e in detector(track, nx) if e.frame > r.start)
            winner = judge.rally_winner(pred)
            if winner == r.truth_winner:
                correct += 1
            else:
                errors.append((name, r.start, r.end, winner, r.truth_winner, sequence(pred), sequence(r.events)))
            found = [e for e in pred if e.kind == "bounce"]
            unused = [e.frame for e in r.events if e.kind == "bounce"]
            total += len(found)
            truth += len(unused)
            has_bounce = bool(unused)
            if gaps is not None and not has_bounce:
                pair = pred[1:3]
                normal = (len(pair) == 2 and all(e.kind == "bounce" for e in pair)
                          and pair[0].side == r.server != pair[1].side)
                gaps.append((len(found), normal))
            count = evaluate._matches([e.frame for e in found], unused)
            matched += count
            if detector != events.from_track:
                continue
            motion = {}
            for start, pts in _segments(track):
                xs, ys = (_smooth(axis, 2) for axis in zip(*pts))
                for i in range(4, len(pts)-4):
                    motion[start+i] = (xs[i], ys[i], (ys[i]-ys[i-4])/4, (ys[i+4]-ys[i])/4)
            for e in found:
                f = e.frame
                match = next((b for b in unused if abs(b-f) <= evaluate.BOUNCE_TOLERANCE), None)
                if match is not None:
                    unused.remove(match)
                    continue
                near = min((*r.events, Event(r.end, "ending", None)), key=lambda a: abs(a.frame-f))
                hit = any(a.kind == "hit" and abs(a.frame-f) <= 10 for a in r.events)
                x, y, v, w = motion[f]
                covered = any(str(t) in markup for t in range(f-3, f+4))
                close = any(h.kind == "hit" and abs(h.frame-f) <= 4 for h in pred)
                if close:
                    cause = "Detected hit within 4 frames"
                elif hit:
                    cause = "Labelled hit within 10 frames"
                elif not has_bounce:
                    cause = "No bounce labels in rally"
                elif not covered:
                    cause = "Gap in ball markup"
                else:
                    cause = "Turn with nearby ball markup"
                rows.append((name, f, near.kind, near.frame-f, hit, e.side, round(x), round(y,1), round(v,2), round(w,2), covered, cause))
    return (matched, total, truth, correct), rows, errors



WHY = {
    ("test_1", 122): "The detector missed the left hit at 2909. The right bounce at 2750 made the earlier left shot count as good.",
    ("test_2", 2188): "An extra right hit at 2810 has no following bounce. The judge awards left the point.",
    ("test_4", 15519): "The right bounce at 15623 makes the left shot look good. The ending says left hit out.",
    ("test_4", 20857): "An extra left hit at 21045 makes left the last hitter with no bounce.",
    ("test_4", 23376): "The judge uses the left hit at 23483 with no bounce. Even the labelled left hit at 23469 conflicts with the right-out ending.",
    ("test_7", 9647): "The extra left hit at 9710 overrides the failed right serve. Only the own-side serve bounce is labelled.",
}


def report():
    gaps = []
    (m, p, t, c), rows, errors = run(events.from_track, gaps)
    expected = [(e["video"], e["start"], e["end"], e["predicted"], e["truth"])
                for e in REFERENCE["errors"]]
    assert [e[:5] for e in errors] == expected
    assert (m/p, m/t, c) == (REFERENCE["bounce_precision"], REFERENCE["bounce_recall"], REFERENCE["correct"])
    assert len(rows) == p-m
    (a, b, d, k), _, after = run(trial)
    assert [e[:5] for e in after] == expected
    lines = [
        "# False bounces on test_1 through test_7", "",
        f"Only {m} of {p} predictions matched. The detector missed {t-m} of {t} labels. "
        "It accepts a vertical turn during sustained horizontal motion. "
        "It checks neither table contact nor proximity to a separate hit. "
        "The debounce only blocks repeats of the same kind.", "",
        f"{len(gaps)} rallies have no bounce labels. They account for {sum(n for n, _ in gaps)} of {p-m} unmatched predictions. "
        f"In {sum(ok for _, ok in gaps)} of those rallies the first two detections follow the expected serve pattern. "
        "They show a bounce on the server’s side followed by one on the other side. "
        "This suggests incomplete labels explain part of the low precision.", "",
        f"{sum(not r[-2] for r in rows)} of {len(rows)} unmatched turns have no ball_markup entry within three frames. "
        "Ball markup is sparse. A missing entry cannot prove a missed annotation or a false physical bounce. "
        "The score counts every unmatched turn against precision.", "",
        "## Evidence for unmatched turns", "",
        "Read top to bottom. The first applicable row wins. "
        f"Across groups, {sum(r[4] for r in rows)} are within ten frames of a labelled hit. "
        "A paddle contact can also reverse vertical motion. The last group remains unexplained.", "",
        "| Observation | Count | Three examples (video / frame) |",
        "|---|---:|---|",
    ]
    for cause in sorted(set(r[-1] for r in rows), key=lambda x: (
            "Detected", "Labelled", "No", "Gap", "Turn").index(x.split()[0])):
        group = [r for r in rows if r[-1] == cause]
        examples = ", ".join(f"{r[0]} / {r[1]}" for r in group[:3])
        lines.append(f"| {cause} | {len(group)} | {examples} |")
    lines.extend(["", "## Proposed change", "",
        "After detection, drop bounces within one LOOK step of any detected hit on either side. "
        "That is four frames at 120 fps. Keep the hits. The script tests this on a copy of from_track.", "",
        "| Run | Matches | Unmatched | Precision | Recall | Correct rallies |",
        "|---|---:|---:|---:|---:|---:|",
        f"| Original | {m} | {p-m} | {m/p:.2%} | {m/t:.2%} | {c}/58 |",
        f"| Filter | {a} | {b-a} | {a/b:.2%} | {a/d:.2%} | {k}/58 |", "",
        "The same six rallies fail. This estimate uses the same clips used to choose the window. "
        "A real bounce just before a fast return could be lost.", "",
        "## Wrong rallies", "",
        "All six end out. The last seven strokes and bounces are shown at most. "
        "S means serve, H hit and B bounce. L and R give image side. Net crossings are ignored.", ""])
    for name, start, end, winner, truth, pred, labelled in errors:
        lines.extend([f"### {name} {start}–{end} · predicted {winner}, truth {truth}", "",
                      f"- Predicted `{pred}`", f"- Labelled `{labelled}`", WHY[name, start], ""])
    lines.extend(["## All unmatched predictions", "",
        "Each prediction takes the earliest unused bounce label within ±3 frames in its rally, regardless of side. "
        "Offset is label frame minus prediction frame. Positive means later. Ties prefer earlier frames. "
        "Nearest includes net crossings and the ending. Hit excludes serves. "
        "Coordinates use the detector’s interpolated, five-frame smoothed track in pixels. "
        "Velocities average four frames on each side in pixels per frame. Down is positive. "
        "Markup means a ball entry within ±3 frames.", "",
        "| Video | Frame | Nearest | Offset | Hit ±10 | Side | x | y | Before | After | Markup | Group |",
        "|---|---:|---|---:|---|---|---:|---:|---:|---:|---|---|"])
    for name, f, kind, offset, hit, side, x, y, v, w, covered, cause in rows:
        lines.append(f"| {name} | {f} | {kind} | {offset:+d} | {hit} | {side} | {x} | {y} | {v} | {w} | {covered} | {cause} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    output = report()
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(output, encoding="utf-8")
    else:
        sys.stdout.buffer.write(output.encode("utf-8"))
