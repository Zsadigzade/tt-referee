"""Train the three-frame WASB position detector on OpenTTGames."""

import json
import signal
import shutil
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

import cv2
import numpy as np
import torch
import yaml
from torch.utils.data import DataLoader, Dataset

# scripts/prepare_kaggle.py supplies these definitions inline for the script kernel.
if "WASB_YAML" not in globals():
    if __package__:
        from .ball_data import HEIGHT, WIDTH, UNKNOWN, extract_windows, heatmap_target
        from .hrnet import HRNet
    else:
        from ball_data import HEIGHT, WIDTH, UNKNOWN, extract_windows, heatmap_target
        from hrnet import HRNet

    WASB_YAML = Path(__file__).with_name("wasb.yaml").read_text()

TRAIN = ("game_1", "game_2", "game_3", "game_4")
VAL = "game_5"
OSAI = "https://lab.osai.ai/datasets/openttgames/data"
BATCH = 4
EPOCHS = 12
OUTPUT = Path("/kaggle/working")
Sample = tuple[Path, np.ndarray]


def build_model() -> torch.nn.Module:
    model = HRNet(yaml.safe_load(WASB_YAML))
    model.init_weights()
    return model


def download(path: Path) -> None:
    print(f"Downloading {path.name}", flush=True)
    with urllib.request.urlopen(f"{OSAI}/{path.name}", timeout=90) as response, path.open("wb") as out:
        shutil.copyfileobj(response, out, 1 << 20)


def prepare_game(name: str, root: Path) -> list[Sample]:
    """Cache each triplet as one vertical JPEG, keeping only one video at a time."""
    if name not in (*TRAIN, VAL):
        raise ValueError(f"unexpected game {name}")
    archive, video = root / f"{name}.zip", root / f"{name}.mp4"
    samples = []
    try:
        download(archive)
        with zipfile.ZipFile(archive) as z:
            labels = json.loads(z.read("ball_markup.json"))
        download(video)
        for i, (window, points) in enumerate(extract_windows(video, labels)):
            path = root / f"{name}_{i}.jpg"
            if not cv2.imwrite(str(path), window.reshape(3 * HEIGHT, WIDTH, 3), [cv2.IMWRITE_JPEG_QUALITY, 96]):
                raise OSError(f"cannot cache {path}")
            samples.append((path, points))
    finally:
        archive.unlink(missing_ok=True)
        video.unlink(missing_ok=True)
    if not samples:
        raise ValueError(f"no labelled windows for {name}")
    print(f"{name}: {len(samples)} windows", flush=True)
    return samples


class Windows(Dataset):
    def __init__(self, samples: list[Sample], training: bool):
        self.samples = samples
        self.training = training

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, index: int) -> tuple[np.ndarray, ...]:
        path, points = self.samples[index]
        frames = cv2.imread(str(path)).reshape(3, HEIGHT, WIDTH, 3)
        x = frames.transpose(0, 3, 1, 2).reshape(9, HEIGHT, WIDTH)
        if not self.training:
            return x, points[-1]
        targets = np.stack([heatmap_target(*p) for p in points])
        return x, targets, points[:, 0] != UNKNOWN


def loader(samples: list[Sample], training: bool) -> DataLoader:
    return DataLoader(Windows(samples, training), batch_size=BATCH, shuffle=training,
                      num_workers=2, pin_memory=True, persistent_workers=True)


def normalize(x: torch.Tensor) -> torch.Tensor:
    """Match Detector._prep, including BGR order."""
    x = x.float() / 255
    mean = x.new_tensor([0.485, 0.456, 0.406] * 3)
    std = x.new_tensor([0.229, 0.224, 0.225] * 3)
    return ((x - mean[:, None, None]) / std[:, None, None]).contiguous(memory_format=torch.channels_last)


def heatmap_loss(logits: torch.Tensor, target: torch.Tensor, valid: torch.Tensor) -> torch.Tensor:
    """Weight Gaussian foreground pixels to counter the large empty background."""
    error = (logits.float().sigmoid() - target).square()
    per_frame = (error * (1 + 1000 * target)).mean(dim=(-2, -1))
    return (per_frame * valid).sum() / valid.sum().clamp_min(1)


def train_epoch(model: torch.nn.Module, batches: DataLoader, optimizer: torch.optim.Optimizer,
                scaler: torch.amp.GradScaler) -> float:
    model.train()
    total = torch.zeros((), device="cuda")
    for x, target, valid in batches:
        x = normalize(x.cuda(non_blocking=True))
        optimizer.zero_grad(set_to_none=True)
        with torch.autocast("cuda"):
            logits = model(x)[0]
        loss = heatmap_loss(logits, target.cuda(non_blocking=True), valid.cuda(non_blocking=True))
        scaler.scale(loss).backward()
        scaler.step(optimizer)
        scaler.update()
        total += loss.detach() * len(x)
    return total.item() / len(batches.dataset)


def counts(logits: torch.Tensor, points: torch.Tensor) -> torch.Tensor:
    """Correct, present and predicted counts on labelled window endpoints."""
    peak, index = logits.flatten(1).max(dim=1)
    xy = torch.stack((index % WIDTH, index // WIDTH), dim=1)
    present = points[:, 0] >= 0
    predicted = (peak > 0) & (points[:, 0] != UNKNOWN)
    close = (xy - points).square().sum(dim=1) <= 4**2
    correct = present & predicted & close
    return torch.stack((correct.sum(), present.sum(), predicted.sum()))


@torch.no_grad()
def validate(model: torch.nn.Module, batches: DataLoader) -> tuple[float, float]:
    model.eval()
    totals = torch.zeros(3, device="cuda", dtype=torch.long)
    for x, points in batches:
        x = normalize(x.cuda(non_blocking=True))
        with torch.autocast("cuda"):
            logits = model(x)[0][:, -1]
        totals += counts(logits, points.cuda(non_blocking=True))
    correct, present, predicted = totals.tolist()
    return correct / max(1, present), correct / max(1, predicted)


def fit(train: DataLoader, val: DataLoader, deadline: float) -> None:
    model = build_model().to(device="cuda", memory_format=torch.channels_last)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.001)
    scaler = torch.amp.GradScaler("cuda")
    history = []
    best = -1.0
    for epoch in range(1, EPOCHS + 1):
        start = time.monotonic()
        loss = train_epoch(model, train, optimizer, scaler)
        recall, precision = validate(model, val)
        row = dict(epoch=epoch, train_loss=loss, val_recall_4px=recall, val_precision=precision)
        print(row, flush=True)
        history.append(row)
        f1 = 2 * recall * precision / max(recall + precision, 1e-12)
        if f1 > best:
            checkpoint = OUTPUT / "best.tmp"
            torch.save(model.state_dict(), checkpoint)
            checkpoint.replace(OUTPUT / "best.pt")
            best = f1
        log = OUTPUT / "log.tmp"
        log.write_text(json.dumps(history, indent=2, allow_nan=False))
        log.replace(OUTPUT / "train_log.json")
        if time.monotonic() + 1.1 * (time.monotonic() - start) >= deadline:
            break


class BudgetExpired(Exception):
    """Stop the Kaggle process before four hours, including data preparation."""


def stop_training(signum: int, frame: object) -> None:
    raise BudgetExpired


def main() -> None:
    if not torch.cuda.is_available():
        raise RuntimeError("Enable a GPU in the Kaggle kernel")
    torch.manual_seed(0)
    cv2.setNumThreads(1)
    deadline = time.monotonic() + 225 * 60
    signal.signal(signal.SIGALRM, stop_training)
    signal.alarm(230 * 60)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            train = [sample for name in TRAIN for sample in prepare_game(name, root)]
            val = prepare_game(VAL, root)
            fit(loader(train, True), loader(val, False), deadline)
    except BudgetExpired:
        if not (OUTPUT / "train_log.json").exists():
            raise RuntimeError("Time budget expired before the first full epoch")
        print("Time budget reached. Keeping completed epochs.")
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    main()
