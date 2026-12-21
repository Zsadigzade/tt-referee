"""Rules-based rally judge: who won the point, from the rally's events."""

from __future__ import annotations

from collections.abc import Sequence

from .labels import Event


def _other(side: str) -> str:
    return "right" if side == "left" else "left"


def _infer_hits(events: list[Event]) -> list[Event]:
    """Add a hit by side A between two bounces A then B (A != B) with no hit between them.

    The ball cannot cross back without a stroke, so a missing stroke label is filled from bounce
    evidence only. A serve's own-side bounce is skipped: serve, own bounce, far bounce is one shot.
    """
    out, prev, serve_bounce = [], None, False  # prev = last bounce or hit, nets skipped
    for e in events:
        if (e.kind == "bounce" and prev is not None and prev.kind == "bounce" and not serve_bounce
                and None not in (e.side, prev.side) and e.side != prev.side):
            out.append(Event((prev.frame + e.frame) // 2, "hit", prev.side, "inferred"))
        out.append(e)
        if e.kind != "net":
            serve_bounce = (e.kind == "bounce" and prev is not None and prev.kind == "serve"
                            and e.side is not None and e.side == prev.side)
            prev = e
    return out


def rally_winner(events: Sequence[Event]) -> str | None:
    """The last hitter wins iff their last shot landed legally; None = unjudgeable or a let (no point).

    Legal: the first bounce after the hit is on the opponent's side. For a serve that is the
    last hit: own side first, then opponent side. Markup `net` events (ball crossing) are ignored.
    Unlabelled strokes are inferred from bounces on opposite sides (see _infer_hits).
    """
    return verdict(events)[0]


def verdict(events: Sequence[Event]) -> tuple[str | None, list[Event]]:
    """Return both the winner and the evidence including inferred strokes."""
    evidence = _infer_hits(sorted(events, key=lambda e: e.frame))
    return _winner(evidence), evidence


def _is_let(events: list[Event]) -> bool:
    """ITTF Statutes 2026, Law 2.9.1.1: a service that touches the net assembly, if otherwise correct, is a let.
    Law 2.5.4: a let is not scored. A serve that touches the net and is not correct stays a fault (Law 2.10.1.1)."""
    serve = next((i for i, e in enumerate(events) if e.kind == "serve"), None)
    if serve is None:
        return False
    path = []
    for e in events[serve + 1:]:
        if e.kind == "hit":
            break
        if e.kind == "bounce" or (e.kind == "net" and e.detail == "touch" and not (path and path[-1].kind == "net")):
            path.append(e)  # touches in a row (the ball rolled on the net cord) count once
    side = events[serve].side
    return ([e.kind for e in path[:3]] == ["bounce", "net", "bounce"]
            and side is not None and (path[0].side, path[2].side) == (side, _other(side)))


def _winner(events: list[Event]) -> str | None:
    hits = [i for i, e in enumerate(events) if e.kind in ("hit", "serve")]
    if not hits or _is_let(events):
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
    # too few bounces: no bounce on the opponent side
    return last.side if len(sides) >= len(want) else _other(last.side)
