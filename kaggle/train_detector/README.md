# WASB ball detector

This private Python kernel requests GPU and internet access. It has not been run on Kaggle.

## Run from the repository root

Use an authenticated Kaggle CLI outside the sandbox. First build the single script that Kaggle
uploads. The build combines the MIT notice, HRNet, data helpers, config and training loop in
`kaggle/build/train.py` and copies the metadata. Rebuild before each push.

```powershell
.venv/Scripts/python.exe scripts/prepare_kaggle.py
kaggle kernels push -p kaggle/build
kaggle kernels status ziyasadigzade/tt-ball-detector
```

Check status every few minutes. After the run completes, pull and export the weights.

```powershell
kaggle kernels output ziyasadigzade/tt-ball-detector -p data/models/
.venv/Scripts/python.exe scripts/export_blurball.py --weights data/models/best.pt
```

The default export writes `data/models/blurball.onnx`, `blurball.xml` and `blurball.bin`.
Use `--out data/models/wasb.xml` to keep an existing BlurBall export.

## Data and training

- The kernel downloads each markup ZIP and MP4 from lab.osai.ai. It reads only
  `ball_markup.json` from the ZIP. Each video and ZIP is deleted after caching its windows.
  Only game_1 through game_4 enter training. Validation uses game_5. The kernel rejects test clips.
- A zero-based label at frame f selects frames f-2, f-1 and f. Each 512x288 BGR triplet is
  cached as one vertical JPEG in temporary storage. The nine input channels use the same
  normalization as `Detector`. The output is three position heatmaps, one per frame.
- Training uses a Gaussian with a two-pixel standard deviation and weighted squared error.
  An x of -1 gives an all-zero target, even if y is present. The loss ignores unlabelled
  context and incomplete positions with x present and y missing. Those incomplete positions
  also stay out of validation.
- AdamW runs with mixed precision and batch size four for up to 12 epochs. The budget includes
  downloads and preparation. The loop estimates whether another epoch fits in 225 minutes.
  A Linux alarm stops the run at 230 minutes. If preparation and the first epoch exceed the
  budget, the run fails without a validated checkpoint. GPU time has not been measured.
- Validation scores each window's last frame once. A peak with sigmoid probability above 0.5
  is a prediction. A hit is within four pixels of the scaled label at 512x288. Recall divides
  hits by present balls and precision divides hits by predictions, including false positives on
  negatives. Both metrics use zero for an empty denominator.
- `best.pt` is the raw state dict with the highest validation F1. `train_log.json` records
  `epoch`, `train_loss`, `val_recall_4px` and `val_precision` after each completed epoch.

## Sources

`hrnet.py` and `wasb.yaml` come from cogsys-tuebingen/BlurBall at 2f0f549, under the
[MIT licence](LICENSE.md). The Microsoft header is preserved. The local HRNet reads the
deconvolution settings as dictionary keys so that plain PyYAML works. An unused example
was removed. OpenTTGames is by Voeikov, Falaleev and Baikulov (2020), CC BY-NC-SA 4.0.
