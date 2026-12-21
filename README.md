# tt-referee

A phone-video table tennis referee. R0 measures how well a rules-based rally judge scores points on the
OpenTTGames dataset, before any own filming.

## Status (2026-12-21)

### What works

- **Python pipeline:** ball detector (WASB model on OpenVINO) → ball events (bounce, stroke, net touch) →
  automatic rally cutting → rules judge → ITTF score (game to 11, win by 2, serve changes, change of ends).
- **Upload app** (`python -m tt_referee serve`): upload a 1920x1080 video, get the rallies, the winners and the score.
- **Browser page** (`live/`): the same cutter, judge and score in TypeScript; the model runs in the browser
  (onnxruntime-web). Python and the page give the same events, rallies and score on all 12 OpenTTGames videos
  (parity tests). Nothing leaves the device.
- **Tests:** 117 Python (`pytest`), 64 TypeScript (`cd live && npm test`).

### Measured numbers (OpenTTGames, 120 fps)

Automatic cutting, no labels used (`python -m tt_referee eval-auto`):

| set | right winner | counting false cuts as errors |
|---|---|---|
| test_1..7 (held out, scored once) | **49 of 57 rallies (86.0%)**, 95% interval about 75-93% | **49 of 63 (77.8%)** |
| game_1..5 (used for tuning) | 186 of 218 (85.3%) | 186 of 241 (77.2%) |

"False cuts" are rallies the cutter made where there was none (2 extra cuts and 4 cuts at a let on test_1..7).
Each one can put a wrong point on the board, so 49 of 63 is the fair number for a real match.

### Public clip demo (2026-12-21)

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

Screenshots and a short recording are in `docs/demo/`. The clips are in `../tt-referee-data/opentt/`, not in git.

**Licence:** OpenTTGames and its extended labels are CC BY-NC-SA 4.0: non-commercial use only, with credit, and
anything made from them under the same licence. The demo pictures in `docs/demo/` show dataset frames, so they
carry the same licence. Keep the demo non-commercial; if in doubt, keep it private.

### Known limits (still wrong)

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

### How to run

```
uv pip install -e .[dev,app,detect]
uv run pytest                                  # 117 tests
python -m tt_referee serve --port 8000         # upload app at http://127.0.0.1:8000
cd live && npm ci && npm test && npx vite      # browser page: choose data/models/wasb.onnx and a video
```

The model (`data/models/wasb.xml`, `.bin`, `.onnx`) is not in git: train and export it as in
"Training the WASB detector" below.

## Setup

```
uv venv
uv pip install -e .[dev]
uv run pytest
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

## Data facts (checked 2026-12-12)

- Markup zip contents (all 12 the same): `ball_markup.json`, `events_markup.json`, `segmentation_masks/{frame}.png`.
- `events_markup.json`: `{frame: "bounce" | "net" | "empty_event"}`. `ball_markup.json`: `{frame: {"x", "y"}}` in
  1920x1080 pixels, `x = -1` means absent; positions exist only in windows around events.
- Detection and markup keys use zero-based decode order. In `test_1`, the net event at key 219 has
  ball position (854, 551). The moving ball is near (852, 549) on decoded frame 219 and (828, 542) on 218.
- Segmentation masks are 320x128 RGB. Channel R = table, G = people, B = scoreboard (overlaps mix, e.g. yellow =
  table + person). `net_x` = mean x of R pixels in the lowest-frame mask, scaled by 1920/320.
- Extended labels (`{frame: label}`) also hold bare `bounce`, `net`, `empty_event` and one `point` label; the loader
  ignores them and takes bounce/net from the markup. Strokes: `{side}_{hand}_{technique} ...`; endings:
  `{side}_{kind}` with kind in `net, not_hitting_ball, winner, double_bounce, out, miss_on_own_side`.
- Rally count over all 12 videos: **281** (paper: 282). Ending kinds: out 140, net 83, winner 34,
  miss_on_own_side 10, not_hitting_ball 10, double_bounce 4.
- Net-x self-check (median ball x at markup `net` events vs mask `net_x`, limit 40 px): all 12 videos pass, largest
  gap 21 px (test_1).
- Markup bounces are not complete: some rallies have strokes on one side with no labelled bounce before them.

## Results: oracle rules

`python -m tt_referee eval-oracle` runs `judge.rally_winner` on the ground-truth events of each rally (markup
bounces + extended strokes) and compares with the true winner from the ending label. Accuracy counts unjudgeable
rallies as wrong. Full output: `reports/oracle.json`.

Before = Task 4 rule (commit 5c93f26). After = Task 5 fixes: duplicate ending labels dropped, and unlabelled
strokes inferred from bounces (see below). The fix rule was checked on train (game_1..5), but the choice of
which cause to fix counted all 14 Task 4 errors, test errors included: the missing-stroke cause has only 2 train
errors and reached the >=3 threshold through test errors. So test_1..7 is **not a clean held-out set** for this rule.

| set | before: rallies | correct | accuracy | after: rallies | correct | accuracy | coverage after |
|---|---|---|---|---|---|---|---|
| all 12 videos | 281 | 267 | 95.0% | 280 | 268 | **95.7%** | 100% |
| train (game_1..5) | 223 | 218 | 97.8% | 222 | 219 | 98.6% | 100% |
| test (test_1..7), not clean held-out | 58 | 49 | 84.5% | 58 | 49 | **84.5%** | 100% |

The gain is small and mostly bookkeeping. Dropping the duplicate ending removes one unjudgeable rally from the
denominator (267/280 is already 95.4%). The stroke inference adds one train rally (game_2 76088). On test it fixes
one rally and breaks one, so it shows no test improvement.

The ending frame affects verdicts only through the rally window cut, which determines which events the judge sees.
The ending side and kind supply the ground truth for scoring and are never passed to the judge.

By ending, after the fixes:

| ending | total | correct |
|---|---|---|
| out | 140 | 135 |
| net | 83 | 82 |
| winner | 33 | 30 |
| miss_on_own_side | 10 | 10 |
| not_hitting_ball | 10 | 7 |
| double_bounce | 4 | 4 |

The test markup covers fewer rallies: 19 of 58 test rallies have no bounce event at all (train: 2 of 223). In
those rallies the rule sees no bounce after the last hit and calls the last hitter wrong. That is often right by
luck, because most rallies end in an error by the last hitter.

Why the Task 4 rule missed (first 10 of its 14 errors; frames from the label JSONs and ball markup):

1. game_2 76088-76387 (winner, truth right, pred left): the last labelled stroke is left 76230, then bounce right
   76289. Right's return is not labelled, but net 76363 and bounce left 76375 show it. Missing stroke label.
2. game_2 76388 (winner, pred None): `right_winner` is labelled twice, at 76387 and 76388. The second copy makes an
   empty rally. Duplicate ending label.
3. game_4 41621-41801 (not_hitting_ball, truth right, pred left): left push 41713, bounce right 41752 (x 1098 >
   net 900). The right player should be the one who did not hit, but the ending says `left_not_hitting_ball`.
   The ending prefix contradicts the events.
4. game_4 45850-46154 (out, truth left, pred right): the stroke at 46080 is labelled `left_backhand_push`, but the
   ball is at x 1403 (right half). It is really the right player's stroke, so the side is mislabelled. With the
   right side, right hits last and nothing bounces before `right_out` 46154, which gives left.
5. game_5 42985-43265 (winner, truth right, pred left): left loop 43216, bounce right 43243, then `right_winner`
   at 43265 with no right stroke labelled. The winning shot has no stroke label (the ending frame is that shot).
6. test_1 11340-11555 (not_hitting_ball, truth right, pred left): no markup events in this rally (strokes 11340,
   11432, 11497 only). Missing bounces: right hit last at 11497 and the rule cannot see its bounce on the left.
7. test_1 12611-13046 (out, truth left, pred right): no bounces. The last labelled stroke is left 12909, yet the
   ending is `right_out`, so right's final stroke is not labelled either.
8. test_1 13887-14135 (not_hitting_ball, truth left, pred right): no bounces. Left's last loop at 14054 landed on
   the right side, but no bounce is labelled.
9. test_4 10586-10919 (out, truth right, pred left): no bounces. The last stroke is right 10765, then only an
   `empty_event` at 10843 (probably left's unlabelled stroke) before `left_out`.
10. test_4 23376-23494 (out, truth left, pred right): left serve 23376 then left smash 23469. Right's return is
    missing, and there are no bounces before `right_out`.

All 10 are label gaps or label errors, not a rule bug as far as the labels show: missing stroke (1, 5, 7, 9, 10), missing bounces (6-10),
mislabelled side (3, 4) and a duplicate ending (2).

### Task 5: error causes and fixes

All 14 Task 4 errors grouped by cause (one error can have two causes):

| cause | errors | fixed? |
|---|---|---|
| missing stroke label | 7: game_2 76088, game_5 42985, test_1 12611, test_4 10586, test_4 23376, test_4 31592, test_6 7053 | partly: 2 have bounce evidence |
| rally has no bounce after the last hit (sparse markup) | 7: test_1 11340, 12611, 13887; test_4 10586, 23376; test_5 11210; test_7 994 | no: no evidence to infer from |
| stroke side contradicts ball x | 2: game_4 45850 (46080 at x 1403), test_5 11210 (11350 at x 411) | no: under 3 errors |
| ending prefix contradicts events | 1: game_4 41621 | no: under 3, and fixing it would read the ending |
| duplicate ending label | 1: game_2 76387/76388 | yes: label cleaning |

- Fix 1 (`fix: drop duplicate ending labels`): an ending identical to one 1-2 frames earlier is dropped. 281 -> 280
  rallies.
- Fix 2 (`fix: judge rules for missing stroke labels`): two bounces in a row on opposite sides with no hit between
  them mean the player on the first bounce's side hit the ball, so the judge adds that hit. This fixes game_2
  76088 (train) and test_6 7053 (test). It breaks test_6 3028-3935: the labels show bounces at 3647 (left) and
  3777 (right) and net events at 3836 and 3916 before `left_out` at 3935. The likely cause is that the rule
  mistook ball movement after the point for a left return. We left the rule unchanged since only test shows it.
- The rule's accuracy depends on where the rally window is cut. Here the cut is the ending label's frame, so
  events between the real end of the point and a late ending label become inferred hits. A detector pipeline has
  no label-placed cut: Task 7 must cut rallies on its own evidence, or report how much this costs.
- Not used: the extended JSONs' bare `bounce` labels. In 11 videos every one is within 2 frames of a markup bounce,
  so they add nothing. In game_4 none match the markup, and they run to frame 80389 (markup ends at 62999), so they
  would add 246 wrong bounces.
- Not fixable without the ending: a `{X}_winner` label on the winning shot frame with no stroke label and no bounce
  after it (game_5 43265, test_7 1185).

## Detector: BlurBall on Iris Xe

- Model: BlurBall (arXiv 2509.18387, github.com/cogsys-tuebingen/BlurBall, commit 2f0f549; MIT licence, copyright
  2023 NTT Communications, inherited from WASB). HRNet with SE blocks, `configs/model/blurball.yaml`.
- Input `(1, 9, 288, 512)` float32: 3 consecutive frames, BGR as decoded (BlurBall feeds BGR as-is), stretched to
  512x288, ImageNet mean/std. Output `(1, 3, 288, 512)` logits, one heatmap per input frame. Decode: sigmoid,
  threshold 0.5, strongest connected blob, heatmap-weighted centroid scaled back by 1920/512 and 1080/288.
  Triplets do not overlap (step 3).
- Export: `scripts/export_blurball.py` builds the model from its config (only `models/blurball.py`, torch and
  omegaconf), exports ONNX opset 17 and converts it to OpenVINO IR (FP16 weights). The ONNX/OpenVINO output matches
  torch to 8e-5 (CPU) and 6e-4 (GPU) on a random input.
- **Weights: not available.** The weights server (cloud.cs.uni-tuebingen.de) cannot be reached from this laptop or
  from Kaggle, so the exported model has RANDOM weights (seed 0). Speed does not depend on weight values; detection
  does. **Recall and precision on OpenTTGames wait for weights** (a later task trains them on Kaggle).
- Training data: per the BlurBall paper (sec. 4.2) it is trained only on the authors' own table tennis dataset;
  OpenTTGames is not in its training data.

Speed on this laptop (i7-1165G7, Iris Xe; OpenVINO 2026.5.1, OpenCV 5.1.0; `bench` on test_2.mp4, 1920x1080,
120 fps, 1200 frames):

| measure | frames/s |
|---|---|
| decode only (OpenCV, CPU) | 106.2 |
| model only, GPU (Iris Xe), 71 ms per 3-frame input | 42.2 |
| model only, CPU, 457 ms per 3-frame input | 6.6 |
| end-to-end `run_video` on GPU (decode + resize + model + decode heatmaps, synchronous) | 22.2 |

End-to-end is about 5.4x slower than real time (120 fps). One minute of video takes about 5.4 minutes.

## Training the WASB detector

The [private Kaggle kernel](kaggle/train_detector/README.md) trains a three-frame WASB HRNet on
OpenTTGames game_1 through game_4 and validates on game_5. It predicts three position heatmaps.
The seven test clips are excluded. The speed figures above are for BlurBall.

Run of 2026-12-14 (Kaggle GPU, 4 epochs, about 2.5 h). game_5 validation, ball within 4 px at model input:

| epoch | recall | precision |
|---|---|---|
| 1 | 0.991 | 0.945 |
| 2 (kept, best F1) | 0.993 | 0.949 |
| 3 | 0.986 | 0.944 |
| 4 | 0.968 | 0.923 |

After pulling the kernel output, run
`.venv/Scripts/python.exe scripts/export_blurball.py --weights data/models/best.pt --out data/models/wasb.xml`.
The app loads `wasb.xml`. Without `--out` the exporter writes `blurball.xml`, which `bench` uses.
The exporter uses the bundled WASB config for a raw state dict. With an original wrapped checkpoint or
no weights, it defaults to BlurBall. Use `--model hrnet` or `--model blurball` to select explicitly.

## From ball track to rally winner

- `tt_referee/events.py` `from_track` turns per-frame ball positions into hits and bounces. It fills gaps of up
  to 5 frames and splits the track at longer ones. A detection further away than a ball can fly (100 px per frame
  at 120 fps) starts its own path. It smooths with a moving average (±2 frames at 120 fps). A hit is a reversal of
  horizontal motion; a bounce is a lowest point (largest image y) where the horizontal direction is kept. A lowest
  point within 20 px of the net is the ball clipping the net cord, not a bounce. Events closer than 1/15 s to the
  previous event of the same kind are dropped.
- `eval-e2e NAME...` judges every labelled rally from `data/detections/<name>.json`. Rally start/end frames and the
  serve (frame and server) come from the labels; every later event comes from the track. Bounce precision and
  recall match predicted to labelled bounces one-to-one within ±3 frames.
- `eval-detect NAME...` (default test_1..test_7) scores detections against `ball_markup.json` on labelled frames
  only: correct = within 15 px at 1920x1080 (4 px at the 512-wide model input).
- Detection on the test clips runs on Kaggle ([inference kernel](kaggle/detect_tests/README.md)), not on the
  laptop: the 102,120 test frames would take about 1.3 h at 22 fps.

Upper bound for the event step (`scripts/markup_track_eval.py`, 2026-12-14): the labelled ball positions of
test_1..test_7, fed in as if they were detections.

| measure | value |
|---|---|
| bounce precision | 0.99 |
| bounce recall | 0.85 |
| bounce F1 | 0.92 |
| rallies correct | 32 / 58 (oracle on labelled events: 49 / 58 = 84.5%) |

All 29 missed bounces lie next to a gap in the markup: the test markup covers only short windows around events
(about 880 of 16,800 frames in test_1). With all ±8 frames labelled, every bounce was found. The rally count is low
for the same reason: most strokes fall between labelled windows. Real detections cover every frame, so these two
numbers do not bound the detector run from above.

### Paths and net cord (2026-12-15)

Both rules come from the errors on game_1..game_5 only. This is not a clean held-out result: test_1..test_7 had
already been scored once without these rules (52 of 58) and those six errors had been studied
(`reports/falsebounce-report.md`). They were scored again after the rules were written.

In both rows the labels supply the server and the exact start and end of each rally. Only the events in between come
from the ball. The next section has the result without that help.

| set | before | paths | paths + net cord | bounce recall | bounce precision |
|---|---|---|---|---|---|
| game_1..5 (222 rallies) | 201 | 210 | **214 (96.4%)** | 0.95 -> 0.98 | 0.85 -> 0.92 |
| test_1..7 (58 rallies) | 52 | not scored alone | **57 (98.3%)** | 0.97 -> 1.00 | 0.53 -> 0.58 |

- Paths: the detector sometimes picks another object for a few frames. Smoothing spread those jumps over real
  bounces and made false hits. Any limit from 70 to 220 px per frame gives 209 or 210 training rallies.
- Net cord: on game_1..5 no labelled bounce is within 20 px of the net, but 20 false ones are.
- Baseline: always giving the point against the last detected hitter is right in 169 of the 222 game_1..5 rallies
  (76.1%), against 214 for the judge. It was not run on test_1..7.
- The labelled end matters: ending each rally 0.1 s (12 frames) later lowers game_1..5 from 214 to 191.
- The detector was trained on game_1..4, so the game_1..5 figures also profit from a detector that knows the footage.
- Left on the training set: 8 rallies. Three need a better ending cut or label (game_4 41621, game_5 42985, and
  game_1 58, which starts mid-rally); the rest have a wrong or missing event near the end.

### Without labels: automatic rallies (2026-12-15)

`python -m tt_referee eval-auto` finds the rallies from the ball alone (`tt_referee/cut.py`), judges them and
compares with the labels. Tuned on game_1..5; test_1..7 scored once, after the settings were frozen.

| set | labelled rallies | found | right winner | extra cuts | cuts at a let |
|---|---|---|---|---|---|
| game_1..5 | 218 | 206 | **186 (85.3%)** | 18 | 5 |
| test_1..7 | 57 | 52 | **49 (86.0%)** | 2 | 4 |

Only rallies with a labelled serve count, so the totals are 4 and 1 lower than above.

The accuracy does not include false rallies. On test_1..7 the cutter also made 2 extra cuts and 4 cuts at a let, and
each can put a wrong point on the scoreboard. Counting those 6 as errors gives 49 of 63 (77.8%); on game_1..5 it gives
186 of 241 (77.2%). With 57 rallies, 49 right has a 95% interval of about 75% to 93%. The net position and the table
box come from the dataset's masks, not from the ball. `reports/auto.json` holds the game_1..5 run only.

- Start: a serve bounces on the server's side, then on the other side, within half a second. Between points players
  pass the ball back the same way, but slower and with no reply; that rule cuts the extra cuts from 51 to 18.
- End: the first event that decides the point (out, net, second bounce), or one second with no event. Ending on
  silence alone gave 157 right winners on game_1..5, because touches after the point counted.
- Floor: bounces outside the table box are dropped. On game_1..5 that removes 49 of 109 false bounces and 5 of 1,206
  real ones, and lifts right winners from 160 to 185. The box comes from the dataset's masks; for your own video
  pass `match NAME --table L,T,R,B`.
- The 18 serves not found (both sets): 9 have a serve bounce the detector missed, 5 never bounce on the far side
  (net or long), 4 have bounces just outside the 38-60 frame window. The window was not widened for them.
- 10 of the 18 extra cuts on game_1..5 are in game_3. Seven of those start inside a labelled "rally" of 15 to 47
  seconds, which probably holds several points, so they may be right. Not checked on video.

### Results with the trained detector (2026-12-14, before the rules above)

`eval-detect` on test_1..test_7 (6,836 labelled visible balls; `reports/detect.json`):

| video | recall | precision | median px |
|---|---|---|---|
| test_1 | 98.9% | 99.0% | 1.1 |
| test_2 | 99.0% | 98.2% | 1.1 |
| test_3 | 99.2% | 98.5% | 1.0 |
| test_4 | 99.2% | 98.7% | 1.0 |
| test_5 | 98.2% | 98.0% | 1.0 |
| test_6 | 99.5% | 99.2% | 1.0 |
| test_7 | 93.8% | 88.8% | 1.3 |
| all | 98.4% | 97.5% | 1.0 (p90 2.0) |

`eval-e2e test_1 ... test_7` (`reports/e2e.json`): **52 / 58 rallies correct (89.7%)**, 3 more than the oracle on
labelled events (49 / 58). Bounce recall 0.97, precision 0.53, F1 0.69: the track step finds almost every
labelled bounce but also reports about as many false ones. All 6 wrong rallies end with the ball going out
(25 / 31 `out` rallies right; every `net`, `winner` and fault rally right).

Where the false bounces come from (`scripts/false_bounce_report.py`, `reports/falsebounce-report.md`): 19 of the 58
rallies have no labelled bounce at all and hold 76 of the 163 unmatched predictions; several test_4 rallies are
labelled only with the serve and one hit. The event labels are incomplete, so 0.53 understates bounce precision,
and the oracle (which only sees labelled events) loses rallies the track gets right. Every one of the 6 wrong
rallies has an extra predicted hit or bounce near the end. Dropping bounces within 4 frames of a detected hit
lifts precision only to 0.56 and fixes no rally, so it is not applied.

## R3: match file, reel, viewer, local app

From the repository root, with the virtual environment active and the matching labels and detections in data/:

```
python -m tt_referee match test_1
python -m tt_referee match test_1 --detections data/detections/test_1.json --out reports/match/test_1.json
python -m tt_referee reel test_1 --video data/videos/test_1.mp4 --side left --pad 0.5 --out reel.mp4
```

Match files use zero-based frames. The frame rate is 120 for the OpenTTGames videos; for your own video it is read from
data/videos/NAME.mp4, or stated with `--fps` (also in `eval-e2e` and `eval-auto`). As in eval-e2e, labels supply
rally boundaries and serves. The scoreboard counts predicted points and skips unknown winners.
Players change ends after every game, so points and games belong to the player now on that side. The game_2 labels
agree: the right side opens the play after each of the four long breaks. The extra change of ends at 5 points in a
deciding game is not made, because the match length is unknown; from that point the scoreboard has the sides reversed.
The reel uses reports/match/NAME.json if present, otherwise it builds from default detections.
It requires ffmpeg on PATH, adds half a second on either side by default and has no captions.
Omit --side to include all rallies. Choose a new output path if the file already exists.

```
cd viewer
npm ci
npm test
npm run build
npm run dev
```

Open the printed local URL and choose the JSON and matching video. Both stay in your browser.
N and P jump between rallies. Space toggles playback when focus is outside form controls.
The score changes after the last frame of each rally.

For the optional upload API, return to the repository root. Install the detector dependencies
and export the trained model to data/models/wasb.xml as described above ("Training the WASB detector").
A job fails with a message if that file is missing.

```
uv pip install -e ".[app,detect,dev]"
python -m tt_referee serve --port 8000
```

The server listens only on 127.0.0.1 and serves viewer/dist at / if built. Use /docs or
the following commands to upload separately. Replace JOB_ID with the returned id and wait
for status `done` before fetching the match. Progress runs from 0 to 1.

Limits: 4 GB per upload (413), 5 running or waiting jobs (429). Requests from another website (a foreign `Origin` or
`Host` header) are refused.

```
curl -F "video=@data/videos/test_1.mp4" http://127.0.0.1:8000/jobs
curl -F "video=@slowmo.mp4" -F "capture_fps=240" http://127.0.0.1:8000/jobs
curl http://127.0.0.1:8000/jobs/JOB_ID
curl -o match.json http://127.0.0.1:8000/jobs/JOB_ID/match
```

The filename stem selects local labels, so use the original name only for the corresponding clip.
Labels need a 1920x1080 video; another size fails with a message. For `match` and the `eval-` commands, that check
needs your video in data/videos.
Videos without labels are cut automatically; their match JSON has no `truth`, and also contains all events and a
message. Uploads have no table box yet, so the net is assumed mid-picture and floor bounces count: expect worse
results than above. The numbers above are for 120 fps. With frames dropped from the same game_1..5 detections,
eval-auto's 185 of 218 right winners become 175-182 at 60 fps, 159-170 at 40 and 156-175 at 30, depending on which
frames are kept. These figures do not cover the ball detector itself:
on one short clip re-encoded to 30 fps (45 frames), its median error was 60 px, against 0 px at 120 fps.
Expect worse results on real 30 fps video; below 100 fps the match message carries a warning.

Phone slow motion is often saved as a 30 fps file, and the file does not say how it was filmed. State the real rate
with the `capture_fps` form field, or `--capture-fps` for `match`. Playback and the reel keep the file's rate.

Uploads and intermediate tracks are
temporary. Results remain in memory until the server stops.

## Credits

- OpenTTGames: Voeikov, Falaleev, Baikulov, "TTNet: Real-time temporal and spatial video analysis of table tennis",
  CVPR Workshops 2020. https://lab.osai.ai/
- Extended OpenTTGames labels: arXiv 2512.19327, https://github.com/moamal01/table_tennis_data

Both datasets are CC BY-NC-SA 4.0. No dataset files are kept in this repository, except the demo pictures in
`docs/demo/` (frames of OpenTTGames test_5, same licence).
