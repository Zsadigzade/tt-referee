"""Score the rally judge on labelled events or detected ball tracks."""

from __future__ import annotations

import json
from math import hypot
from pathlib import Path
from statistics import median, quantiles

from . import cut, judge, labels
from .events import from_track, rally_events, read_track

BOUNCE_TOLERANCE = 3  # maximum frame difference for a bounce match


def accuracy_of(correct: int, total: int) -> float:
    return correct / total if total else 0.0


def oracle(names: list[str], root: Path = Path("data")) -> dict:
    """Accuracy = correct / total (unjudgeable counts as wrong); coverage = judged / total."""
    return _evaluate(names, root, tracks=False)


def end_to_end(names: list[str], root: Path = Path("data"), stated_fps: float | None = None) -> dict:
    """Use labelled serve/ending frames to cut rallies and the labelled serve frame and server to judge."""
    return _evaluate(names, root, tracks=True, stated_fps=stated_fps)


def auto(names: list[str], root: Path = Path("data"), stated_fps: float | None = None) -> dict:
    """Cut and judge whole videos without labels, then compare with the labelled rallies.

    Counts labelled rallies whose serve is labelled. A cut finds one if it starts within half a second of
    it. Other cuts between the first and last label are `let` (at another labelled serve) or `extra`.
    """
    by_video, errors = {}, []
    for name in names:
        fps = stated_fps or labels.frame_rate(name, root)
        ball, box = read_track(root / "detections" / f"{name}.json"), labels.table_box(name, root)
        events = cut.on_table(from_track(ball, labels.net_x(name, root), fps), ball, box)
        truth = labels.load_video(name, root)
        serves = [e.frame for e in labels._events(name, root) if e.kind == "serve"]
        near = fps / 2
        cuts = [r for r in cut.rallies(events, fps) if truth[0].start - near <= r[0].frame <= truth[-1].end]
        v = by_video[name] = {"total": 0, "found": 0, "correct": 0, "let": 0, "extra": 0}
        for rally in (r for r in truth if r.server):
            v["total"] += 1
            mine = next((r for r in cuts if abs(r[0].frame - rally.start) <= near), None)
            winner = None
            if mine:
                cuts.remove(mine)
                v["found"] += 1
                winner = judge.rally_winner(mine)
            v["correct"] += winner == rally.truth_winner
            if winner != rally.truth_winner:
                errors.append({"video": name, "start": rally.start, "end": rally.end, "ending": rally.ending,
                               "truth": rally.truth_winner, "predicted": winner, "found": bool(mine)})
        for r in cuts:
            v["let" if any(abs(r[0].frame - f) <= near for f in serves) else "extra"] += 1
    total = {k: sum(v[k] for v in by_video.values()) for k in ("total", "found", "correct", "let", "extra")}
    return {**total, "accuracy": accuracy_of(total["correct"], total["total"]), "by_video": by_video, "errors": errors}


def _detection_stats(labelled, visible, false_positive, errors, tol):
    correct = sum(error <= tol for error in errors)
    predicted = len(errors) + false_positive
    return {
        "labelled": labelled, "visible": visible, "predicted": predicted, "correct": correct,
        "wrong_position": len(errors) - correct, "false_positive": false_positive,
        "recall": accuracy_of(correct, visible), "precision": accuracy_of(correct, predicted),
        "median_px": median(errors) if errors else None,
        "p90_px": quantiles(errors, n=10, method="inclusive")[-1] if errors else None,
    }


def detection(names: list[str], root: Path = Path("data"), tol: float = 15.0) -> dict:
    """Score labelled frames. The default 15 px is 4 px at the 512-wide model input scaled to 1920."""
    by_video = {}
    all_errors = []
    labelled_total = visible_total = fp_total = 0
    for name in names:
        predictions = json.loads((root / "detections" / f"{name}.json").read_text())
        truth = json.loads((root / "markup" / name / "ball_markup.json").read_text())
        visible = false_positive = 0
        errors = []
        for frame, point in truth.items():
            if point["x"] < 0:
                false_positive += frame in predictions
                continue
            visible += 1
            if frame in predictions:
                x, y, _ = predictions[frame]
                errors.append(hypot(x - point["x"], y - point["y"]))
        by_video[name] = _detection_stats(len(truth), visible, false_positive, errors, tol)
        labelled_total += len(truth)
        visible_total += visible
        fp_total += false_positive
        all_errors.extend(errors)
    totals = _detection_stats(labelled_total, visible_total, fp_total, all_errors, tol)
    return {**totals, "by_video": by_video}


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


def _evaluate(names, root, tracks, stated_fps=None):
    matched = predicted = labelled = 0
    by_ending: dict[str, dict[str, int]] = {}
    by_video: dict[str, dict[str, float]] = {}
    errors: list[dict] = []
    for name in names:
        if tracks:
            path = root / "detections" / f"{name}.json"
            ball = read_track(path)
            nx = labels.net_x(name, root)
            fps = stated_fps or labels.frame_rate(name, root)
        v = by_video[name] = {"total": 0, "judged": 0, "correct": 0}
        for r in labels.load_video(name, root):
            events = r.events
            if tracks:
                events = rally_events(ball, nx, r.start, r.end, r.server, fps)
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
