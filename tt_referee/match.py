"""Match JSON (zero-based inclusive frames, image sides left/right).

{name: string, fps: number, rallies: [Rally]}
Rally = {start: int, end: int, server: side|null, events: [Event],
         predicted: side|null, score: Score, truth?: side, correct?: bool}
Event = {frame: int, kind: serve|hit|bounce|net (net = the ball touched the net), side: side|null,
         source: label|track|inferred}
Score = {left: int, right: int, games_left: int, games_right: int, server: side|null}
Scores belong to the player now on that side: players change ends after each game, so the
games swap sides. Scores follow predictions. Unknown points leave the score unchanged. If the opening
server is unknown, the next server remains null. Videos without labels are cut
automatically: no truth or correct, and the root also contains events: [Event]
(everything seen, also between rallies). message?: string holds warnings for the user.
fps is the file's playback rate, for seeking. Slow motion plays slower than it was filmed.
"""

from dataclasses import asdict
from pathlib import Path

from . import cut, events, judge, labels, score

LOW_FPS = 100  # the detector learned from 120 fps video; on one real 30 fps clip its median error was 60 px


def _event(e: labels.Event) -> dict:
    source = "label" if e.kind == "serve" else "track"
    if e.detail == "inferred":
        source = "inferred"
    return dict(frame=e.frame, kind=e.kind, side=e.side, source=source)


def build_rallies(track: events.Track, net_x: float, cuts: list[tuple[int, int, str | None]],
                  fps: float = 120) -> list[dict]:
    """Judge chronological cuts independently of any ground truth."""
    return _score([(*c, events.rally_events(track, net_x, *c, fps)) for c in cuts])


def _score(cuts: list[tuple[int, int, str | None, list[labels.Event]]]) -> list[dict]:
    rallies = []
    for start, end, server, seen in cuts:
        winner, evidence = judge.verdict(seen)
        rallies.append(dict(start=start, end=end, server=server, predicted=winner,
                            events=[_event(e) for e in evidence]))
    if not cuts:
        return []
    first = cuts[0][2]
    winners = [r["predicted"] for r in rallies if r["predicted"]]
    states = iter(score.timeline(first or "left", winners))
    current = dict(left=0, right=0, games_left=0, games_right=0, server=first)
    for rally in rallies:
        if rally["predicted"]:
            current = asdict(next(states))
            if first is None:
                current["server"] = None
        rally["score"] = current
    return rallies


def build(name: str, track: events.Track, root: Path = Path("data"), fps: float = 120,
          width: int = labels.FULL_W, table: tuple[float, float, float, float] | None = None,
          capture_fps: float | None = None, height: int = labels.FULL_H) -> dict:
    """`table` is the table box (left, top, right, bottom) in video pixels, for videos without labels.

    `fps` is the file's rate. `capture_fps` is the rate it was filmed at, if that differs (slow motion).
    """
    result = dict(name=name, fps=fps, rallies=[])
    rate = capture_fps or fps  # ball timing follows the camera, not the playback
    if rate < LOW_FPS:
        result["message"] = (f"Warning: {rate:g} frames per second is too low for reliable ball detection; film at"
                             " 120. If this is slow motion, state the rate it was filmed at (capture fps). ")
    if not (root / "extended" / f"{name}.json").is_file():
        net_x = (table[0] + table[2]) / 2 if table else width / 2
        seen = events.from_track(track, net_x, rate)
        if table:
            seen = cut.on_table(seen, track, table)
        found = [(max(0, r[0].frame), r[-1].frame, r[0].side, r) for r in cut.rallies(seen, rate)]
        result.update(rallies=_score(found), events=[_event(e) for e in seen],
                      message=result.get("message", "") + f"{len(found)} rallies found automatically. Check them: some can be missing or wrong."
                              + ("" if table else " No table position given, so the net is assumed mid-picture"
                                                  " and floor bounces count."))
        return result
    labels.check_size(name, width, height)
    truth = labels.load_video(name, root)
    cuts = [(r.start, r.end, r.server) for r in truth]
    rallies = build_rallies(track, labels.net_x(name, root), cuts, rate)
    for rally, label in zip(rallies, truth, strict=True):
        rally.update(truth=label.truth_winner, correct=rally["predicted"] == label.truth_winner)
    result["rallies"] = rallies
    return result


def from_file(name: str, detections: Path | None = None, fps: float | None = None, video: Path | None = None,
              **kwargs) -> dict:
    track = events.read_track(detections or Path("data/detections") / f"{name}.json")
    return build(name, track, fps=fps or labels.frame_rate(name, video=video), **kwargs)
