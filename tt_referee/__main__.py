"""python -m tt_referee <command>"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import download, evaluate


def cmd_download(args) -> None:
    download.fetch(args.names or download.NAMES, videos=args.videos)


def _row(label: str, total: int, judged: int, correct: int) -> str:
    return f"{label:<12}{total:>6}{judged:>8}{correct:>9}{evaluate.accuracy_of(correct, total):>10.1%}"


def cmd_eval_oracle(args) -> None:
    r = evaluate.oracle(args.names or download.NAMES)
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
    out = Path("reports/oracle.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(r, indent=1) + "\n")
    print(f"\n{len(r['errors'])} errors; wrote {out}")


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m tt_referee")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download", help="markup zips + extended labels into data/ (resumable)")
    d.add_argument("--videos", action="store_true", help="also download the mp4 videos (large)")
    d.add_argument("names", nargs="*", help=f"default: all of {' '.join(download.NAMES)}")
    d.set_defaults(func=cmd_download)
    o = sub.add_parser("eval-oracle", help="judge rallies from ground-truth events; writes reports/oracle.json")
    o.add_argument("names", nargs="*", help="default: all 12 videos")
    o.set_defaults(func=cmd_eval_oracle)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
