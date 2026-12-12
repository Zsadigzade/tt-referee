"""Rules-based rally judge: who won the point, from the rally's events."""

from __future__ import annotations

from collections.abc import Sequence

from .labels import Event


def _other(side: str) -> str:
    return "right" if side == "left" else "left"


def rally_winner(events: Sequence[Event]) -> str | None:
    """The last hitter wins iff their last shot landed legally; None = unjudgeable.

    Legal: the first bounce after the hit is on the opponent's side. For a serve that is the
    last hit: own side first, then opponent side. Markup `net` events (ball crossing) are ignored.
    """
    events = sorted(events, key=lambda e: e.frame)
    hits = [i for i, e in enumerate(events) if e.kind in ("hit", "serve")]
    if not hits:
        return None
    last = events[hits[-1]]
    if last.side is None:
        return None
    sides = [e.side for e in events[hits[-1] + 1:] if e.kind == "bounce"]
    want = [last.side, _other(last.side)] if last.kind == "serve" else [_other(last.side)]
    for got, need in zip(sides, want):
        if got is None:
            return None
        if got != need:
            return _other(last.side)
    # too few bounces: ball never reached the opponent's side (out / into the net)
    return last.side if len(sides) >= len(want) else _other(last.side)
