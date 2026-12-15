"""python -m tt_referee <command>"""

from __future__ import annotations

import argparse
import json
import tempfile
import time
from pathlib import Path

from . import download, evaluate, labels


def cmd_download(args) -> None:
    download.fetch(args.names or download.NAMES, videos=args.videos)


def _row(label: str, total: int, judged: int, correct: int) -> str:
    return f"{label:<12}{total:>6}{judged:>8}{correct:>9}{evaluate.accuracy_of(correct, total):>10.1%}"


def cmd_eval(args) -> None:
    stated = {"stated_fps": args.fps} if "fps" in args else {}
    r = args.evaluate(args.names or download.NAMES, **stated)
    print(f"{'video':<12}{'total':>6}{'judged':>8}{'correct':>9}{'accuracy':>10}")
    for name, v in r["by_video"].items():
        print(_row(name, v["total"], v["judged"], v["correct"]))
    for prefix in ("game_", "test_"):
        vs = [v for n, v in r["by_video"].items() if n.startswith(prefix)]
        if vs:
            print(_row(prefix + "*", *(sum(v[k] for v in vs) for k in ("total", "judged", "correct"))))
    print(_row("all", r["total"], r["judged"], r["correct"]) + f"   coverage {r['coverage']:.1%}")
    print(f"\n{'ending':<18}{'total':>6}{'correct':>9}")
    for kind, e in sorted(r["by_ending"].items(), key=lambda kv: -kv[1]["total"]):
        print(f"{kind:<18}{e['total']:>6}{e['correct']:>9}")
    if "bounce_f1" in r:
        print(f"\nBounce F1 {r['bounce_f1']:.1%}")
    out = Path("reports") / f"{args.cmd.removeprefix('eval-')}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(r, indent=1) + "\n")
    print(f"\n{len(r['errors'])} errors; wrote {out}")


def cmd_eval_detect(args) -> None:
    r = evaluate.detection(args.names or [n for n in download.NAMES if n.startswith("test_")])
    print(f"{'video':<12}{'visible':>9}{'predicted':>11}{'correct':>9}{'recall':>9}"
          f"{'precision':>11}{'median px':>11}{'p90 px':>9}")
    for name, v in [*r["by_video"].items(), ("all", r)]:
        median = "-" if v["median_px"] is None else f"{v['median_px']:.1f}"
        p90 = "-" if v["p90_px"] is None else f"{v['p90_px']:.1f}"
        print(f"{name:<12}{v['visible']:>9}{v['predicted']:>11}{v['correct']:>9}{v['recall']:>9.1%}"
              f"{v['precision']:>11.1%}{median:>11}{p90:>9}")
    out = Path("reports/detect.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(r, indent=1) + "\n")
    print(f"\nwrote {out}")


def cmd_eval_auto(args) -> None:
    r = evaluate.auto(args.names or [n for n in download.NAMES if n.startswith("game_")], stated_fps=args.fps)
    print(f"{'video':<12}{'rallies':>8}{'found':>7}{'correct':>9}{'lets':>6}{'extra':>7}")
    for name, v in [*r["by_video"].items(), ("all", r)]:
        print(f"{name:<12}{v['total']:>8}{v['found']:>7}{v['correct']:>9}{v['let']:>6}{v['extra']:>7}")
    out = Path("reports/auto.json")
    out.write_text(json.dumps(r, indent=1) + "\n")
    print(f"\nwinner right in {r['accuracy']:.1%} of labelled rallies; wrote {out}")


def _table(text: str) -> tuple[float, ...]:
    box = tuple(float(v) for v in text.split(","))
    if len(box) != 4 or not (box[0] < box[2] and box[1] < box[3]):
        raise argparse.ArgumentTypeError("expected left,top,right,bottom in pixels")
    return box


def _fps(text: str) -> float:
    fps = float(text)
    if not 1 <= fps <= 1000:
        raise argparse.ArgumentTypeError("expected frames per second from 1 to 1000")
    return fps


def cmd_bench(args) -> None:
    import cv2
    import numpy as np
    import openvino as ov

    from .detector import FRAMES_IN, IN_H, IN_W, Detector, run_video

    print(f"OpenVINO {ov.__version__}, OpenCV {cv2.__version__}, video {args.video}, {args.frames} frames")
    cap, t, n = cv2.VideoCapture(str(args.video)), time.perf_counter(), 0
    while n < args.frames and cap.read()[0]:
        n += 1
    print(f"decode (OpenCV): {n / (time.perf_counter() - t):.1f} frames/s")
    cap.release()

    x = np.random.default_rng(0).standard_normal((1, 3 * FRAMES_IN, IN_H, IN_W)).astype(np.float32)
    for device in ("GPU", "CPU"):
        det = Detector(args.model, device)
        if device == "GPU" and det.device == "CPU":
            print(f"model on {device}: skipped (not available)")
            continue
        for _ in range(3):  # warm-up
            det.model(x)
        t, k = time.perf_counter(), 0
        while time.perf_counter() - t < args.seconds:
            det.model(x)
            k += 1
        dt = time.perf_counter() - t
        print(f"model on {det.device}: {1000 * dt / k:.1f} ms per 3-frame input, {FRAMES_IN * k / dt:.1f} frames/s")

    det = Detector(args.model, "GPU")
    with tempfile.TemporaryDirectory() as tmp:
        t = time.perf_counter()
        run_video(args.video, det, Path(tmp) / "det.json", max_frames=args.frames)
        dt = time.perf_counter() - t
    print(f"end-to-end run_video on {det.device}: {args.frames / dt:.1f} frames/s ({dt:.1f} s)")


def cmd_match(args) -> None:
    from .match import from_file

    match = from_file(args.name, args.detections, fps=args.fps, table=args.table, capture_fps=args.capture_fps)
    out = args.out or Path("reports/match") / f"{args.name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(match, indent=2) + "\n", encoding="utf-8")
    print(f"{len(match['rallies'])} rallies, wrote {out}")
    if "message" in match:
        print(match["message"])


def cmd_reel(args) -> None:
    from .match import from_file
    from .reel import render

    path = Path("reports/match") / f"{args.name}.json"
    match = json.loads(path.read_text(encoding="utf-8")) if path.exists() else from_file(args.name, video=args.video)
    try:
        render(match, args.video, args.out, args.side, args.pad)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc


def cmd_serve(args) -> None:
    import uvicorn

    from .app import create_app

    uvicorn.run(create_app(), host="127.0.0.1", port=args.port)


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m tt_referee")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download", help="markup zips + extended labels into data/ (resumable)")
    d.add_argument("--videos", action="store_true", help="also download the mp4 videos (large)")
    d.add_argument("names", nargs="*", help=f"default: all of {' '.join(download.NAMES)}")
    d.set_defaults(func=cmd_download)
    o = sub.add_parser("eval-oracle", help="judge rallies from ground-truth events; writes reports/oracle.json")
    o.add_argument("names", nargs="*", help="default: all 12 videos")
    o.set_defaults(func=cmd_eval, evaluate=evaluate.oracle)
    e = sub.add_parser("eval-e2e", help="judge rallies from detections; writes reports/e2e.json")
    e.add_argument("names", nargs="*", help="default: all 12 videos")
    e.add_argument("--fps", type=_fps, help="filming rate of your own videos; default: read from the video")
    e.set_defaults(func=cmd_eval, evaluate=evaluate.end_to_end)
    detect = sub.add_parser("eval-detect", help="score ball detections; writes reports/detect.json")
    detect.add_argument("names", nargs="*", help="default: test_1 through test_7")
    detect.set_defaults(func=cmd_eval_detect)
    auto = sub.add_parser("eval-auto", help="cut and judge whole videos without labels; writes reports/auto.json")
    auto.add_argument("names", nargs="*", help="default: game_1 through game_5")
    auto.add_argument("--fps", type=_fps, help="filming rate of your own videos; default: read from the video")
    auto.set_defaults(func=cmd_eval_auto)
    b = sub.add_parser("bench", help="decode, model (GPU and CPU) and end-to-end speed; needs the [detect] extra")
    b.add_argument("--video", type=Path, default=Path("data/videos/test_2.mp4"))
    b.add_argument("--frames", type=int, default=1200)
    b.add_argument("--model", type=Path, default=Path("data/models/blurball.xml"))
    b.add_argument("--seconds", type=float, default=10.0, help="time per device for the model-only test")
    b.set_defaults(func=cmd_bench)
    m = sub.add_parser("match", help="build a match JSON from detections")
    m.add_argument("name")
    m.add_argument("--detections", type=Path)
    m.add_argument("--out", type=Path)
    m.add_argument("--fps", type=_fps, help="playback rate; default: read from data/videos/NAME.mp4")
    m.add_argument("--capture-fps", type=_fps, help="rate it was filmed at, if the file is slow motion")
    m.add_argument("--table", type=_table, metavar="L,T,R,B",
                   help="table box in video pixels, for videos without labels")
    m.set_defaults(func=cmd_match)
    r = sub.add_parser("reel", help="cut a highlight reel with ffmpeg")
    r.add_argument("name")
    r.add_argument("--video", required=True, type=Path)
    r.add_argument("--side", choices=("left", "right"))
    r.add_argument("--pad", type=float, default=0.5)
    r.add_argument("--out", type=Path, default=Path("reel.mp4"))
    r.set_defaults(func=cmd_reel)
    s = sub.add_parser("serve", help="run the local upload API and viewer")
    s.add_argument("--port", type=int, default=8000)
    s.set_defaults(func=cmd_serve)
    args = p.parse_args()
    try:
        args.func(args)
    except labels.VideoError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
