# False bounces on test_1 through test_7

> Snapshot of commit 0830c3f, before paths and the net-cord rule (README, "Paths and net cord"). Five of the six
> wrong rallies below are right since then. The script that made this report is in that commit.

Only 185 of 348 predictions matched. The detector missed 6 of 191 labels. It accepts a vertical turn during sustained horizontal motion. It checks neither table contact nor proximity to a separate hit. The debounce only blocks repeats of the same kind.

19 rallies have no bounce labels. They account for 76 of 163 unmatched predictions. In 12 of those rallies the first two detections follow the expected serve pattern. They show a bounce on the server’s side followed by one on the other side. This suggests incomplete labels explain part of the low precision.

142 of 163 unmatched turns have no ball_markup entry within three frames. Ball markup is sparse. A missing entry cannot prove a missed annotation or a false physical bounce. The score counts every unmatched turn against precision.

## Evidence for unmatched turns

Read top to bottom. The first applicable row wins. Across groups, 25 are within ten frames of a labelled hit. A paddle contact can also reverse vertical motion. The last group remains unexplained.

| Observation | Count | Three examples (video / frame) |
|---|---:|---|
| Detected hit within 4 frames | 17 | test_1 / 2338, test_2 / 198, test_2 / 326 |
| Labelled hit within 10 frames | 14 | test_1 / 1977, test_1 / 12718, test_3 / 2293 |
| No bounce labels in rally | 68 | test_1 / 4872, test_1 / 4917, test_1 / 11351 |
| Gap in ball markup | 46 | test_1 / 141, test_1 / 276, test_1 / 1396 |
| Turn with nearby ball markup | 18 | test_1 / 2107, test_2 / 465, test_2 / 738 |

## Proposed change

After detection, drop bounces within one LOOK step of any detected hit on either side. That is four frames at 120 fps. Keep the hits. The script tests this on a copy of from_track.

| Run | Matches | Unmatched | Precision | Recall | Correct rallies |
|---|---:|---:|---:|---:|---:|
| Original | 185 | 163 | 53.16% | 96.86% | 52/58 |
| Filter | 185 | 146 | 55.89% | 96.86% | 52/58 |

The same six rallies fail. This estimate uses the same clips used to choose the window. A real bounce just before a fast return could be lost.

## Wrong rallies

All six end out. The last seven strokes and bounces are shown at most. S means serve, H hit and B bounce. L and R give image side. Net crossings are ignored.

### test_1 122–3006 · predicted left, truth right

- Predicted `2374BR 2469BL 2503HL 2539BR 2672BL 2719HL 2750BR`
- Labelled `2232HR 2289BL 2338HL 2372BR 2504HL 2721HL 2909HL`
The detector missed the left hit at 2909. The right bounce at 2750 made the earlier left shot count as good.

### test_2 2188–2860 · predicted left, truth right

- Predicted `2671BL 2683HL 2719BR 2743HR 2784HL 2806BL 2810HR`
- Labelled `2616BR 2639HR 2671BL 2683HL 2720BR 2744HR 2784HL`
An extra right hit at 2810 has no following bounce. The judge awards left the point.

### test_4 15519–15676 · predicted left, truth right

- Predicted `15519SR 15534BR 15580BL 15591HL 15623BR`
- Labelled `15519SR 15592HL`
The right bounce at 15623 makes the left shot look good. The ending says left hit out.

### test_4 20857–21050 · predicted right, truth left

- Predicted `20857SR 20873BR 20922BL 20950HL 21001BR 21024HR 21045HL`
- Labelled `20857SR 20950HL 21027HR`
An extra left hit at 21045 makes left the last hitter with no bounce.

### test_4 23376–23494 · predicted right, truth left

- Predicted `23376SL 23395BL 23444BR 23465HR 23483HL`
- Labelled `23376SL 23469HL`
The judge uses the left hit at 23483 with no bounce. Even the labelled left hit at 23469 conflicts with the right-out ending.

### test_7 9647–9740 · predicted right, truth left

- Predicted `9647SR 9652HR 9658BR 9710HL`
- Labelled `9647SR 9658BR`
The extra left hit at 9710 overrides the failed right serve. Only the own-side serve bounce is labelled.

## All unmatched predictions

Each prediction takes the earliest unused bounce label within ±3 frames in its rally, regardless of side. Offset is label frame minus prediction frame. Positive means later. Ties prefer earlier frames. Nearest includes net crossings and the ending. Hit excludes serves. Coordinates use the detector’s interpolated, five-frame smoothed track in pixels. Velocities average four frames on each side in pixels per frame. Down is positive. Markup means a ball entry within ±3 frames.

| Video | Frame | Nearest | Offset | Hit ±10 | Side | x | y | Before | After | Markup | Group |
|---|---:|---|---:|---|---|---:|---:|---:|---:|---|---|
| test_1 | 141 | serve | -19 | False | right | 1126 | 637.6 | 2.84 | -5.48 | False | Gap in ball markup |
| test_1 | 276 | hit | +12 | False | left | 626 | 560.2 | 2.98 | -4.31 | False | Gap in ball markup |
| test_1 | 1396 | bounce | +21 | False | right | 1721 | 625.8 | 3.01 | -4.56 | False | Gap in ball markup |
| test_1 | 1927 | hit | +17 | False | left | 663 | 572.0 | 3.24 | -5.57 | False | Gap in ball markup |
| test_1 | 1977 | hit | +8 | True | right | 1361 | 656.5 | 6.57 | -3.76 | False | Labelled hit within 10 frames |
| test_1 | 2107 | net | +0 | False | right | 871 | 546.0 | 1.14 | -1.49 | True | Turn with nearby ball markup |
| test_1 | 2338 | hit | +0 | True | left | 364 | 499.2 | 1.32 | -1.33 | False | Detected hit within 4 frames |
| test_1 | 2469 | net | -21 | False | left | 592 | 560.9 | 5.04 | -7.68 | False | Gap in ball markup |
| test_1 | 2539 | hit | -35 | False | right | 1298 | 645.9 | 9.13 | -5.85 | False | Gap in ball markup |
| test_1 | 2672 | hit | +49 | False | left | 753 | 544.7 | 7.25 | -7.01 | False | Gap in ball markup |
| test_1 | 2750 | hit | -29 | False | right | 1087 | 618.0 | 12.32 | -5.95 | False | Gap in ball markup |
| test_1 | 4872 | serve | -20 | False | right | 1167 | 637.4 | 2.44 | -5.42 | False | No bounce labels in rally |
| test_1 | 4917 | hit | +18 | False | left | 645 | 559.3 | 2.65 | -3.28 | False | No bounce labels in rally |
| test_1 | 11351 | serve | -11 | False | right | 1241 | 643.6 | 3.88 | -3.77 | False | No bounce labels in rally |
| test_1 | 11396 | hit | +36 | False | left | 621 | 588.1 | 2.55 | -3.63 | False | No bounce labels in rally |
| test_1 | 11478 | hit | +19 | False | right | 1084 | 612.6 | 5.05 | -3.2 | False | No bounce labels in rally |
| test_1 | 11525 | hit | -28 | False | left | 565 | 576.4 | 3.12 | -4.95 | False | No bounce labels in rally |
| test_1 | 12622 | serve | -11 | False | right | 1270 | 650.8 | 2.49 | -4.15 | False | No bounce labels in rally |
| test_1 | 12670 | hit | +20 | False | left | 560 | 578.3 | 2.95 | -2.78 | False | No bounce labels in rally |
| test_1 | 12718 | hit | +6 | True | right | 1296 | 624.9 | 6.81 | -3.69 | False | Labelled hit within 10 frames |
| test_1 | 12766 | hit | +15 | False | left | 626 | 557.1 | 3.06 | -5.06 | False | No bounce labels in rally |
| test_1 | 12806 | hit | +16 | False | right | 1162 | 570.6 | 3.88 | -4.6 | False | No bounce labels in rally |
| test_1 | 12873 | hit | +36 | False | left | 682 | 539.6 | 4.19 | -3.59 | False | No bounce labels in rally |
| test_1 | 12940 | hit | -31 | False | right | 1258 | 654.6 | 8.45 | -3.24 | False | No bounce labels in rally |
| test_1 | 13905 | serve | -18 | False | left | 629 | 545.8 | 2.65 | -2.61 | False | No bounce labels in rally |
| test_1 | 13955 | hit | +16 | False | right | 1096 | 571.0 | 3.01 | -2.49 | False | No bounce labels in rally |
| test_1 | 14011 | hit | -40 | False | left | 610 | 602.4 | 3.02 | -2.65 | False | No bounce labels in rally |
| test_1 | 14102 | ending | +33 | False | right | 1169 | 567.4 | 4.46 | -4.44 | False | No bounce labels in rally |
| test_1 | 15291 | serve | -13 | False | left | 574 | 551.0 | 3.52 | -2.07 | False | Gap in ball markup |
| test_1 | 15336 | hit | +18 | False | right | 1168 | 644.3 | 3.4 | -2.34 | False | Gap in ball markup |
| test_2 | 198 | bounce | -21 | False | left | 91 | 502.7 | 1.75 | -4.97 | False | Detected hit within 4 frames |
| test_2 | 292 | hit | -41 | False | left | 558 | 586.7 | 6.04 | -4.47 | False | Gap in ball markup |
| test_2 | 326 | net | +17 | False | left | 390 | 505.0 | 7.11 | -4.36 | False | Detected hit within 4 frames |
| test_2 | 465 | net | -11 | False | right | 1258 | 545.2 | 5.91 | -5.2 | True | Turn with nearby ball markup |
| test_2 | 634 | net | -17 | False | left | 512 | 583.4 | 4.96 | -4.17 | False | Gap in ball markup |
| test_2 | 665 | bounce | +27 | False | left | 131 | 519.1 | 14.19 | -5.47 | False | Gap in ball markup |
| test_2 | 738 | net | -13 | False | left | 616 | 580.5 | 6.1 | -3.78 | True | Turn with nearby ball markup |
| test_2 | 966 | hit | -42 | False | left | 480 | 585.3 | 5.68 | -5.14 | False | Gap in ball markup |
| test_2 | 2415 | net | -13 | False | right | 1230 | 545.7 | 3.71 | -4.46 | True | Turn with nearby ball markup |
| test_2 | 2806 | net | +13 | False | left | 853 | 339.7 | 3.78 | -3.38 | False | Detected hit within 4 frames |
| test_3 | 2243 | serve | -21 | False | left | 681 | 522.2 | 3.3 | -2.3 | False | No bounce labels in rally |
| test_3 | 2293 | hit | +8 | True | right | 1276 | 587.9 | 4.16 | -1.98 | False | Labelled hit within 10 frames |
| test_3 | 3408 | hit | +4 | True | right | 1767 | 501.4 | 1.35 | -0.89 | False | Detected hit within 4 frames |
| test_3 | 4850 | hit | +2 | True | left | 509 | 527.2 | 4.37 | -4.74 | False | Detected hit within 4 frames |
| test_3 | 5137 | hit | +0 | True | left | 152 | 485.8 | 4.71 | -6.22 | False | Detected hit within 4 frames |
| test_3 | 5344 | bounce | -22 | False | right | 1558 | 511.0 | 2.18 | -20.72 | False | Detected hit within 4 frames |
| test_3 | 5417 | net | -22 | False | left | 527 | 542.3 | 6.66 | -5.88 | False | Gap in ball markup |
| test_3 | 5567 | net | -15 | False | left | 674 | 526.5 | 6.99 | -7.72 | True | Turn with nearby ball markup |
| test_4 | 1961 | hit | -1 | True | right | 1069 | 670.8 | 14.16 | -4.75 | True | Detected hit within 4 frames |
| test_4 | 2009 | hit | +38 | False | left | 547 | 694.8 | 6.17 | -3.67 | False | Gap in ball markup |
| test_4 | 2052 | hit | -5 | True | left | 131 | 551.2 | 11.27 | -11.36 | True | Labelled hit within 10 frames |
| test_4 | 2141 | net | +7 | False | right | 1184 | 600.0 | 2.75 | -16.66 | True | Turn with nearby ball markup |
| test_4 | 7099 | net | -9 | False | left | 834 | 652.4 | 1.97 | -10.42 | True | Turn with nearby ball markup |
| test_4 | 7369 | hit | -10 | True | right | 1614 | 567.7 | 3.42 | -6.95 | False | Detected hit within 4 frames |
| test_4 | 7452 | bounce | -39 | False | left | 129 | 860.8 | 2.79 | -77.99 | True | Turn with nearby ball markup |
| test_4 | 7463 | net | +33 | False | left | 82 | 541.8 | 10.15 | -6.72 | False | Gap in ball markup |
| test_4 | 7517 | net | -21 | False | right | 1219 | 662.0 | 5.41 | -5.85 | False | Gap in ball markup |
| test_4 | 7595 | hit | +0 | True | right | 1845 | 710.7 | 3.73 | -6.19 | False | Detected hit within 4 frames |
| test_4 | 9757 | serve | -13 | False | right | 1366 | 701.9 | 4.13 | -3.63 | False | Gap in ball markup |
| test_4 | 10607 | serve | -21 | False | right | 1273 | 705.7 | 3.61 | -4.18 | False | No bounce labels in rally |
| test_4 | 10652 | hit | +19 | False | left | 656 | 664.4 | 2.05 | -3.74 | False | No bounce labels in rally |
| test_4 | 10721 | hit | +44 | False | right | 1058 | 629.2 | 2.55 | -0.84 | False | No bounce labels in rally |
| test_4 | 10804 | hit | -39 | False | left | 676 | 673.7 | 3.57 | -2.46 | False | No bounce labels in rally |
| test_4 | 12217 | serve | -19 | False | left | 612 | 633.6 | 3.63 | -3.13 | False | No bounce labels in rally |
| test_4 | 12266 | hit | +38 | False | right | 1058 | 678.9 | 3.6 | -3.45 | False | No bounce labels in rally |
| test_4 | 12307 | hit | -3 | True | right | 1059 | 695.0 | 9.47 | -4.85 | False | Detected hit within 4 frames |
| test_4 | 13168 | serve | -21 | False | left | 654 | 632.8 | 3.12 | -2.83 | False | No bounce labels in rally |
| test_4 | 13200 | hit | +35 | False | left | 838 | 661.1 | 2.08 | -8.77 | False | No bounce labels in rally |
| test_4 | 13213 | hit | +22 | False | right | 1088 | 656.0 | 2.81 | -2.49 | False | No bounce labels in rally |
| test_4 | 13299 | hit | +39 | False | left | 732 | 716.4 | 6.37 | -3.58 | False | No bounce labels in rally |
| test_4 | 15534 | serve | -15 | False | right | 1329 | 695.2 | 4.66 | -4.24 | False | No bounce labels in rally |
| test_4 | 15580 | hit | +12 | False | left | 529 | 636.6 | 2.9 | -2.7 | False | No bounce labels in rally |
| test_4 | 15623 | hit | -31 | False | right | 897 | 630.3 | 2.82 | -2.93 | False | No bounce labels in rally |
| test_4 | 16550 | serve | -17 | False | right | 1426 | 720.4 | 4.0 | -4.66 | False | No bounce labels in rally |
| test_4 | 18254 | serve | -19 | False | left | 615 | 635.5 | 3.34 | -2.93 | False | No bounce labels in rally |
| test_4 | 18281 | hit | +40 | False | left | 758 | 650.3 | 1.17 | -9.27 | False | No bounce labels in rally |
| test_4 | 18302 | hit | +19 | False | right | 1082 | 681.5 | 3.77 | -3.37 | False | No bounce labels in rally |
| test_4 | 18321 | hit | +0 | True | right | 1238 | 630.9 | 0.99 | -1.72 | False | Labelled hit within 10 frames |
| test_4 | 18329 | hit | -8 | True | right | 929 | 664.7 | 10.16 | -4.12 | False | Labelled hit within 10 frames |
| test_4 | 18371 | hit | +29 | False | left | 574 | 637.8 | 2.88 | -2.87 | False | No bounce labels in rally |
| test_4 | 18449 | hit | +11 | False | right | 1325 | 695.5 | 5.98 | -4.41 | False | No bounce labels in rally |
| test_4 | 18471 | hit | -11 | False | right | 948 | 656.4 | 1.73 | -4.95 | False | No bounce labels in rally |
| test_4 | 19450 | serve | -17 | False | left | 619 | 629.4 | 3.47 | -2.8 | False | No bounce labels in rally |
| test_4 | 19479 | serve | -46 | False | left | 795 | 646.9 | 1.38 | -9.59 | False | No bounce labels in rally |
| test_4 | 19496 | hit | +31 | False | right | 1091 | 657.9 | 3.89 | -2.34 | False | No bounce labels in rally |
| test_4 | 19578 | hit | +36 | False | left | 527 | 683.0 | 4.87 | -4.88 | False | No bounce labels in rally |
| test_4 | 19639 | hit | -25 | False | right | 1114 | 638.4 | 4.18 | -6.31 | False | No bounce labels in rally |
| test_4 | 20873 | serve | -16 | False | right | 1284 | 703.6 | 3.73 | -3.74 | False | No bounce labels in rally |
| test_4 | 20922 | hit | +28 | False | left | 746 | 691.0 | 3.49 | -3.08 | False | No bounce labels in rally |
| test_4 | 21001 | hit | +26 | False | right | 1056 | 656.2 | 3.49 | -3.0 | False | No bounce labels in rally |
| test_4 | 22055 | serve | -18 | False | right | 1356 | 691.2 | 3.23 | -4.0 | False | No bounce labels in rally |
| test_4 | 22106 | hit | +32 | False | left | 724 | 640.1 | 2.62 | -3.19 | False | No bounce labels in rally |
| test_4 | 22191 | hit | +48 | False | right | 1036 | 645.3 | 3.67 | -2.79 | False | No bounce labels in rally |
| test_4 | 22290 | hit | +30 | False | left | 575 | 659.2 | 4.48 | -3.58 | False | No bounce labels in rally |
| test_4 | 22337 | hit | -17 | False | left | 878 | 637.0 | 4.4 | -4.35 | False | No bounce labels in rally |
| test_4 | 23395 | serve | -19 | False | left | 631 | 630.3 | 3.28 | -2.92 | False | No bounce labels in rally |
| test_4 | 23444 | hit | +25 | False | right | 1104 | 655.1 | 3.08 | -3.16 | False | No bounce labels in rally |
| test_4 | 30155 | serve | -21 | False | left | 579 | 624.8 | 3.41 | -3.14 | False | Gap in ball markup |
| test_4 | 30347 | net | -9 | False | right | 1130 | 672.0 | 5.65 | -3.56 | True | Turn with nearby ball markup |
| test_4 | 30702 | hit | -17 | False | right | 1304 | 556.8 | 9.03 | -1.43 | False | Gap in ball markup |
| test_4 | 31765 | bounce | -21 | False | left | 616 | 636.4 | 13.11 | -0.78 | False | Detected hit within 4 frames |
| test_4 | 31914 | net | -18 | False | left | 475 | 699.5 | 6.11 | -4.32 | False | Gap in ball markup |
| test_4 | 33307 | hit | +15 | False | left | 705 | 627.8 | 2.38 | -2.2 | False | Gap in ball markup |
| test_4 | 33455 | net | -21 | False | left | 719 | 628.9 | 2.47 | -3.66 | False | Gap in ball markup |
| test_4 | 34798 | serve | -15 | False | right | 1300 | 711.6 | 3.78 | -3.27 | False | No bounce labels in rally |
| test_4 | 34844 | hit | +29 | False | left | 715 | 682.9 | 2.84 | -3.05 | False | No bounce labels in rally |
| test_5 | 748 | serve | -17 | False | right | 1222 | 618.7 | 3.7 | -2.81 | False | Gap in ball markup |
| test_5 | 2292 | bounce | -10 | False | right | 1356 | 636.7 | 7.3 | -10.01 | True | Turn with nearby ball markup |
| test_5 | 5460 | hit | +6 | True | left | 477 | 689.9 | 4.65 | -4.52 | False | Labelled hit within 10 frames |
| test_5 | 5494 | net | -11 | False | right | 1195 | 648.0 | 2.61 | -3.97 | True | Turn with nearby ball markup |
| test_5 | 6785 | serve | -22 | False | right | 1144 | 629.1 | 3.48 | -2.09 | False | Gap in ball markup |
| test_5 | 6830 | hit | +12 | False | left | 637 | 687.2 | 3.71 | -1.69 | False | Gap in ball markup |
| test_5 | 6892 | net | -21 | False | right | 1124 | 651.8 | 2.71 | -3.08 | False | Gap in ball markup |
| test_5 | 6922 | hit | -5 | True | right | 1229 | 597.2 | 2.87 | -1.68 | False | Labelled hit within 10 frames |
| test_5 | 6974 | hit | -5 | True | left | 467 | 622.9 | 1.09 | -2.22 | False | Labelled hit within 10 frames |
| test_5 | 6994 | net | -10 | False | right | 1161 | 622.2 | 3.41 | -3.07 | True | Turn with nearby ball markup |
| test_5 | 11378 | hit | +13 | False | right | 1182 | 626.7 | 3.19 | -3.44 | False | Gap in ball markup |
| test_5 | 11436 | hit | +25 | False | left | 624 | 641.0 | 5.4 | -3.62 | False | Gap in ball markup |
| test_5 | 11485 | ending | +15 | False | right | 1203 | 710.8 | 8.5 | -4.62 | False | Gap in ball markup |
| test_6 | 492 | hit | +18 | False | left | 811 | 626.7 | 2.14 | -2.27 | False | Gap in ball markup |
| test_6 | 610 | hit | +8 | True | left | 623 | 680.7 | 6.56 | -9.08 | True | Labelled hit within 10 frames |
| test_6 | 3095 | net | -25 | False | right | 1247 | 647.9 | 3.3 | -2.66 | False | Gap in ball markup |
| test_6 | 3260 | net | -25 | False | right | 1389 | 661.3 | 5.18 | -6.26 | False | Gap in ball markup |
| test_6 | 3572 | net | -9 | False | right | 1177 | 713.1 | 8.69 | -7.83 | True | Turn with nearby ball markup |
| test_6 | 3841 | net | -5 | False | left | 742 | 675.3 | 8.56 | -8.4 | True | Turn with nearby ball markup |
| test_6 | 5480 | serve | -17 | False | left | 706 | 616.1 | 4.16 | -2.22 | False | Gap in ball markup |
| test_6 | 5530 | net | -20 | False | right | 1175 | 661.6 | 2.97 | -3.13 | False | Gap in ball markup |
| test_6 | 6323 | serve | -20 | False | right | 1289 | 713.4 | 1.95 | -3.25 | False | Gap in ball markup |
| test_6 | 7399 | net | -10 | False | left | 635 | 632.6 | 3.72 | -5.81 | True | Turn with nearby ball markup |
| test_6 | 9227 | hit | -2 | True | left | 230 | 702.2 | 18.8 | -27.66 | False | Detected hit within 4 frames |
| test_6 | 9257 | hit | +14 | False | right | 1481 | 673.7 | 8.0 | -7.96 | False | Gap in ball markup |
| test_7 | 1178 | ending | +7 | False | left | 440 | 571.8 | 4.99 | -2.56 | False | Gap in ball markup |
| test_7 | 2473 | hit | +24 | False | left | 700 | 571.4 | 3.06 | -2.63 | False | Gap in ball markup |
| test_7 | 2553 | hit | +33 | False | right | 1141 | 533.1 | 3.2 | -3.2 | False | Gap in ball markup |
| test_7 | 2586 | hit | +0 | True | right | 1302 | 459.1 | 6.82 | -2.52 | False | Detected hit within 4 frames |
| test_7 | 2621 | net | -13 | False | left | 726 | 480.1 | 2.81 | -3.62 | True | Turn with nearby ball markup |
| test_7 | 2840 | ending | +31 | False | right | 1830 | 480.3 | 26.31 | -3.42 | False | Detected hit within 4 frames |
| test_7 | 4890 | net | -23 | False | right | 1162 | 536.2 | 3.83 | -1.48 | False | Gap in ball markup |
| test_7 | 5016 | hit | -2 | True | right | 1413 | 408.8 | 3.01 | -4.3 | False | Detected hit within 4 frames |
| test_7 | 6681 | bounce | +4 | False | right | 1067 | 516.7 | 5.04 | -25.85 | True | Turn with nearby ball markup |
| test_7 | 7015 | hit | +17 | False | left | 630 | 610.1 | 7.68 | -4.42 | False | Gap in ball markup |
| test_7 | 7314 | hit | +14 | False | left | 599 | 585.0 | 7.25 | -3.63 | False | Gap in ball markup |
| test_7 | 7711 | net | -9 | False | left | 670 | 467.6 | 4.16 | -3.51 | True | Turn with nearby ball markup |
| test_7 | 10901 | serve | -19 | False | right | 1172 | 473.8 | 3.2 | -2.02 | False | No bounce labels in rally |
| test_7 | 10954 | hit | +11 | False | left | 699 | 557.9 | 3.4 | -2.47 | False | No bounce labels in rally |
| test_7 | 11002 | hit | +26 | False | right | 1082 | 496.7 | 1.7 | -2.49 | False | No bounce labels in rally |
| test_7 | 11085 | hit | +27 | False | left | 710 | 570.0 | 4.88 | -2.82 | False | No bounce labels in rally |
| test_7 | 11148 | hit | -36 | False | right | 1095 | 538.0 | 2.42 | -4.19 | False | No bounce labels in rally |
| test_7 | 11226 | hit | +10 | True | left | 552 | 524.8 | 4.11 | -3.62 | False | Labelled hit within 10 frames |
| test_7 | 11275 | hit | +19 | False | right | 1167 | 481.9 | 3.38 | -3.55 | False | No bounce labels in rally |
| test_7 | 11310 | hit | -16 | False | right | 924 | 477.8 | 4.66 | -3.96 | False | No bounce labels in rally |
| test_7 | 13383 | serve | -17 | False | left | 674 | 487.1 | 3.64 | -2.31 | False | No bounce labels in rally |
| test_7 | 13426 | hit | +25 | False | right | 1187 | 519.8 | 2.45 | -3.23 | False | No bounce labels in rally |
| test_7 | 13490 | hit | +7 | True | left | 478 | 544.0 | 4.34 | -3.89 | False | Labelled hit within 10 frames |
| test_7 | 13542 | hit | +18 | False | right | 1217 | 500.8 | 3.13 | -4.65 | False | No bounce labels in rally |
| test_7 | 13596 | hit | +15 | False | left | 500 | 615.0 | 7.77 | -2.81 | False | No bounce labels in rally |
| test_7 | 13641 | hit | +18 | False | right | 1120 | 496.6 | 3.18 | -3.92 | False | No bounce labels in rally |
| test_7 | 13685 | hit | +25 | False | left | 682 | 551.6 | 6.94 | -2.68 | False | No bounce labels in rally |
| test_7 | 13752 | hit | +38 | False | right | 1339 | 544.6 | 4.33 | -5.84 | False | No bounce labels in rally |
| test_7 | 13823 | hit | +10 | True | left | 459 | 547.6 | 6.13 | -6.47 | False | Labelled hit within 10 frames |
| test_7 | 15266 | serve | -10 | False | left | 587 | 468.3 | 3.38 | -3.46 | False | Gap in ball markup |
| test_7 | 15310 | hit | +12 | False | right | 1194 | 467.1 | 3.34 | -2.47 | False | Gap in ball markup |
| test_7 | 15370 | hit | +10 | True | left | 572 | 473.2 | 3.83 | -3.89 | False | Labelled hit within 10 frames |
