"""Load OpenTTGames markup + Extended OpenTTGames labels and cut them into rallies.

"left"/"right" are image sides. Markup gives bounce/net frames and ball x;
extended labels give strokes (serve/hit) and rally endings.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .download import NAMES

FULL_W, FULL_H = 1920, 1080  # OpenTTGames videos and ball_markup; masks are downscaled
BALL_WINDOW = 4  # frames to look either side when the ball is absent at an event

# ending kind -> does the side in the prefix (who caused the ending) win the point?
ENDINGS = {
    "winner": True, "double_bounce": True,
    "net": False, "out": False, "miss_on_own_side": False, "not_hitting_ball": False,
}
# labels in the extended files that are not strokes or endings; bounce/net come from markup
IGNORED = {"bounce", "net", "empty_event", "point"}


class VideoError(ValueError):
    """The message is shown to the user."""


def _header(video: Path) -> tuple[float, int, int]:
    import cv2

    cap = cv2.VideoCapture(str(video))
    fps, w, h = (cap.get(p) for p in (cv2.CAP_PROP_FPS, cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    return fps, int(w), int(h)


def check_size(name: str, width: int, height: int) -> None:
    if (width, height) != (FULL_W, FULL_H):
        raise VideoError(f"The labels of {name} need a {FULL_W}x{FULL_H} video, but this one is {width}x{height}. "
                         "Use the original video, or rename the file to process it without labels.")


def frame_rate(name: str, root: Path = Path("data"), video: Path | None = None) -> float:
    """Frames per second: 120 for the OpenTTGames videos, otherwise read from the video file."""
    if name in NAMES:
        return 120
    video = video or root / "videos" / f"{name}.mp4"
    if not video.is_file():
        raise VideoError(f"The frame rate of {name} is unknown: there is no {video.as_posix()}. State it with --fps.")
    fps = _header(video)[0]
    if not fps > 0:
        raise VideoError(f"Cannot read the frame rate of {video.as_posix()}. State it with --fps.")
    return fps


@dataclass(frozen=True)
class Event:
    frame: int
    kind: str  # bounce, net, hit, serve, ending
    side: str | None
    detail: str = ""  # ending kind for kind == "ending"


@dataclass(frozen=True)
class Rally:
    video: str
    start: int
    end: int
    server: str | None
    ending: str
    truth_winner: str
    events: tuple[Event, ...]


def _split_ending(label: str) -> tuple[str, str]:
    side, _, kind = label.partition("_")
    if side not in ("left", "right") or kind not in ENDINGS:
        raise ValueError(f"not an ending label: {label!r}")
    return side, kind


def winner_from_ending(label: str) -> str:
    side, kind = _split_ending(label)
    other = "right" if side == "left" else "left"
    return side if ENDINGS[kind] else other


def net_x(name: str, root: Path = Path("data")) -> float:
    """Horizontal centre (mean x) of table pixels in the first mask, in full-res pixels."""
    video = root / "videos" / f"{name}.mp4"
    if name not in NAMES and video.is_file():  # without the video its size is unknown
        check_size(name, *_header(video)[1:])
    masks = sorted((root / "markup" / name / "segmentation_masks").glob("*.png"), key=lambda p: int(p.stem))
    if not masks:
        raise FileNotFoundError(f"no segmentation masks for {name} under {root}")
    with Image.open(masks[0]) as im:
        table = im.convert("RGB").getchannel("R")  # R = table, G = people, B = scoreboard
        w = table.width
        xs = [i % w for i, v in enumerate(table.tobytes()) if v > 127]
    if not xs:
        raise ValueError(f"no table pixels in {masks[0]}")
    return (sum(xs) / len(xs) + 0.5) * FULL_W / w


def table_box(name: str, root: Path = Path("data")) -> tuple[float, float, float, float]:
    """Left, top, right, bottom of the table in the first mask, in full-res pixels."""
    masks = sorted((root / "markup" / name / "segmentation_masks").glob("*.png"), key=lambda p: int(p.stem))
    with Image.open(masks[0]) as im:
        box = im.convert("RGB").getchannel("R").point(lambda v: 255 * (v > 127)).getbbox()
        return tuple(v * full / size for v, full, size in zip(box, (FULL_W, FULL_H) * 2, im.size * 2))


def _ball_x(ball: dict, frame: int) -> float | None:
    """Ball x at frame, else nearest labelled frame within BALL_WINDOW, else None."""
    for f in [frame] + [frame + s * d for d in range(1, BALL_WINDOW + 1) for s in (-1, 1)]:
        p = ball.get(str(f))
        if p and p["x"] >= 0:
            return p["x"]
    return None


def _events(name: str, root: Path) -> list[Event]:
    markup = root / "markup" / name
    marks = json.loads((markup / "events_markup.json").read_text())
    ball = json.loads((markup / "ball_markup.json").read_text())
    nx = net_x(name, root)
    events = []
    for f, kind in marks.items():
        if kind in ("bounce", "net"):
            x = _ball_x(ball, int(f))
            side = None if x is None else ("left" if x < nx else "right")
            events.append(Event(int(f), kind, side))
        elif kind != "empty_event":
            raise ValueError(f"{name}: unknown markup event {kind!r} at frame {f}")
    for f, label in json.loads((root / "extended" / f"{name}.json").read_text()).items():
        if label in IGNORED:
            continue
        if " " in label:  # stroke: "{side}_{hand}_{technique} ..."
            side, _, tech = label.split()[0].split("_", 2)
            events.append(Event(int(f), "serve" if tech == "serve" else "hit", side))
        else:
            side, kind = _split_ending(label)
            events.append(Event(int(f), "ending", side, kind))
    return sorted(events, key=lambda e: e.frame)


def load_video(name: str, root: Path = Path("data")) -> list[Rally]:
    events = _events(name, root)
    rallies, prev_end, prev = [], -1, None
    for end in (e for e in events if e.kind == "ending"):
        if prev and (end.side, end.detail) == (prev.side, prev.detail) and end.frame - prev.frame <= 2:
            # Allow one frame of jitter beyond the one-frame duplicate in game_2 (76387/76388).
            continue
        prev = end
        between = [e for e in events if prev_end < e.frame < end.frame]
        serves = [e for e in between if e.kind == "serve"]
        strokes = [e for e in between if e.kind in ("serve", "hit")]
        if serves:  # last serve wins: an earlier one was a let or warm-up
            start, server = serves[-1].frame, serves[-1].side
        else:  # clip starts mid-rally: begin at the first stroke after the previous ending
            start, server = (strokes[0].frame if strokes else end.frame), None
        rallies.append(Rally(
            video=name, start=start, end=end.frame, server=server, ending=end.detail,
            truth_winner=winner_from_ending(f"{end.side}_{end.detail}"),
            events=tuple(e for e in between if e.frame >= start),
        ))
        prev_end = end.frame
    return rallies
