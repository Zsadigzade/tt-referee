from pathlib import Path

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

from kaggle.train_detector.ball_data import UNKNOWN, extract_windows, heatmap_target, scaled_points


def test_gaussian_at_scaled_ball_position():
    points = scaled_points({"2": {"x": 1500, "y": 270}}, 2, (1920, 1080))
    target = heatmap_target(*points[-1])
    assert target.shape == (288, 512)
    assert np.unravel_index(target.argmax(), target.shape) == (72, 400)
    assert target[72, 400] == 1
    assert target[72, 402] == pytest.approx(np.exp(-0.5))
    assert target[70, 400] == target[72, 402]


def test_absent_is_zero_but_unlabelled_context_is_ignored():
    points = scaled_points({"1": {"x": 200, "y": -1}, "2": {"x": -1, "y": 10}}, 2, (320, 180))
    assert (points[:2] == UNKNOWN).all()
    assert (points[-1] == -1).all()
    assert not heatmap_target(*points[-1]).any()


def write_video(path: Path) -> None:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 30, (64, 36))
    assert writer.isOpened()
    for i in range(9):
        writer.write(np.full((36, 64, 3), 20 * i, np.uint8))
    writer.release()


def test_windows_end_at_zero_based_label_and_keep_negatives(tmp_path):
    video = tmp_path / "tiny.avi"
    write_video(video)
    labels = {"8": {"x": 48, "y": 9}, "2": {"x": 32, "y": 18}, "3": {"x": -1, "y": -1}}
    windows = list(extract_windows(video, labels))
    assert len(windows) == 3
    for (frames, _), end in zip(windows, (2, 3, 8)):
        assert frames.shape == (3, 288, 512, 3)
        np.testing.assert_allclose(frames.mean((1, 2, 3)), np.arange(end - 2, end + 1) * 20, atol=2)
    assert windows[1][1].tolist() == [[UNKNOWN, UNKNOWN], [256, 144], [-1, -1]]
    assert windows[2][1][-1].tolist() == [384, 72]
