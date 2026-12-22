# tt-referee

Finds the rallies in a table tennis video, decides who won each one, and keeps the score.
Version 0.1, a research prototype: tested on the public OpenTTGames videos (fixed camera, 120 fps), not yet on
my own phone video.

![The browser page scoring one rally](docs/demo/live-done.png)

*Frame from OpenTTGames (Voeikov et al., 2020), [CC BY-NC-SA 4.0](docs/demo/LICENSE.md).*

On seven test videos not used to tune the rally cutter, it picked the right winner in **49 of 57 rallies (86%)**. Counting
the rallies it made up, that is **49 of 63 (78%)**.

## How it works

1. A neural network finds the ball in each frame (WASB model, trained on OpenTTGames, run with OpenVINO).
2. The ball's path becomes events: bounce, stroke, net touch.
3. The events are cut into rallies.
4. A rules judge names the winner and a scoreboard applies the ITTF rules: game to 11, win by 2, serve changes,
   change of ends.

There are two ways to use it:

- **Upload app** (`python -m tt_referee serve`): upload a 1920x1080 video, get the rallies, winners and score.
- **Browser page** (`live/`): the same cutter, judge and score in TypeScript, with the model running in the browser.
  The video never leaves the device. Python and the page give the same events, rallies and score on all 12 videos.

## Measured numbers (OpenTTGames, 120 fps)

The program finds the rallies itself, no labels used (`python -m tt_referee eval-auto`):

| set | right winner | counting false cuts as errors |
|---|---|---|
| test_1..7 (not used to tune the cutter) | **49 of 57 rallies (86.0%)**, 95% interval about 75-93% | **49 of 63 (77.8%)** |
| game_1..5 (used for tuning) | 186 of 218 (85.3%) | 186 of 241 (77.2%) |

"False cuts" are rallies the cutter made where there was none (2 extra cuts and 4 cuts at a let on test_1..7).
Each one can put a wrong point on the board, so 49 of 63 is the fair number for a real match.

test_1..7 is not a perfectly clean test set: an earlier judge rule was kept partly because of errors on these videos,
and they were scored again after the rule changes of 2026-12-21 (same result).

## Demo clip

Clip: OpenTTGames `test_5`, seconds 5 to 40 (35 s, 4200 frames, 120 fps, 1920x1080). It went through the upload
app like a user's video: no labels, no table box, net assumed in the middle of the picture.

| | result |
|---|---|
| rallies found | 3 of 3, no extra cuts |
| right winner | 2 of 3 |
| score shown | 3-0 for left; the true score is 2-1 |
| event timing | serves and bounces within 1-6 frames of the labels |
| time | about 3.5 minutes for 35 s of video (GPU, about 20 frames/s, 6x slower than real time) |

The wrong point: rally 2 (clip frames 1544-1744). The detector found a second bounce on the right 10 frames after
the real one (frames 1682 and 1692). The judge read it as a double bounce and gave the point to left. In truth
right hit the ball back at 1712 and won.

Browser page on a 2.25 s clip of the first rally (270 frames, headless Chromium, WebGPU, table box given): it ran
to the end in 49 s (about 5.5 frames/s), found the ball in 241 frames, found the rally and gave the right winner
(right served, left won; score 1-0, call "love - one, right serves").

Screenshots and a short recording are in `docs/demo/` (dataset frames, CC BY-NC-SA 4.0, see its `LICENSE.md`).

## Known limits

- **Never run on own phone video yet.** On one real 30 fps clip the ball detector was off by about 60 px
  (median). Film in 120 fps slow motion and give the filming rate.
- **Net position:** without a table box the net is assumed in the middle of the picture. The upload app refuses
  videos that are not 1920x1080.
- **Failed serves: only a serve into the net is scored in automatic mode.** The cutter opens a rally at the
  server's racket, a bounce on the same side and then a net touch with no far-side bounce; the judge gives the
  receiver the point (ITTF Law 2.10.1.1). On game_1..5 this found 1 more rally (185 to 186 right winners) and no
  new false cuts; test_1..7 did not change. A serve that misses the table with no net touch is still never cut:
  using "the ball just stops" as evidence found 2 more faults but made 11 false cuts, so it is not used.
- **Lets:** a serve that touches the net and is otherwise correct is now a let, no point (ITTF Laws 2.9.1.1 and
  2.5.4). The net touch is seen as the ball's low point at the net between the serve's two bounces. On
  OpenTTGames this changed no number, so it has not yet been shown to catch a real let.
- The change of ends at 5 points in a deciding game is not made (match length unknown).
- The browser page runs at about 9 frames/s: recorded video works, the camera mode skips frames.

## Setup

```
uv venv
uv pip install -e .[dev,app,detect]
uv run pytest                                  # Python tests
python -m tt_referee serve --port 8000         # upload app at http://127.0.0.1:8000
cd live && npm ci && npm test && npx vite      # browser page: choose data/models/wasb.onnx and a video
```

The trained model (`data/models/wasb.xml`, `.bin`, `.onnx`) is not in this repo: train and export it as in
"Training the WASB detector" in [docs/notes.md](docs/notes.md). Without it the tests run, but no video can be scored.

Dataset labels and videos:

```
python -m tt_referee download            # markup zips + extended labels for all 12 videos
python -m tt_referee download --videos test_1 game_1   # also the mp4s (large)
```

Ball detector (BlurBall on OpenVINO), optional:

```
uv pip install torch --index-url https://download.pytorch.org/whl/cpu   # CPU torch, export only
uv pip install -e .[detect,export]
uv run python scripts/export_blurball.py [--weights ckpt.pth]   # -> data/models/blurball.xml
uv run python -m tt_referee bench --video data/videos/test_2.mp4 --frames 1200
```

Only `export` requires torch. For CPU-only export, use the commands above because `uv sync --extra export` can install CUDA dependencies.

Downloads go to `data/` (gitignored, resumable: present files are skipped):
`data/zips/{name}.zip`, `data/markup/{name}/` (unzipped), `data/extended/{name}.json`, `data/videos/{name}.mp4`.

More detail: [docs/notes.md](docs/notes.md) has the data facts, the detector training, every measurement, and the
match file, highlight reel and viewer.

## Credits

- OpenTTGames: Voeikov, Falaleev, Baikulov, "TTNet: Real-time temporal and spatial video analysis of table tennis",
  CVPR Workshops 2020. https://lab.osai.ai/
- Extended OpenTTGames labels: arXiv 2512.19327, https://github.com/moamal01/table_tennis_data
- Ball detector: WASB, NTT Communications, MIT ([licence](kaggle/train_detector/LICENSE.md)). First detector tried:
  BlurBall, https://github.com/cogsys-tuebingen/BlurBall, MIT.

## Licence

- **Code:** MIT, see [LICENSE](LICENSE). The WASB code in `kaggle/train_detector/` keeps its own MIT notice.
- **Pictures and video in `docs/demo/`:** they show OpenTTGames frames, so they are
  [CC BY-NC-SA 4.0](docs/demo/LICENSE.md): credit, non-commercial use only, same licence.
- **Datasets:** both are CC BY-NC-SA 4.0 and not in this repo. A model you train on them is for non-commercial use.
