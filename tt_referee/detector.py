"""BlurBall ball detector on OpenVINO: 3 frames in, one heatmap per frame out.

Pre/post-processing follows BlurBall (runners/inference.py, detectors/blurball_postprocessor.py):
BGR frames stretched to 512x288, ImageNet mean/std, sigmoid, threshold, connected components,
heatmap-weighted centroid of the strongest blob, scaled back to video pixels.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import cv2
import numpy as np

IN_W, IN_H, FRAMES_IN = 512, 288, 3
MEAN = np.array([0.485, 0.456, 0.406], np.float32)  # applied to BGR channels as-is, like BlurBall
STD = np.array([0.229, 0.224, 0.225], np.float32)


def prep(frame: np.ndarray) -> np.ndarray:
    x = cv2.resize(frame, (IN_W, IN_H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    return ((x - MEAN) / STD).transpose(2, 0, 1)


def decode(logits: np.ndarray, h: int, w: int, threshold: float) -> tuple[float, float, float] | None:
    hm = 1 / (1 + np.exp(-logits))
    mask = hm > threshold
    if not mask.any():
        return None
    _, labels = cv2.connectedComponents(mask.astype(np.uint8))
    weights = np.where(mask, hm, 0).ravel()
    lab = labels.ravel()
    sums = np.bincount(lab, weights)
    best = int(np.argmax(sums[1:])) + 1
    ys, xs = np.divmod(np.flatnonzero(lab == best), IN_W)
    wb = weights[lab == best]
    x, y = float(xs @ wb / sums[best]), float(ys @ wb / sums[best])
    return x * w / IN_W, y * h / IN_H, float(sums[best])


class Detector:
    # shortcut: step=3 (non-overlapping triplets) at threshold 0.5; BlurBall recommends step=1 with 0.7,
    # which costs 3x the inferences. Revisit once real weights exist and recall is measured.
    def __init__(self, model_xml: Path, device: str = "GPU", threshold: float = 0.5):
        import openvino as ov

        core = ov.Core()
        available = core.available_devices
        if device == "GPU" and device not in available:
            device = next((d for d in available if d.startswith("GPU")), device)
        if device not in available:
            print(f"OpenVINO device {device} not available ({available}); using CPU")
            device = "CPU"
        self.device, self.threshold = device, threshold
        self.model = core.compile_model(str(model_xml), device)
        print(f"BlurBall on {device}: {core.get_property(device, 'FULL_DEVICE_NAME')}")

    def detect(self, frames: list[np.ndarray]) -> list[tuple[float, float, float] | None]:
        """One (x, y, score) in original video pixels per frame, None when nothing is above threshold."""
        out = []
        for i in range(0, len(frames), FRAMES_IN):
            chunk = frames[i:i + FRAMES_IN]
            padded = chunk + [chunk[-1]] * (FRAMES_IN - len(chunk))  # repeat the last frame to fill a triplet
            x = np.concatenate([prep(f) for f in padded])[None]
            logits = self.model(x)[0][0]
            h, w = chunk[0].shape[:2]
            out += [decode(logits[k], h, w, self.threshold) for k in range(len(chunk))]
        return out


def run_video(video: Path, det: Detector, out: Path, max_frames: int | None = None,
              progress=None) -> tuple[float, int, int]:
    """Write zero-based detections and return the video frame rate, width and height."""
    # shortcut: synchronous inference, one triplet at a time; use AsyncInferQueue if end-to-end fps matters
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise FileNotFoundError(f"cannot open video {video}")
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        found = _detect_frames(cap, video, det, max_frames, progress)
    finally:
        cap.release()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(found))
    return fps, width, height


def _detect_frames(cap, video, det, max_frames, progress):
    found, frame_no = {}, 0
    total = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    while max_frames is None or frame_no < max_frames:
        n = FRAMES_IN if max_frames is None else min(FRAMES_IN, max_frames - frame_no)
        chunk = []
        for _ in range(n):
            ok, f = cap.read()
            if not ok:
                failed = frame_no + len(chunk)
                if failed < cap.get(cv2.CAP_PROP_FRAME_COUNT):
                    logging.getLogger(__name__).warning("Failed to read frame %d of %s, stopping", failed, video)
                break
            chunk.append(f)
        if not chunk:
            break
        for k, r in enumerate(det.detect(chunk)):
            if r:
                found[str(frame_no + k)] = [round(r[0], 1), round(r[1], 1), round(r[2], 3)]
        frame_no += len(chunk)
        if progress and total > 0:
            progress(min(1, frame_no / total))
        if len(chunk) < n:  # end of video
            break
    return found
