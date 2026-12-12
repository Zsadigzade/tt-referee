# tt-referee

A phone-video table tennis referee. R0 measures how well a rules-based rally judge scores points on the
OpenTTGames dataset, before any own filming.

## Setup

```
uv venv
uv pip install -e .[dev]
uv run pytest
python -m tt_referee download            # markup zips + extended labels for all 12 videos
python -m tt_referee download --videos test_1 game_1   # also the mp4s (large)
```

Downloads go to `data/` (gitignored, resumable: present files are skipped):
`data/zips/{name}.zip`, `data/markup/{name}/` (unzipped), `data/extended/{name}.json`, `data/videos/{name}.mp4`.

## Data facts (checked 2026-12-12)

- Markup zip contents (all 12 the same): `ball_markup.json`, `events_markup.json`, `segmentation_masks/{frame}.png`.
- `events_markup.json`: `{frame: "bounce" | "net" | "empty_event"}`. `ball_markup.json`: `{frame: {"x", "y"}}` in
  1920x1080 pixels, `x = -1` means absent; positions exist only in windows around events.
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

| set | rallies | judged | correct | accuracy | coverage |
|---|---|---|---|---|---|
| all 12 videos | 281 | 280 | 267 | **95.0%** | 99.6% |
| train (game_1..5) | 223 | 222 | 218 | 97.8% | 99.6% |
| test (test_1..7) | 58 | 58 | 49 | 84.5% | 100% |

| ending | total | correct |
|---|---|---|
| out | 140 | 136 |
| net | 83 | 82 |
| winner | 34 | 28 |
| miss_on_own_side | 10 | 10 |
| not_hitting_ball | 10 | 7 |
| double_bounce | 4 | 4 |

The test markup covers fewer rallies: 19 of 58 test rallies have no bounce event at all (train: 2 of 223). In
those rallies the rule sees no bounce after the last hit and calls the last hitter wrong. That is often right by
luck, because most rallies end in an error by the last hitter.

Why the rule missed (first 10 errors in `reports/oracle.json`; frames from the label JSONs and ball markup):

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

All 10 are label gaps or label errors, not a rule bug: missing stroke (1, 5, 7, 9, 10), missing bounces (6-10),
mislabelled side (3, 4) and a duplicate ending (2).

## Credits

- OpenTTGames: Voeikov, Falaleev, Baikulov, "TTNet: Real-time temporal and spatial video analysis of table tennis",
  CVPR Workshops 2020. https://lab.osai.ai/
- Extended OpenTTGames labels: arXiv 2512.19327, https://github.com/moamal01/table_tennis_data

Both datasets are CC BY-NC-SA 4.0. No dataset files are kept in this repository.
