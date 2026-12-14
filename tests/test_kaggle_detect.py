from scripts.prepare_kaggle import prepare


def test_packed_detection_kernel(tmp_path):
    prepare(tmp_path, detect=True)
    script = (tmp_path / "detect.py").read_text()
    compile(script, "detect.py", "exec")
    assert "openvino" not in script.lower()
    assert "class Detector:" not in script
    assert "def prep(" in script and "def decode(" in script
