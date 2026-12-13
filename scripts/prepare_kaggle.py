"""Pack local modules into the single code_file uploaded by kaggle kernels push."""

import shutil
import textwrap
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "kaggle" / "train_detector"


def prepare(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    parts = [
        textwrap.indent((SOURCE / "LICENSE.md").read_text(), "# "),
        (SOURCE / "hrnet.py").read_text(),
        (SOURCE / "ball_data.py").read_text(),
        f"WASB_YAML = {(SOURCE / 'wasb.yaml').read_text()!r}",
        (SOURCE / "train.py").read_text(),
    ]
    script = "\n\n".join(parts)
    compile(script, "train.py", "exec")
    (out / "train.py").write_text(script)
    shutil.copyfile(SOURCE / "kernel-metadata.json", out / "kernel-metadata.json")


if __name__ == "__main__":
    prepare(SOURCE.parent / "build")
