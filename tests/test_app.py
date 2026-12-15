import pytest

pytest.importorskip("fastapi")
pytest.importorskip("multipart")
from fastapi.testclient import TestClient

from tt_referee import app, labels
from tt_referee.app import create_app


@pytest.mark.parametrize("labelled", [True, False])
def test_upload(tmp_path, monkeypatch, labelled):
    paths = []

    def fake(path, progress):
        paths.append(path)
        assert path.read_bytes() == b"fake"
        progress(0.5)
        return {i: (i*4, 100-5*abs(i-10), 1) for i in range(21)}, 120, 200

    if labelled:
        (tmp_path / "extended").mkdir()
        (tmp_path / "extended/demo.json").write_text("{}")
        monkeypatch.setattr(labels, "net_x", lambda *_: 100)
        monkeypatch.setattr(labels, "load_video", lambda *_: [
            labels.Rally("demo", 0, 20, "left", "net", "right", ())])
    (tmp_path / "index.html").write_text("viewer")
    with TestClient(create_app(fake, tmp_path, tmp_path)) as client:
        assert client.get("/").text == "viewer"
        assert client.get("/jobs/missing").status_code == 404
        response = client.post("/jobs", files={"video": ("demo.mp4", b"fake")})
        assert response.status_code == 202
        url = "/jobs/" + response.json()["id"]
        assert client.get(url).json() == {"status": "done", "progress": 1}
        result = client.get(url + "/match").json()
        assert result["name"] == "demo" and not paths[0].exists()
        if labelled:
            assert result["rallies"][0]["correct"]
        else:
            assert result["message"] and not result["rallies"]
            assert result["events"][0]["kind"] == "bounce"


def test_failed_job(tmp_path):
    def fail(path, progress):
        raise ValueError("invalid input")

    with TestClient(create_app(fail, tmp_path)) as client:
        response = client.post("/jobs", files={"video": ("bad.mp4", b"bad")})
        url = "/jobs/" + response.json()["id"]
        assert client.get(url).json()["status"] == "failed"
        assert client.get(url + "/match").status_code == 409


def test_missing_model_is_reported(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with TestClient(create_app()) as client:
        response = client.post("/jobs", files={"video": ("clip.mp4", b"clip")})
        job = client.get("/jobs/" + response.json()["id"]).json()
    assert job["status"] == "failed" and "data/models/wasb.xml" in job["error"]


def test_app_loads_the_trained_model(tmp_path, monkeypatch):
    detector = pytest.importorskip("tt_referee.detector")
    for suffix in ("xml", "bin"):
        (tmp_path / f"wasb.{suffix}").touch()
    loaded = []
    monkeypatch.setattr(app, "MODEL", tmp_path / "wasb.xml")
    monkeypatch.setattr(detector, "Detector", loaded.append)

    def fake(video, det, out, progress):
        out.write_text("{}")
        return 120, 1920

    monkeypatch.setattr(detector, "run_video", fake)
    assert app.detect(tmp_path / "upload.mp4", None) == ({}, 120, 1920)
    assert loaded == [tmp_path / "wasb.xml"]
