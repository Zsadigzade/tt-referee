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

## Credits

- OpenTTGames: Voeikov, Falaleev, Baikulov, "TTNet: Real-time temporal and spatial video analysis of table tennis",
  CVPR Workshops 2020. https://lab.osai.ai/
- Extended OpenTTGames labels: arXiv 2512.19327, https://github.com/moamal01/table_tennis_data

Both datasets are CC BY-NC-SA 4.0. No dataset files are kept in this repository.
