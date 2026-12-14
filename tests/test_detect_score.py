import json

import pytest

from tt_referee.evaluate import detection


def write_video(root, name, truth, predictions):
    markup = root / "markup" / name
    markup.mkdir(parents=True)
    (markup / "ball_markup.json").write_text(json.dumps(truth))
    (root / "detections").mkdir(exist_ok=True)
    (root / "detections" / f"{name}.json").write_text(json.dumps(predictions))


def test_detection(tmp_path):
    truth = {i: {"x": 100, "y": 100} for i in range(1, 5)}
    truth[5] = {"x": -1, "y": 100}
    write_video(tmp_path, "a", truth, {
        1: [100, 100, 1],  # exact
        2: [109, 112, .8],  # exactly 15 px
        3: [112, 116, .9],  # 20 px
        5: [0, 100, .7],  # invisible
        6: [100, 100, 1],  # unlabelled
    })
    write_video(tmp_path, "b", {1: truth[1]}, {1: [100, 100, 1]})
    result = detection(["a", "b"], tmp_path)
    assert result["by_video"]["a"] == {
        "labelled": 5, "visible": 4, "predicted": 4, "correct": 2,
        "wrong_position": 1, "false_positive": 1, "recall": .5, "precision": .5,
        "median_px": 15, "p90_px": 19,
    }
    assert result["recall"] == result["precision"] == .6
    assert result["median_px"] == 7.5
    assert result["p90_px"] == 18.5
    assert detection(["a"], tmp_path, tol=14)["correct"] == 1


def test_no_detections(tmp_path):
    write_video(tmp_path, "a", {1: {"x": 0, "y": 0}}, {})
    result = detection(["a"], tmp_path)
    assert result["precision"] == result["recall"] == 0
    assert result["median_px"] is result["p90_px"] is None


def test_missing_detections(tmp_path):
    with pytest.raises(FileNotFoundError, match="missing.json"):
        detection(["missing"], tmp_path)
