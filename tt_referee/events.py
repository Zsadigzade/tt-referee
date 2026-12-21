"""Extract hits and bounces from full-resolution ball positions."""

import json
from math import hypot
from pathlib import Path

from .labels import Event

Track = dict[int, tuple[float, float, float]]


def read_track(path: Path) -> Track:
    return {int(f): tuple(p) for f, p in json.loads(path.read_text()).items()}


def rally_events(ball: Track, net_x: float, start: int, end: int, server: str | None,
                 fps: float = 120) -> list[Event]:
    track = {f: ball[f] for f in range(start, end + 1) if f in ball}
    events = [Event(start, "serve", server)]
    events.extend(e for e in from_track(track, net_x, fps) if e.frame > start)
    return events

MAX_GAP = 5  # maximum number of missing frames to interpolate
SMOOTH_RADIUS = 1 / 60  # seconds on either side of the moving average
LOOK = 1 / 30  # seconds over which to measure motion before and after a turn
MIN_MOVE = 3  # pixels of sustained motion needed to reject jitter
DEBOUNCE = 1 / 15  # seconds between changes of the same kind
MAX_SPEED = 12_000  # pixels per second, about 30 m/s at the table; a faster jump is another object, not the ball
NET_CORD = 20  # pixels from the net; on game_1..5 no labelled bounce is this close, but the ball clipping the net is


def _segments(track, reach):
    """Split detections into paths the ball could fly: at most `reach` pixels per frame, no long gaps."""
    done, live = [], []
    for frame, (x, y, _) in sorted(track.items()):
        done += [p for p in live if frame - p[0] - len(p[1]) > MAX_GAP]
        live = [p for p in live if frame - p[0] - len(p[1]) <= MAX_GAP]
        near = []
        for start, points in live:
            gap = frame - start - len(points)
            distance = hypot(x - points[-1][0], y - points[-1][1])
            if distance <= reach * (gap + 1):
                near.append((distance, gap, points))
        if not near:
            live.append((frame, [(x, y)]))
            continue
        _, gap, points = min(near)
        a, b = points[-1]
        for i in range(1, gap + 1):
            t = i / (gap + 1)
            points.append((a + t * (x - a), b + t * (y - b)))
        points.append((x, y))
    return sorted(done + live)


def _smooth(values, radius):
    out = []
    for i in range(len(values)):
        window = values[max(0, i - radius):i + radius + 1]
        out.append(sum(window) / len(window))
    return out


def from_track(track: Track, net_x: float, fps: float = 120) -> list[Event]:
    """Detect turns independently in each path."""
    radius = round(fps * SMOOTH_RADIUS)
    step = max(2, round(fps * LOOK))  # at 30 fps a 1-frame look sees too little motion
    events = []
    for start, points in _segments(track, MAX_SPEED / fps):
        xs, ys = (_smooth(axis, radius) for axis in zip(*points))
        last = {}
        for i in range(step, len(points) - step):
            x, y = xs[i], ys[i]
            before, after = x - xs[i-step], xs[i+step] - x
            if min(abs(before), abs(after)) < MIN_MOVE:
                continue
            if before * after < 0:
                if not (xs[i-1] < x >= xs[i+1] or xs[i-1] > x <= xs[i+1]):
                    continue
                kind = "hit"
            elif ys[i-1] < y >= ys[i+1] and y - max(ys[i-step], ys[i+step]) >= MIN_MOVE:
                kind = "net" if abs(x - net_x) < NET_CORD else "bounce"  # a low point at the net: it touched
            else:
                continue
            # Net crossings are ignored by the rally judge.
            if kind in last and i - last[kind] < fps * DEBOUNCE:
                continue
            last[kind] = i
            events.append(Event(start + i, kind, "left" if x < net_x else "right", "touch" if kind == "net" else ""))
    return sorted(events, key=lambda e: e.frame)
