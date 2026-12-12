"""ITTF score keeping: game to 11, win by 2, serve every 2 points (every point from 10-10)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

SIDES = ("left", "right")


@dataclass
class ScoreState:
    left: int
    right: int
    server: str
    games_left: int
    games_right: int


def _other(side: str) -> str:
    return "right" if side == "left" else "left"


def _server(game_first: str, played: int) -> str:
    turns = played // 2 if played < 20 else played - 10  # 20 points played = 10-10, then one point per turn
    return game_first if turns % 2 == 0 else _other(game_first)


def timeline(first_server: str, winners: Sequence[str]) -> list[ScoreState]:
    """Score state after each point. Sides are image sides; no end-switching."""
    if first_server not in SIDES:
        raise ValueError(f"first_server must be left or right, got {first_server!r}")
    game_first, pts, games, out = first_server, {"left": 0, "right": 0}, {"left": 0, "right": 0}, []
    for w in winners:
        if w not in SIDES:
            raise ValueError(f"winner must be left or right, got {w!r}")
        pts[w] += 1
        if pts[w] >= 11 and pts[w] - pts[_other(w)] >= 2:
            games[w] += 1
            pts = {"left": 0, "right": 0}
            game_first = _other(game_first)
        out.append(ScoreState(pts["left"], pts["right"], _server(game_first, pts["left"] + pts["right"]),
                              games["left"], games["right"]))
    return out
