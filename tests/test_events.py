import json
import random
from pathlib import Path

import pytest

from tt_referee import evaluate, labels
from tt_referee.events import from_track
from tt_referee.labels import Event, Rally


def track(kind, noise=0):
    rng = random.Random(42)
    points = {}
    for f in range(41):
        t = f - 20
        x, y = (700 + 6*t, 600 - 0.3*t*t) if kind == "bounce" else (1300 - 6*abs(t), 400)
        points[f] = (x + rng.uniform(-noise, noise), y + rng.uniform(-noise, noise), 1)
    return points


@pytest.mark.parametrize("kind,side", [("bounce", "left"), ("hit", "right")])
@pytest.mark.parametrize("noise", [0, 2])
def test_change(kind, side, noise):
    from tt_referee.events import from_track

    event, = from_track(track(kind, noise), 960)
    assert (event.kind, event.side) == (kind, side)
    assert abs(event.frame - 20) <= 2


def test_gap():
    from tt_referee.events import from_track

    points = track("hit")
    for f in range(18, 23):
        del points[f]
    assert [e.kind for e in from_track(points, 960)] == ["hit"]
    del points[23]
    assert from_track(points, 960) == []


def test_impossible_jump_is_not_the_ball():
    """The detector sometimes picks another object for a few frames (seen on game_1..5)."""
    from tt_referee.events import from_track

    points = track("bounce")
    for f in (19, 20, 26):
        points[f] = (1700, 900, 1)
    event, = from_track(points, 960)
    assert event.kind == "bounce" and abs(event.frame - 20) <= 2


def test_events_of_crossing_paths_are_in_frame_order():
    from tt_referee.events import from_track

    far = {f - 10: (x, y + 400, s) for f, (x, y, s) in track("hit").items() if f > 10 and f % 2}  # hit at 10
    near = {f: p for f, p in track("bounce").items() if not f % 2}  # bounce at 20, but this path starts first
    assert [e.kind for e in from_track({**far, **near}, 960)] == ["hit", "bounce"]


def test_net_cord_is_a_net_touch_not_a_bounce():
    from tt_referee.events import from_track

    assert [(e.kind, e.detail) for e in from_track(track("bounce"), 705)] == [("net", "touch")]
    assert [e.kind for e in from_track(track("bounce"), 730)] == ["bounce"]


def test_end_to_end(monkeypatch):
    tmp_path = Path("missing-fixture")
    with pytest.raises(FileNotFoundError, match="tiny.json"):
        evaluate.end_to_end(["tiny"], tmp_path, 120)

    points = track("bounce")
    points.update({f + 50: p for f, p in track("bounce").items()})
    monkeypatch.setattr(Path, "read_text", lambda path: json.dumps(points))
    rallies = [
        Rally("tiny", 0, 40, "left", "out", "right",
              (Event(17, "bounce", "left"), Event(22, "bounce", "right"))),
        Rally("tiny", 50, 90, "right", "out", "left", (Event(74, "bounce", "left"),)),
    ]
    monkeypatch.setattr(labels, "load_video", lambda name, root: rallies)
    monkeypatch.setattr(labels, "net_x", lambda name, root: 960)
    result = evaluate.end_to_end(["tiny"], tmp_path, 120)
    assert result["total"] == result["correct"] == 2
    assert result["bounce_precision"] == 1/2
    assert result["bounce_recall"] == 1/3
    assert result["bounce_f1"] == 2/5



def test_phone_frame_rate_still_sees_turns():
    # a serve at 30 fps with flat bounces: left, right 13 frames later, then the return stroke
    knots = [(0, 300, 500), (4, 500, 516), (10, 900, 492), (17, 1300, 520), (24, 1600, 496), (34, 1000, 456)]
    track = {f: (x0 + (f - f0) * (x1 - x0) / (f1 - f0), y0 + (f - f0) * (y1 - y0) / (f1 - f0), 1)
             for (f0, x0, y0), (f1, x1, y1) in zip(knots, knots[1:]) for f in range(f0, f1 + 1)}
    assert [(e.frame, e.kind, e.side) for e in from_track(track, 960, 30)] == [
        (4, "bounce", "left"), (17, "bounce", "right"), (24, "hit", "right")]
