"""Export BlurBall (table tennis ball detector) to ONNX, then OpenVINO IR.

    uv run python scripts/export_blurball.py [--weights ckpt.pth] [--repo data/vendor/BlurBall]

Without --weights the model gets RANDOM weights (fixed seed): fine for speed benchmarks, useless for detection.
Needs the [export] extra (torch CPU, onnx, omegaconf).
"""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

import openvino as ov
import torch
from omegaconf import OmegaConf

INPUT = (1, 9, 288, 512)  # 3 frames x BGR, 288x512 (configs/model/blurball.yaml)


def build(repo: Path, weights: Path | None) -> torch.nn.Module:
    # load models/blurball.py on its own: models/__init__.py imports every model and their extra deps
    spec = importlib.util.spec_from_file_location("blurball", repo / "src" / "models" / "blurball.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cfg = OmegaConf.load(repo / "src" / "configs" / "model" / "blurball.yaml")  # needs both cfg["x"] and cfg.X
    torch.manual_seed(0)
    model = mod.BlurBall(cfg)
    if weights:
        state = torch.load(weights, map_location="cpu")["model_state_dict"]
        model.load_state_dict({k.removeprefix("module."): v for k, v in state.items()})
    else:
        print("\n" + "!" * 72 + "\n!!! WARNING: no --weights given: RANDOM weights (seed 0).\n"
              "!!! The exported model is only good for speed tests; it detects nothing.\n" + "!" * 72 + "\n")
    return model.eval()


class Heatmaps(torch.nn.Module):
    """BlurBall returns {0: logits}; ONNX wants a plain tensor (B, 3, 288, 512) of logits."""

    def __init__(self, model: torch.nn.Module):
        super().__init__()
        self.model = model

    def forward(self, x):
        return self.model(x)[0]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--weights", type=Path)
    p.add_argument("--repo", type=Path, default=Path("data/vendor/BlurBall"))
    p.add_argument("--out", type=Path, default=Path("data/models/blurball.xml"))
    args = p.parse_args()

    net = Heatmaps(build(args.repo, args.weights))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    onnx_path = args.out.with_suffix(".onnx")
    torch.onnx.export(net, torch.zeros(INPUT), str(onnx_path), opset_version=17,
                      input_names=["frames"], output_names=["logits"], dynamo=False)
    ov.save_model(ov.convert_model(onnx_path), args.out)  # FP16-compressed weights by default
    print(f"wrote {onnx_path} and {args.out}")


if __name__ == "__main__":
    main()
