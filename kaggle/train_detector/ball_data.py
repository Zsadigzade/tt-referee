"""OpenTTGames triplets and position heatmaps, independent of torch and Kaggle."""

from collections import deque
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np

WIDTH, HEIGHT = 512, 288
Labels = dict[str, dict[str, int]]
UNKNOWN = -2  # unlabelled context or incomplete position, excluded from loss


def scaled_points(labels: Labels, end: int, size: tuple[int, int]) -> np.ndarray:
    """Return three (x, y) pairs in heatmap pixels. -1 is an explicit negative."""
    width, height = size
    points = np.full((3, 2), UNKNOWN, np.float32)
    for i, frame in enumerate(range(end - 2, end + 1)):
        p = labels.get(str(frame))
        if p is None:
            continue
        if p["x"] == -1:
            points[i] = -1
        elif p["y"] >= 0:
            points[i] = p["x"] * WIDTH / width, p["y"] * HEIGHT / height
    return points


def heatmap_target(x: float, y: float, sigma: float = 2.0) -> np.ndarray:
    """Gaussian centred on the nearest heatmap pixel, or zeros for absent balls."""
    target = np.zeros((HEIGHT, WIDTH), np.float32)
    if x < 0:
        return target
    cx, cy = min(round(x), WIDTH - 1), min(round(y), HEIGHT - 1)
    r = int(4 * sigma)
    xs = slice(max(0, cx - r), min(WIDTH, cx + r + 1))
    ys = slice(max(0, cy - r), min(HEIGHT, cy + r + 1))
    yy, xx = np.ogrid[ys, xs]
    target[ys, xs] = np.exp(-((xx - cx)**2 + (yy - cy)**2) / (2 * sigma**2))
    return target


def extract_windows(video: Path, labels: Labels) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Yield chronological BGR triplets and scaled positions for labelled endpoints."""
    ends = {int(key) for key in labels if int(key) >= 2}
    if not ends:
        return
    needed = {end - offset for end in ends for offset in range(3)}
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise FileNotFoundError(f"cannot open {video}")
    window = deque(maxlen=3)
    try:
        for index in range(max(ends) + 1):
            if not cap.grab():
                raise ValueError(f"{video} ended before frame {index}")
            if index not in needed:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError(f"cannot decode {video} frame {index}")
            window.append(cv2.resize(frame, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA))
            if index in ends:
                h, w = frame.shape[:2]
                yield np.stack(window), scaled_points(labels, index, (w, h))
    finally:
        cap.release()
