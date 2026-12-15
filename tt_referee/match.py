"""Match JSON (zero-based inclusive frames, image sides left/right).

{name: string, fps: number, rallies: [Rally]}
Rally = {start: int, end: int, server: side|null, events: [Event],
         predicted: side|null, score: Score, truth?: side, correct?: bool}
Event = {frame: int, kind: serve|hit|bounce, side: side|null, source: label|track|inferred}
Score = {left: int, right: int, games_left: int, games_right: int, server: side|null}
Scores follow predictions. Unknown points leave the score unchanged. If the opening
server is unknown, the next server remains null. Without cuts, rallies is empty
and the root also contains events: [Event] and message: string.
"""

from dataclasses import asdict
from pathlib import Path

from . import events, judge, labels, score


def _event(e: labels.Event) -> dict:
    source = "label" if e.kind == "serve" else "track"
    if e.detail == "inferred":
        source = "inferred"
    return dict(frame=e.frame, kind=e.kind, side=e.side, source=source)


def build_rallies(track: events.Track, net_x: float, cuts: list[tuple[int, int, str | None]],
                  fps: float = 120) -> list[dict]:
    """Judge chronological cuts independently of any ground truth."""
    rallies = []
    for start, end, server in cuts:
        winner, evidence = judge.verdict(events.rally_events(track, net_x, start, end, server, fps))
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
          width: int = labels.FULL_W) -> dict:
    result = dict(name=name, fps=fps, rallies=[])
    if not (root / "extended" / f"{name}.json").is_file():
        result.update(events=[_event(e) for e in events.from_track(track, width / 2, fps)],
                      message="No labels. Automatic rally cuts are unavailable. Showing raw events only.")
        return result
    truth = labels.load_video(name, root)
    cuts = [(r.start, r.end, r.server) for r in truth]
    rallies = build_rallies(track, labels.net_x(name, root), cuts, fps)
    for rally, label in zip(rallies, truth, strict=True):
        rally.update(truth=label.truth_winner, correct=rally["predicted"] == label.truth_winner)
    result["rallies"] = rallies
    return result


def from_file(name: str, detections: Path | None = None) -> dict:
    return build(name, events.read_track(detections or Path("data/detections") / f"{name}.json"))
