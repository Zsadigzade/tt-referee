"""Run the trained WASB detector on the seven OpenTTGames test videos."""

import json
import shutil
import tempfile
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np
import torch
import yaml

# scripts/prepare_kaggle.py supplies these definitions inline.
if "WASB_YAML" not in globals():
    from kaggle.train_detector.hrnet import HRNet
    from tt_referee.detector import FRAMES_IN, IN_H, IN_W, decode, prep

    WASB_YAML = (Path(__file__).parents[1] / "train_detector" / "wasb.yaml").read_text()

OSAI = "https://lab.osai.ai/datasets/openttgames/data"
OUTPUT = Path("/kaggle/working")
BATCH = 16


def build_model() -> torch.nn.Module:
    root = Path("/kaggle/input")
    weights = root / "tt-ball-detector" / "best.pt"
    if not weights.is_file():
        weights = next(root.rglob("best.pt"), None)
    if weights is None:
        raise FileNotFoundError("Missing best.pt under /kaggle/input. Attach the tt-ball-detector output.")
    model = HRNet(yaml.safe_load(WASB_YAML))
    model.init_weights()
    model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    return model.cuda().eval()


@torch.inference_mode()
def run_video(video: Path, model: torch.nn.Module) -> None:
    start = time.perf_counter()
    found, frame_no = {}, 0
    batch = np.empty((BATCH * FRAMES_IN, 3, IN_H, IN_W), np.float32)
    cap = cv2.VideoCapture(str(video))
    try:
        while True:
            n = 0
            while n < len(batch):
                ok, frame = cap.read()
                if not ok:
                    break
                h, w = frame.shape[:2]
                batch[n] = prep(frame)
                n += 1
            if not n:
                break
            end = n + (-n % FRAMES_IN)
            batch[n:end] = batch[n - 1]
            x = torch.from_numpy(batch[:end]).reshape(-1, 3 * FRAMES_IN, IN_H, IN_W).cuda()
            with torch.autocast("cuda", dtype=torch.float16):
                logits = model(x)[0]
            for heatmap in logits.flatten(0, 1)[:n].float().cpu().numpy():
                r = decode(heatmap, h, w, 0.5)
                if r:
                    found[str(frame_no)] = [round(r[0], 1), round(r[1], 1), round(r[2], 3)]
                frame_no += 1
            if n < len(batch):
                break
    finally:
        cap.release()
    if not frame_no:
        raise ValueError(f"No frames decoded from {video}")
    (OUTPUT / f"{video.stem}.json").write_text(json.dumps(found))
    fps = frame_no / (time.perf_counter() - start)
    print(f"{video.stem}: {frame_no} frames, {len(found)} detections, {fps:.1f} fps", flush=True)


def main() -> None:
    model = build_model()
    for i in range(1, 8):
        with tempfile.TemporaryDirectory() as root:
            video = Path(root) / f"test_{i}.mp4"
            print(f"Downloading {video.name}", flush=True)
            with urllib.request.urlopen(f"{OSAI}/{video.name}", timeout=90) as response, video.open("wb") as out:
                shutil.copyfileobj(response, out, 1 << 20)
            run_video(video, model)


if __name__ == "__main__":
    main()
