"""Score the rally judge on labelled events or detected ball tracks."""

from __future__ import annotations

import json
from pathlib import Path

from . import judge, labels
from .events import from_track

BOUNCE_TOLERANCE = 3  # maximum frame difference for a bounce match


def accuracy_of(correct: int, total: int) -> float:
    return correct / total if total else 0.0


def oracle(names: list[str], root: Path = Path("data")) -> dict:
    """Accuracy = correct / total (unjudgeable counts as wrong); coverage = judged / total."""
    return _evaluate(names, root, tracks=False)


def end_to_end(names: list[str], root: Path = Path("data")) -> dict:
    """Use labelled serve/ending frames to cut rallies and the labelled serve frame and server to judge."""
    return _evaluate(names, root, tracks=True)


def _matches(predicted, truth):
    """Pair sorted frames with the earliest compatible unused label."""
    i = matched = 0
    for frame in predicted:
        while i < len(truth) and truth[i] < frame - BOUNCE_TOLERANCE:
            i += 1
        if i < len(truth) and truth[i] <= frame + BOUNCE_TOLERANCE:
            matched += 1
            i += 1
    return matched


def _evaluate(names, root, tracks):
    matched = predicted = labelled = 0
    by_ending: dict[str, dict[str, int]] = {}
    by_video: dict[str, dict[str, float]] = {}
    errors: list[dict] = []
    for name in names:
        if tracks:
            path = root / "detections" / f"{name}.json"
            ball = {int(f): tuple(p) for f, p in json.loads(path.read_text()).items()}
            nx = labels.net_x(name, root)
        v = by_video[name] = {"total": 0, "judged": 0, "correct": 0}
        for r in labels.load_video(name, root):
            events = r.events
            if tracks:
                track = {f: ball[f] for f in range(r.start, r.end + 1) if f in ball}
                events = [labels.Event(r.start, "serve", r.server)]
                events.extend(e for e in from_track(track, nx) if e.frame > r.start)
                found = [e.frame for e in events if e.kind == "bounce"]
                truth = sorted(e.frame for e in r.events if e.kind == "bounce")
                matched += _matches(found, truth)
                predicted += len(found)
                labelled += len(truth)
            pred = judge.rally_winner(events)
            ok = pred == r.truth_winner
            e = by_ending.setdefault(r.ending, {"total": 0, "correct": 0})
            e["total"] += 1
            e["correct"] += ok
            v["total"] += 1
            v["judged"] += pred is not None
            v["correct"] += ok
            if not ok:
                errors.append({"video": name, "start": r.start, "end": r.end, "ending": r.ending,
                               "truth": r.truth_winner, "predicted": pred})
        v["accuracy"] = accuracy_of(v["correct"], v["total"])
    total = sum(v["total"] for v in by_video.values())
    judged = sum(v["judged"] for v in by_video.values())
    correct = sum(v["correct"] for v in by_video.values())
    result = {"total": total, "judged": judged, "correct": correct, "accuracy": accuracy_of(correct, total),
              "coverage": accuracy_of(judged, total), "by_ending": by_ending, "by_video": by_video, "errors": errors}
    if tracks:
        result.update(bounce_precision=accuracy_of(matched, predicted), bounce_recall=accuracy_of(matched, labelled),
                      bounce_f1=accuracy_of(2 * matched, predicted + labelled))
    return result
