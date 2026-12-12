"""python -m tt_referee <command>"""

from __future__ import annotations

import argparse

from . import download


def cmd_download(args) -> None:
    download.fetch(args.names or download.NAMES, videos=args.videos)


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m tt_referee")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download", help="markup zips + extended labels into data/ (resumable)")
    d.add_argument("--videos", action="store_true", help="also download the mp4 videos (large)")
    d.add_argument("names", nargs="*", help=f"default: all of {' '.join(download.NAMES)}")
    d.set_defaults(func=cmd_download)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
