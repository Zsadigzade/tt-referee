import json

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")
ov = pytest.importorskip("openvino")

from tt_referee.detector import Detector, run_video  # noqa: E402


@pytest.fixture(scope="module")
def model_xml(tmp_path_factory):
    """Stand-in for BlurBall: same I/O (1,9,288,512) -> (1,3,288,512) logits.

    Logit for frame k = 10 * normalised channel 3k, so black -> ~-21 (no ball), white -> ~+22 (ball).
    """
    ops = ov.opset13
    x = ops.parameter([1, 9, 288, 512], np.float32, name="frames")
    w = np.zeros((3, 9, 1, 1), np.float32)
    for k in range(3):
        w[k, 3 * k] = 10.0
    y = ops.convolution(x, ops.constant(w), [1, 1], [0, 0], [0, 0], [1, 1])
    path = tmp_path_factory.mktemp("model") / "fake.xml"
    ov.save_model(ov.Model([y], [x], "fake"), path)
    return path


def frames(n, size=(1080, 1920), ball=None):
    """n black BGR frames; ball=(frame, x, y) paints a 12x12 white square centred there."""
    out = [np.zeros((*size, 3), np.uint8) for _ in range(n)]
    if ball:
        i, x, y = ball
        out[i][y - 6:y + 6, x - 6:x + 6] = 255
    return out


def test_detect_shapes(model_xml):
    # 5 frames: not a multiple of 3, so the last triplet is padded
    assert Detector(model_xml, "CPU").detect(frames(5)) == [None] * 5


def test_detect_maps_ball_to_original_pixels(model_xml):
    out = Detector(model_xml, "CPU").detect(frames(3, ball=(1, 960, 540)))
    assert out[0] is None and out[2] is None
    x, y, score = out[1]
    assert abs(x - 960) <= 4 and abs(y - 540) <= 4 and score > 0


def test_unknown_device_falls_back_to_cpu(model_xml):
    assert Detector(model_xml, "NPU-THAT-DOES-NOT-EXIST").device == "CPU"


@pytest.mark.parametrize("devices, expected", [
    (["CPU", "GPU.0", "GPU.1"], "GPU.0"),
    (["GPU.0", "GPU", "CPU"], "GPU"),
    (["CPU"], "CPU"),
])
def test_gpu_selection(monkeypatch, capsys, tmp_path, devices, expected):
    class FakeCore:
        available_devices = devices

        def compile_model(self, path, device):
            assert device == expected

        def get_property(self, device, key):
            assert device == expected
            return "fake"

    monkeypatch.setattr(ov, "Core", FakeCore)
    assert Detector(tmp_path / "unused.xml", "GPU").device == expected
    assert f"on {expected}: fake" in capsys.readouterr().out


def test_first_decoded_frame_has_markup_key_zero(model_xml, tmp_path):
    video = tmp_path / "first.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 120, (640, 360))
    for frame in frames(3, size=(360, 640), ball=(0, 320, 100)):
        writer.write(frame)
    writer.release()
    out = tmp_path / "det.json"
    run_video(video, Detector(model_xml, "CPU"), out)
    assert list(json.loads(out.read_text())) == ["0"]


def test_run_video_writes_detections_by_frame(model_xml, tmp_path):
    video = tmp_path / "v.avi"
    w = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 120, (640, 360))
    for f in frames(7, size=(360, 640), ball=(4, 320, 100)):
        w.write(f)
    w.release()
    out = tmp_path / "det.json"
    run_video(video, Detector(model_xml, "CPU"), out)
    det = json.loads(out.read_text())
    assert list(det) == ["4"]
    x, y, _ = det["4"]
    assert abs(x - 320) <= 3 and abs(y - 100) <= 3


def test_run_video_stops_at_max_frames(model_xml, tmp_path):
    video = tmp_path / "v.avi"
    w = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 120, (640, 360))
    for f in frames(7, size=(360, 640), ball=(4, 320, 100)):
        w.write(f)
    w.release()
    det = Detector(model_xml, "CPU")
    run_video(video, det, tmp_path / "a.json", max_frames=4)
    run_video(video, det, tmp_path / "b.json", max_frames=5)
    assert json.loads((tmp_path / "a.json").read_text()) == {}
    assert list(json.loads((tmp_path / "b.json").read_text())) == ["4"]
