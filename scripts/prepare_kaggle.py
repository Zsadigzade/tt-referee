"""Pack local modules into the single code_file uploaded by kaggle kernels push."""

import shutil
import textwrap
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "kaggle" / "train_detector"


def prepare(out: Path, *, detect: bool = False) -> None:
    source = SOURCE.parent / "detect_tests" if detect else SOURCE
    filename = "detect.py" if detect else "train.py"
    if detect:
        detector = (SOURCE.parents[1] / "tt_referee" / "detector.py").read_text()
        helpers = detector[detector.index("import cv2"):detector.index("class Detector:")]
    else:
        helpers = (SOURCE / "ball_data.py").read_text()
    out.mkdir(parents=True, exist_ok=True)
    parts = [
        textwrap.indent((SOURCE / "LICENSE.md").read_text(), "# "),
        (SOURCE / "hrnet.py").read_text(),
        helpers,
        f"WASB_YAML = {(SOURCE / 'wasb.yaml').read_text()!r}",
        (source / filename).read_text(),
    ]
    script = "\n\n".join(parts)
    compile(script, filename, "exec")
    (out / filename).write_text(script)
    shutil.copyfile(source / "kernel-metadata.json", out / "kernel-metadata.json")


if __name__ == "__main__":
    prepare(SOURCE.parent / "build")
    prepare(SOURCE.parent / "build_detect", detect=True)
