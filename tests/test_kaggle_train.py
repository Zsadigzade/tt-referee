import json
import runpy
import zipfile
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")
pytest.importorskip("yaml")

from kaggle.train_detector import train
from scripts.prepare_kaggle import prepare


def test_cache_split_and_cleanup(monkeypatch, tmp_path):
    assert train.TRAIN == ("game_1", "game_2", "game_3", "game_4")
    assert train.VAL == "game_5"

    def fake_download(path: Path):
        if path.suffix == ".zip":
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("ball_markup.json", json.dumps({"2": {"x": -1, "y": -1}}))
        else:
            writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (64, 36))
            assert writer.isOpened()
            for i in range(3):
                writer.write(np.full((36, 64, 3), 40 * i, np.uint8))
            writer.release()

    monkeypatch.setattr(train, "download", fake_download)
    with pytest.raises(ValueError):
        train.prepare_game("test_1", tmp_path)
    samples = train.prepare_game("game_1", tmp_path)
    assert list(tmp_path.iterdir()) == [samples[0][0]]
    x, target, valid = train.Windows(samples, True)[0]
    assert x.shape == (9, 288, 512)
    assert target.shape == (3, 288, 512)
    assert not target.any()
    assert valid.tolist() == [False, False, True]
    assert train.Windows(samples, False)[0][1].tolist() == [-1, -1]


def test_unknown_frames_do_not_contribute_to_loss():
    logits = torch.zeros(1, 3, 8, 8, requires_grad=True)
    mask = torch.tensor([[False, True, True]])
    loss = train.heatmap_loss(logits, torch.zeros_like(logits), mask)
    loss.backward()
    assert loss.item() == pytest.approx(0.25)
    assert not logits.grad[0, 0].any()
    assert (logits.grad[0, 1:] > 0).all()


def test_four_pixel_radius_misses_negatives_and_missing_labels():
    logits = torch.full((5, 12, 512), -1.0)
    logits[[0, 1, 3, 4], 5, 10] = 1.0
    points = torch.tensor([[6, 5], [6, 6], [10, 5], [-1, -1], [-2, -2]])
    assert train.counts(logits, points).tolist() == [1, 3, 3]


def test_packed_kernel_and_raw_checkpoint_export(tmp_path):
    pytest.importorskip("openvino")
    pytest.importorskip("omegaconf")
    from scripts.export_blurball import Heatmaps, build

    prepare(tmp_path)
    metadata = json.loads((tmp_path / "kernel-metadata.json").read_text())
    assert metadata["id"] == "ziyasadigzade/tt-ball-detector"
    assert metadata["is_private"] and metadata["enable_internet"] and metadata["enable_gpu"]
    packed = runpy.run_path(str(tmp_path / metadata["code_file"]))
    model = packed["build_model"]().eval()
    weights = tmp_path / "best.pt"
    torch.save(model.state_dict(), weights)
    exported = Heatmaps(build(tmp_path, weights))
    with torch.no_grad():
        x = torch.randn(1, 9, 32, 64)
        y = exported(x)
        assert y.shape == (1, 3, 32, 64)
        torch.testing.assert_close(y, model(x)[0])
