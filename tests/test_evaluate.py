from pathlib import Path

from tt_referee.evaluate import oracle

FIX = Path(__file__).parent / "fixtures"


def test_oracle_counts_unjudgeable_as_wrong():
    # mix: rally 1 left hits, no bounce, left_out -> right (correct); rally 2 bounce side unknown
    r = oracle(["mix"], FIX)
    assert {"total", "judged", "correct", "accuracy", "coverage", "by_ending", "by_video", "errors"} <= r.keys()
    assert (r["total"], r["judged"], r["correct"]) == (2, 1, 1)
    assert r["accuracy"] == 0.5 and r["coverage"] == 0.5
    assert r["by_ending"] == {"out": {"total": 1, "correct": 1}, "winner": {"total": 1, "correct": 0}}
    assert r["by_video"] == {"mix": {"total": 2, "judged": 1, "correct": 1, "accuracy": 0.5}}
    assert r["errors"] == [{"video": "mix", "start": 300, "end": 380, "ending": "winner",
                            "truth": "right", "predicted": None}]


def test_oracle_sums_over_videos():
    r = oracle(["mix", "noserve"], FIX)
    assert (r["total"], r["judged"], r["correct"]) == (4, 3, 2)
    assert set(r["by_video"]) == {"mix", "noserve"}
