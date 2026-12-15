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
    """Score state after each point, by image side. Players change ends after every game, so the games won swap
    sides. The other player opens the next game, from the end the last opener left: the same image side.

    shortcut: the change of ends at 5 points in a deciding game is not made, because the match length is unknown.
    After that point the score is on the wrong sides; add a best-of input when full matches must be scored.
    """
    if first_server not in SIDES:
        raise ValueError(f"first_server must be left or right, got {first_server!r}")
    pts, games, out = {"left": 0, "right": 0}, {"left": 0, "right": 0}, []
    for w in winners:
        if w not in SIDES:
            raise ValueError(f"winner must be left or right, got {w!r}")
        pts[w] += 1
        if pts[w] >= 11 and pts[w] - pts[_other(w)] >= 2:
            games[w] += 1
            games = {"left": games["right"], "right": games["left"]}
            pts = {"left": 0, "right": 0}
        out.append(ScoreState(pts["left"], pts["right"], _server(first_server, pts["left"] + pts["right"]),
                              games["left"], games["right"]))
    return out
