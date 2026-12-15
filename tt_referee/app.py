"""Local-only video jobs. Uploads and intermediate tracks live for one job."""

import logging
import shutil
import tempfile
from pathlib import Path
from threading import Lock
from typing import Annotated
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import labels, match
from .events import read_track

MODEL = Path("data/models/wasb.xml")  # the trained detector; blurball.xml may hold random weights
MAX_UPLOAD = 4 * 1024**3  # bytes, the whole request
MAX_JOBS = 5  # running and waiting; each one keeps its video on disk


class ModelMissing(Exception):
    """The message is shown to the user."""


def detect(video, progress):
    if not (MODEL.is_file() and MODEL.with_suffix(".bin").is_file()):
        raise ModelMissing(f"Detector model {MODEL.as_posix()} (or its .bin file) is missing. "
                           "Export it as the README describes, then upload again.")
    from .detector import Detector, run_video

    out = video.with_suffix(".json")
    fps, width, height = run_video(video, Detector(MODEL), out, progress=progress)
    if min(fps, width, height) <= 0:
        raise ValueError("Invalid video metadata")
    return read_track(out), fps, width, height


def create_app(detector=detect, root=Path("data"), dist=Path("viewer/dist"),
               max_upload=MAX_UPLOAD):
    app = FastAPI(max_body_size=max_upload)
    jobs = {}
    results = {}
    worker = Lock()  # only one model on the GPU at a time

    def full():
        return sum(job["status"] in ("queued", "running") for job in jobs.values()) >= MAX_JOBS

    @app.middleware("http")
    async def guard(request: Request, call_next):
        """Refuse other websites, and refuse a full queue before the upload is read."""
        origin = request.headers.get("origin")
        if origin is not None and origin != f"http://{request.headers.get('host')}":
            return PlainTextResponse("Foreign origin", status_code=403)
        if request.method == "POST" and full():
            return PlainTextResponse("Too many jobs. Wait for one to finish.", status_code=429)
        return await call_next(request)

    # Added last, so it runs first: a foreign Host is how DNS rebinding reaches a local server.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"], www_redirect=False)

    def process(job_id, folder, name, capture_fps):
        def progress(fraction):
            jobs[job_id] = dict(status="running", progress=round(0.95 * fraction, 4))

        try:
            with folder, worker:
                progress(0)
                track, fps, width, height = detector(Path(folder.name) / "upload.mp4", progress)
                progress(1)
                result = match.build(name, track, root, fps, width, capture_fps=capture_fps, height=height)
            results[job_id] = result
            jobs[job_id] = dict(status="done", progress=1)
        except Exception as exc:
            logging.exception("Video job %s failed", job_id)
            error = (str(exc) if isinstance(exc, (ModelMissing, labels.VideoError))
                     else "Processing failed. Check the video, model and server log.")
            jobs[job_id] = dict(status="failed", progress=jobs[job_id]["progress"], error=error)

    @app.post("/jobs", status_code=202)
    async def submit(video: UploadFile, background: BackgroundTasks,
                     capture_fps: Annotated[float | None, Form(
                         ge=1, le=1000, description="Filming rate, if the file is slow motion")] = None):
        if full():  # uploads that arrived together
            raise HTTPException(429, "Too many jobs. Wait for one to finish.")
        name = Path(video.filename or "video").stem
        if not name or not all(c.isalnum() or c in "_-" for c in name):
            name = "video-" + uuid4().hex
        job_id = uuid4().hex
        jobs[job_id] = dict(status="queued", progress=0)  # no await since full(): this takes the place
        folder = tempfile.TemporaryDirectory()
        try:
            with (Path(folder.name) / "upload.mp4").open("wb") as target:
                await run_in_threadpool(shutil.copyfileobj, video.file, target)
        except BaseException:
            del jobs[job_id]
            folder.cleanup()
            raise
        background.add_task(process, job_id, folder, name, capture_fps)
        return {"id": job_id}

    # async: these must answer while waiting jobs hold worker threads
    @app.get("/jobs/{job_id}")
    async def status(job_id: str):
        if job_id not in jobs:
            raise HTTPException(404, "Unknown job")
        return jobs[job_id]

    @app.get("/jobs/{job_id}/match")
    async def get_match(job_id: str):
        state = await status(job_id)
        if state["status"] != "done":
            raise HTTPException(409, state["status"])
        return results[job_id]

    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app
