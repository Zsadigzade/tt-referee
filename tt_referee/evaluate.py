"""Oracle evaluation: run the rally judge on ground-truth events and score it against the true winners."""

from __future__ import annotations

from pathlib import Path

from . import judge, labels


def accuracy_of(correct: int, total: int) -> float:
    return correct / total if total else 0.0


def oracle(names: list[str], root: Path = Path("data")) -> dict:
    """Accuracy = correct / total (unjudgeable counts as wrong); coverage = judged / total."""
    by_ending: dict[str, dict[str, int]] = {}
    by_video: dict[str, dict[str, float]] = {}
    errors: list[dict] = []
    for name in names:
        v = by_video[name] = {"total": 0, "judged": 0, "correct": 0}
        for r in labels.load_video(name, root):
            pred = judge.rally_winner(r.events)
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
    return {"total": total, "judged": judged, "correct": correct, "accuracy": accuracy_of(correct, total),
            "coverage": accuracy_of(judged, total), "by_ending": by_ending, "by_video": by_video, "errors": errors}
