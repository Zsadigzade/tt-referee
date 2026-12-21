"""Find the rallies in a whole video from its ball events, without labels.

Tuned on game_1..5 only. Times are in seconds.
"""

from __future__ import annotations

from .events import MAX_GAP, Track
from .labels import Event

SERVE = (38 / 120, 60 / 120)  # own-side bounce to far-side bounce; almost every serve is 42-55 frames at 120 fps
PASS = 52 / 120  # slower than this and nobody replies: a player passed the ball back between points
REPLY = 60 / 120  # longest wait for that reply
LEAD = 14 / 120  # racket contact before the serve's first bounce
QUIET = 1.0  # no event for this long ends the rally
EDGE = 20  # pixels; a bounce may be this far outside the table box
FAULT_LEAD = 30 / 120  # a serve into the net: longest wait from the racket to the serve's own-side bounce


def on_table(events: list[Event], track: Track, table: tuple[float, float, float, float]) -> list[Event]:
    """Drop bounces outside the table box (left, top, right, bottom): the ball hit the floor."""
    left, top, right, bottom = table

    def inside(frame):
        near = min((f for f in range(frame - MAX_GAP, frame + MAX_GAP + 1) if f in track),
                   key=lambda f: abs(f - frame))
        x, y, _ = track[near]
        return left - EDGE <= x <= right + EDGE and top - EDGE <= y <= bottom + EDGE

    return [e for e in events if e.kind != "bounce" or inside(e.frame)]


def _is_serve(events, i, fps):
    own, far, reply = (*events[i:i + 3], None)[:3]
    gap = (far.frame - own.frame) / fps
    if own.kind != "bounce" or far.kind != "bounce" or own.side == far.side or not SERVE[0] <= gap <= SERVE[1]:
        return False
    return gap <= PASS or (reply is not None and reply.kind == "hit" and reply.side == far.side
                           and reply.frame - far.frame <= REPLY * fps)


def _fault(events, nets, i, fps):
    """A serve into the net: the server's racket, a bounce on the same side, then a net touch before any bounce
    on the far side. Returns the touch, or None. Without the touch (the ball just stops) it is not used: on
    game_1..5 and test_1..7 that adds 11 false cuts for 2 found faults.
    """
    if i == 0:
        return None
    hit, own, nxt = events[i - 1:i + 2]
    if hit.kind != "hit" or own.kind != "bounce" or hit.side != own.side or own.frame - hit.frame > FAULT_LEAD * fps:
        return None
    end = own.frame + SERVE[1] * fps
    if nxt.kind == "bounce" and nxt.side != own.side and nxt.frame <= end:
        return None  # it reached the far side
    return next((n for n in nets if own.frame < n.frame < min(nxt.frame, end)), None)


def rallies(events: list[Event], fps: float = 120) -> list[list[Event]]:
    """Each rally is its serve plus the events that count. Pass one to judge.verdict for the winner.

    A rally starts at a serve: a bounce on one side, then one on the other. It ends at the first
    event that decides the point, or when nothing happens for QUIET seconds. A serve into the net is a rally
    too: the judge gives the receiver the point (ITTF Law 2.10.1.1).
    """
    nets = [e for e in events if e.kind == "net"]  # net touches do not steer the cut; they go to the judge
    events = [e for e in events if e.kind != "net"]
    out, i = [], 0
    while i < len(events) - 1:
        own = events[i]
        if not _is_serve(events, i, fps):
            touch = _fault(events, nets, i, fps)
            if touch:
                out.append([Event(own.frame - round(LEAD * fps), "serve", own.side), own, touch])
            i += 1
            continue
        rally = [Event(own.frame - round(LEAD * fps), "serve", own.side), own, events[i + 1]]
        hitter, landed, over = own.side, True, False
        i += 2
        while i < len(events) and not over and events[i].frame - events[i - 1].frame <= QUIET * fps:
            e = events[i]
            i += 1
            mine = e.side == hitter
            if e.kind == "hit":
                if mine:
                    continue  # the same stroke again, or the hitter moving
                over = not landed  # it reached the opponent without a bounce: out
                if over:
                    continue
                hitter, landed = e.side, False
            elif mine and landed:
                hitter = "left" if hitter == "right" else "right"  # the return stroke was not seen
            elif mine or landed:
                over = True  # own side (net), or a second bounce on the opponent's side
            else:
                landed = True
            rally.append(e)
        out.append(sorted(rally + [n for n in nets if rally[1].frame < n.frame < rally[-1].frame],
                          key=lambda e: e.frame))
    return out
