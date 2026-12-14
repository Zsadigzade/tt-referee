# TT Ball Detect

Once the training kernel has produced `best.pt`, run from the repository root.

```sh
python scripts/prepare_kaggle.py
kaggle kernels push -p kaggle/build_detect
kaggle kernels status ziyasadigzade/tt-ball-detect
```

After the run completes, download the seven detection files.

```sh
kaggle kernels output ziyasadigzade/tt-ball-detect -p data/detections/
```
