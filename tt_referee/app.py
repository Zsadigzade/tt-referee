"""Local-only video jobs. Uploads and intermediate tracks live for one job."""

import logging
import shutil
import tempfile
from pathlib import Path
from threading import Lock
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles

from . import match
from .events import read_track

MODEL = Path("data/models/wasb.xml")  # the trained detector; blurball.xml may hold random weights


class ModelMissing(Exception):
    """The message is shown to the user."""


def detect(video, progress):
    if not (MODEL.is_file() and MODEL.with_suffix(".bin").is_file()):
        raise ModelMissing(f"Detector model {MODEL.as_posix()} (or its .bin file) is missing. "
                           "Export it as the README describes, then upload again.")
    from .detector import Detector, run_video

    out = video.with_suffix(".json")
    fps, width = run_video(video, Detector(MODEL), out, progress=progress)
    if fps <= 0 or width <= 0:
        raise ValueError("Invalid video metadata")
    return read_track(out), fps, width


def create_app(detector=detect, root=Path("data"), dist=Path("viewer/dist")):
    app = FastAPI()
    jobs = {}
    results = {}
    worker = Lock()  # only one model on the GPU at a time

    def process(job_id, folder, name):
        def progress(fraction):
            jobs[job_id] = dict(status="running", progress=round(0.95 * fraction, 4))

        try:
            with folder, worker:
                progress(0)
                track, fps, width = detector(Path(folder.name) / "upload.mp4", progress)
                progress(1)
                result = match.build(name, track, root, fps, width)
            results[job_id] = result
            jobs[job_id] = dict(status="done", progress=1)
        except Exception as exc:
            logging.exception("Video job %s failed", job_id)
            error = (str(exc) if isinstance(exc, ModelMissing)
                     else "Processing failed. Check the video, model and server log.")
            jobs[job_id] = dict(status="failed", progress=jobs[job_id]["progress"], error=error)

    @app.post("/jobs", status_code=202)
    def submit(video: UploadFile, background: BackgroundTasks):
        name = Path(video.filename or "video").stem
        if not name or not all(c.isalnum() or c in "_-" for c in name):
            name = "video-" + uuid4().hex
        job_id = uuid4().hex
        folder = tempfile.TemporaryDirectory()
        try:
            with (Path(folder.name) / "upload.mp4").open("wb") as target:
                shutil.copyfileobj(video.file, target)
        except Exception:
            folder.cleanup()
            raise
        jobs[job_id] = dict(status="queued", progress=0)
        background.add_task(process, job_id, folder, name)
        return {"id": job_id}

    @app.get("/jobs/{job_id}")
    def status(job_id: str):
        if job_id not in jobs:
            raise HTTPException(404, "Unknown job")
        return jobs[job_id]

    @app.get("/jobs/{job_id}/match")
    def get_match(job_id: str):
        state = status(job_id)
        if state["status"] != "done":
            raise HTTPException(409, state["status"])
        return results[job_id]

    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app
