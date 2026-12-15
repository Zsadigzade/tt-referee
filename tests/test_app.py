import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("multipart")
from fastapi.testclient import TestClient as StarletteClient

from tt_referee import app, labels
from tt_referee.app import create_app


def TestClient(application):
    return StarletteClient(application, base_url="http://127.0.0.1:8000")


def empty(path, progress):
    return {}, 120, 1920, 1080


@pytest.mark.parametrize("labelled", [True, False])
def test_upload(tmp_path, monkeypatch, labelled):
    paths = []

    def fake(path, progress):
        paths.append(path)
        assert path.read_bytes() == b"fake"
        progress(0.5)
        return {i: (i*4, 100-5*abs(i-10), 1) for i in range(21)}, 120, *((1920, 1080) if labelled else (200, 112))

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
        return 120, 1920, 1080

    monkeypatch.setattr(detector, "run_video", fake)
    assert app.detect(tmp_path / "upload.mp4", None) == ({}, 120, 1920, 1080)
    assert loaded == [tmp_path / "wasb.xml"]


@pytest.mark.parametrize("headers,code", [
    ({"Host": "evil.example"}, 400),
    ({"Origin": "http://evil.example"}, 403),
    ({"Origin": "null"}, 403),
    ({"Origin": "http://127.0.0.1:5173"}, 403),
    ({"Origin": "http://127.0.0.1:8000"}, 202),
    ({}, 202),
])
def test_only_the_local_page_may_upload(tmp_path, headers, code):
    with TestClient(create_app(empty, tmp_path, tmp_path / "none")) as client:
        response = client.post("/jobs", files={"video": ("a.mp4", b"x")}, headers=headers)
    assert response.status_code == code


def test_upload_size_cap(tmp_path):
    with TestClient(create_app(empty, tmp_path, tmp_path / "none", max_upload=1000)) as client:
        assert client.post("/jobs", files={"video": ("a.mp4", b"x" * 500)}).status_code == 202
        assert client.post("/jobs", files={"video": ("a.mp4", b"x" * 2000)}).status_code == 413
        head = b'--b\r\nContent-Disposition: form-data; name="video"; filename="a.mp4"\r\n\r\n'
        chunks = iter([head, b"x" * 2000, b"\r\n--b--\r\n"])  # no Content-Length
        response = client.post("/jobs", content=chunks, headers={"Content-Type": "multipart/form-data; boundary=b"})
        assert response.status_code == 413


def test_full_queue_refuses_uploads_and_still_answers(tmp_path, monkeypatch):
    jobs = 40  # as many as there are worker threads, so a status request that needs one would hang
    monkeypatch.setattr(app, "MAX_JOBS", jobs, raising=False)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    gate = threading.Event()

    def slow(path, progress):
        gate.wait(30)
        return {}, 120, 1920, 1080

    def post():
        return client.post("/jobs", files={"video": ("a.mp4", b"x")}).status_code

    with TestClient(create_app(slow, tmp_path, tmp_path / "none")) as client, ThreadPoolExecutor(jobs + 2) as pool:
        try:
            waiting = [pool.submit(post) for _ in range(jobs)]
            deadline = time.monotonic() + 10
            while len(list(tmp_path.glob("*/upload.mp4"))) < jobs and time.monotonic() < deadline:
                time.sleep(0.05)
            assert pool.submit(client.get, "/jobs/unknown").result(5).status_code == 404
            assert pool.submit(post).result(5) == 429
        finally:
            gate.set()
        assert {w.result(20) for w in waiting} == {202}
        assert post() == 202  # finished jobs free their places


def test_upload_states_the_capture_rate(tmp_path):
    track = {f: (400 + 12*f, 500 - 4*min(abs(f-20), abs(f-65)), 1) for f in range(91)}

    def post(**data):
        response = client.post("/jobs", files={"video": ("phone.mp4", b"x")}, data=data)
        return client.get(f"/jobs/{response.json()['id']}/match").json() if response.status_code == 202 else response

    with TestClient(create_app(lambda *_: (track, 30, 1920, 1080), tmp_path, tmp_path / "none")) as client:
        assert post()["rallies"] == [] and "Warning" in post()["message"]
        stated = post(capture_fps="120")
        assert len(stated["rallies"]) == 1 and stated["fps"] == 30
        assert {post(capture_fps=bad).status_code for bad in ("0", "nan", "inf", "fast")} == {422}


def test_labels_refuse_another_video_size(tmp_path):
    (tmp_path / "extended").mkdir()
    (tmp_path / "extended/demo.json").write_text("{}")
    with TestClient(create_app(lambda *_: ({}, 120, 1280, 720), tmp_path, tmp_path / "none")) as client:
        job = client.post("/jobs", files={"video": ("demo.mp4", b"x")}).json()["id"]
        state = client.get("/jobs/" + job).json()
    assert state["status"] == "failed" and "1920x1080" in state["error"] and "1280x720" in state["error"]
