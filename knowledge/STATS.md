# Stats across the analysed videos

Rebuilt 2026-12-16 20:53 from 224 analysed videos: 205 counted, 12 in the contrast set (weaker videos), 6 showreels or compilations (kept out of the numbers), 1 reposts (counted once).

Each cell is the median over videos; the bracket is the middle half (25th to 75th percentile) when there are 4 or more videos. All numbers are measured by the analyzer; see `_calibration/report.md` for how exact each one is. Sound numbers are from YouTube copies, not studio masters.

## Overall, and strong against weak

| measure | strong (n=205) | weak (contrast set) (n=12) |
|---|---|---|
| length (s) | 63 (54 to 75) | 63 (39 to 109) |
| shots per minute | 14.8 (10.9 to 19.6) | 6.7 (4.5 to 12.5) |
| median shot length (s) | 3.44 (2.64 to 4.34) | 7.28 (2.58 to 11.46) |
| picture events per second | 0.89 (0.77 to 1.02) | 0.82 (0.67 to 1.03) |
| measured moves per second | 2.18 (1.71 to 2.85) | 2.43 (2.00 to 3.70) |
| share of fully still frames (includes repeated frames) | 0.144 (0.131 to 0.168) | 0.315 (0.212 to 0.541) |
| longest still stretch (s) | 2.80 (2.04 to 3.44) | 2.88 (2.23 to 3.54) |
| entrance length (ms) | 560 (440 to 715) | 375 (236 to 449) |
| exit length (ms) | 480 (360 to 620) | 391 (273 to 434) |
| share of moves with overshoot > 3 % | 0.15 (0.12 to 0.17) | 0.09 (0.07 to 0.19) |
| stagger gap (ms) | 180 (120 to 240) | 200 (170 to 229) |
| stagger groups per minute | 5.3 (3.0 to 8.1) | 6.1 (1.9 to 14.5) |
| whole-frame moves per minute (camera and transition moves) | 21.6 (16.6 to 25.0) | 7.1 (4.1 to 14.9) |
| share of transitions that are plain hard cuts | 0.12 (0.07 to 0.20) | 0.12 (0.10 to 0.25) |
| length of the other transitions (ms) | 1080 (920 to 1240) | 920 (676 to 1313) |
| scene changes per minute | 14.7 (11.2 to 17.6) | 10.2 (7.6 to 13.2) |
| scene changes that carry content (element stays, shape grows, match) | 0.11 (0.05 to 0.18) | 0.20 (0.07 to 0.25) |
| scene changes linked by motion only | 0.60 (0.43 to 0.71) | 0.43 (0.18 to 0.60) |
| scene changes with only a weak link (background, colour, focus) | 0.23 (0.15 to 0.35) | 0.20 (0.15 to 0.46) |
| scene changes with no link found | 0.00 (0.00 to 0.07) | 0.00 (0.00 to 0.04) |
| scene changes where an element stays on screen | 0.06 (0.00 to 0.12) | 0.07 (0.00 to 0.16) |
| scene changes that keep the background colour | 0.69 (0.54 to 0.82) | 0.75 (0.65 to 1.00) |
| scene changes where a colour carries | 0.35 (0.15 to 0.55) | 0.30 (0.15 to 0.41) |
| jump of the focus point at a scene change (share of the frame) | 0.158 (0.123 to 0.198) | 0.103 (0.073 to 0.192) |
| on-screen time per word (ms, lines held 400 ms or more) | 720 (589 to 1087) | 1581 (846 to 1952) |
| words on screen per second (same lines) | 2.27 (1.26 to 3.66) | 3.60 (1.84 to 4.93) |
| share of time on a light theme | 0.91 (0.65 to 1.00) | 1.00 (0.94 to 1.00) |
| share of the picture that is saturated colour | 0.227 (0.088 to 0.386) | 0.102 (0.026 to 0.142) |
| share of the picture in the brand colour | 0.093 (0.033 to 0.194) | 0.077 (0.017 to 0.090) |
| photo slots (faces) | 10 (2 to 23) | 0 (0 to 10) |
| music tempo (bpm, sure grids only) | 115 (103 to 126) | 123 (115 to 123) |
| loudness (LUFS, YouTube copy) | -15.0 (-17.3 to -12.8) | -13.6 (-16.1 to -12.7) |
| voice above music (LU) | 8.9 (6.5 to 11.3) | 12.7 (12.6 to 17.5) |
| sound hits per minute | 55.0 (31.0 to 79.0) | 29.5 (15.2 to 60.5) |
| sound minus picture (ms) | 9 (-12 to 34) | 1 (-13 to 12) |
| share of picture events with a sound | 0.28 (0.17 to 0.41) | 0.16 (0.08 to 0.26) |
| cuts on the beat, above chance | -0.03 (-0.11 to 0.06) | -0.04 (-0.16 to 0.02) |
| share of videos with a voiceover | 0.88 | 0.50 |
| voice pace (words per second) | 2.80 (2.63 to 2.98) | 3.15 (2.58 to 3.27) |

### What separates strong from weak (largest gaps first)

| measure | strong | weak | strong / weak |
|---|---|---|---|
| whole-frame moves per minute (camera and transition moves) | 21.6 | 7.1 | x3.03 |
| share of the picture that is saturated colour | 0.227 | 0.102 | x2.24 |
| shots per minute | 14.8 | 6.7 | x2.23 |
| on-screen time per word (ms, lines held 400 ms or more) | 720 | 1581 | x0.46 |
| share of fully still frames (includes repeated frames) | 0.144 | 0.315 | x0.46 |
| median shot length (s) | 3.44 | 7.28 | x0.47 |
| sound hits per minute | 55.0 | 29.5 | x1.86 |
| share of videos with a voiceover | 0.88 | 0.50 | x1.77 |
| scene changes that carry content (element stays, shape grows, match) | 0.11 | 0.20 | x0.57 |
| share of picture events with a sound | 0.28 | 0.16 | x1.75 |
| words on screen per second (same lines) | 2.27 | 3.60 | x0.63 |
| jump of the focus point at a scene change (share of the frame) | 0.158 | 0.103 | x1.54 |
| share of moves with overshoot > 3 % | 0.15 | 0.09 | x1.54 |
| entrance length (ms) | 560 | 375 | x1.49 |

The contrast set has only 12 videos, so read these gaps as hints, not rules.

## Easing classes (share of well-measured moves)

| group | 1st | 2nd | 3rd | 4th | 5th |
|---|---|---|---|---|---|
| strong: entrances | expo-out 0.24 | strong ease-out 0.17 | back/overshoot 0.15 | anticipation 0.14 | ease-out 0.12 |
| strong: exits | back/overshoot 0.24 | strong ease-in 0.17 | anticipation 0.10 | ease-in 0.10 | expo-in 0.07 |
| weak: entrances | expo-out 0.24 | strong ease-out 0.16 | anticipation 0.16 | back/overshoot 0.10 | ease-out 0.07 |
| weak: exits | back/overshoot 0.23 | strong ease-in 0.12 | near-linear 0.12 | ease-in 0.12 | expo-in 0.08 |

## Per category

| measure | 01 SaaS UI Motion Graphics (n=132) | 02 2D Character & Illustration (n=22) | 03 3D & Isometric (n=13) | 04 Mobile App Promo (n=11) | 05 Collage Motion Graphics (n=11) | 06 Kinetic Typography & Branding (n=10) | 08 Real Estate Map Reels (n=5) | ref (n=1) |
|---|---|---|---|---|---|---|---|---|
| length (s) | 65 (58 to 73) | 59 (46 to 69) | 75 (56 to 86) | 44 (34 to 62) | 66 (38 to 100) | 37 (28 to 59) | 108 (96 to 109) | 58 |
| shots per minute | 14.8 (11.9 to 18.4) | 10.7 (8.4 to 17.6) | 9.7 (7.3 to 13.2) | 19.0 (16.8 to 21.8) | 20.0 (16.0 to 24.6) | 25.9 (14.7 to 29.2) | 2.2 (1.3 to 2.5) | 29.9 |
| median shot length (s) | 3.52 (2.79 to 4.21) | 4.49 (2.88 to 6.15) | 4.32 (3.21 to 6.88) | 3.04 (2.52 to 3.37) | 2.36 (2.15 to 3.17) | 2.15 (1.98 to 2.88) | 23.42 (14.73 to 31.37) | 1.63 |
| picture events per second | 0.88 (0.81 to 0.99) | 0.70 (0.61 to 0.86) | 0.79 (0.53 to 1.06) | 1.07 (0.89 to 1.29) | 1.06 (0.89 to 1.38) | 0.96 (0.94 to 1.22) | 1.27 (0.94 to 1.46) | 1.77 |
| measured moves per second | 2.13 (1.84 to 2.68) | 2.04 (1.43 to 2.86) | 1.61 (1.32 to 2.42) | 2.91 (2.58 to 3.26) | 2.32 (2.01 to 3.19) | 2.76 (2.27 to 3.71) | 3.59 (1.92 to 4.54) | 2.85 |
| share of fully still frames (includes repeated frames) | 0.143 (0.130 to 0.160) | 0.141 (0.124 to 0.180) | 0.154 (0.142 to 0.183) | 0.140 (0.130 to 0.173) | 0.144 (0.132 to 0.340) | 0.134 (0.132 to 0.154) | 0.199 (0.162 to 0.281) | 0.135 |
| longest still stretch (s) | 2.96 (2.24 to 3.53) | 3.10 (2.54 to 3.92) | 2.50 (1.96 to 3.14) | 2.28 (1.79 to 2.92) | 3.04 (2.40 to 3.66) | 2.18 (2.05 to 2.24) | 0.63 (0.30 to 0.73) | 1.88 |
| entrance length (ms) | 570 (480 to 720) | 484 (400 to 667) | 560 (417 to 642) | 520 (435 to 635) | 601 (510 to 880) | 570 (412 to 740) | 307 (268 to 349) | 283 |
| exit length (ms) | 484 (361 to 640) | 513 (334 to 680) | 520 (320 to 580) | 460 (255 to 510) | 560 (494 to 607) | 440 (400 to 540) | 350 (320 to 400) | 433 |
| share of moves with overshoot > 3 % | 0.14 (0.11 to 0.17) | 0.19 (0.14 to 0.22) | 0.15 (0.14 to 0.16) | 0.14 (0.13 to 0.18) | 0.17 (0.15 to 0.21) | 0.14 (0.10 to 0.15) | 0.06 (0.06 to 0.16) | 0.18 |
| stagger gap (ms) | 167 (110 to 240) | 140 (120 to 241) | 210 (130 to 280) | 234 (180 to 270) | 200 (150 to 230) | 178 (125 to 265) | 192 (183 to 233) | 225 |
| stagger groups per minute | 5.0 (3.0 to 7.3) | 6.9 (2.4 to 8.1) | 3.1 (2.8 to 8.0) | 8.3 (3.3 to 10.7) | 5.7 (3.7 to 10.7) | 6.6 (5.4 to 13.4) | 9.5 (9.3 to 23.8) | 5.2 |
| whole-frame moves per minute (camera and transition moves) | 22.6 (18.5 to 26.3) | 18.6 (14.6 to 21.3) | 16.8 (12.4 to 23.1) | 22.0 (20.6 to 25.6) | 20.7 (16.6 to 23.3) | 16.9 (7.0 to 21.3) | 7.7 (7.1 to 9.4) | 31.9 |
| share of transitions that are plain hard cuts | 0.12 (0.07 to 0.18) | 0.13 (0.09 to 0.21) | 0.12 (0.03 to 0.22) | 0.23 (0.06 to 0.27) | 0.15 (0.10 to 0.47) | 0.21 (0.11 to 0.30) | 0.00 (0.00 to 0.00) | 0.18 |
| length of the other transitions (ms) | 1100 (980 to 1225) | 1167 (1006 to 1383) | 1210 (980 to 1560) | 940 (768 to 1150) | 1040 (874 to 1230) | 910 (740 to 965) | 1000 (667 to 1133) | 683 |
| scene changes per minute | 14.7 (11.7 to 16.6) | 12.8 (10.1 to 15.5) | 9.6 (7.0 to 14.6) | 19.0 (16.2 to 23.1) | 18.2 (16.0 to 21.5) | 20.7 (13.5 to 24.6) | 3.3 (2.7 to 8.5) | 22.7 |
| scene changes that carry content (element stays, shape grows, match) | 0.10 (0.05 to 0.18) | 0.12 (0.10 to 0.17) | 0.05 (0.00 to 0.30) | 0.13 (0.03 to 0.14) | 0.12 (0.11 to 0.28) | 0.12 (0.08 to 0.19) | 0.00 (0.00 to 0.07) | 0.18 |
| scene changes linked by motion only | 0.64 (0.54 to 0.73) | 0.47 (0.41 to 0.62) | 0.50 (0.40 to 0.67) | 0.47 (0.40 to 0.70) | 0.42 (0.32 to 0.62) | 0.40 (0.36 to 0.55) | 0.56 (0.34 to 0.72) | 0.45 |
| scene changes with only a weak link (background, colour, focus) | 0.21 (0.14 to 0.29) | 0.34 (0.21 to 0.43) | 0.24 (0.20 to 0.36) | 0.35 (0.12 to 0.44) | 0.26 (0.21 to 0.29) | 0.40 (0.31 to 0.49) | 0.42 (0.19 to 0.64) | 0.32 |
| scene changes with no link found | 0.00 (0.00 to 0.07) | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.11) | 0.00 (0.00 to 0.07) | 0.00 (0.00 to 0.12) | 0.04 (0.00 to 0.09) | 0.00 (0.00 to 0.02) | 0.05 |
| scene changes where an element stays on screen | 0.05 (0.00 to 0.09) | 0.12 (0.07 to 0.15) | 0.00 (0.00 to 0.18) | 0.08 (0.03 to 0.12) | 0.09 (0.02 to 0.13) | 0.07 (0.00 to 0.14) | 0.00 (0.00 to 0.07) | 0.14 |
| scene changes that keep the background colour | 0.70 (0.56 to 0.84) | 0.62 (0.25 to 0.73) | 0.67 (0.56 to 0.71) | 0.67 (0.48 to 0.95) | 0.87 (0.63 to 0.94) | 0.63 (0.51 to 0.71) | 0.49 (0.36 to 0.58) | 0.64 |
| scene changes where a colour carries | 0.28 (0.12 to 0.45) | 0.56 (0.41 to 0.72) | 0.50 (0.33 to 0.67) | 0.50 (0.30 to 0.70) | 0.16 (0.12 to 0.38) | 0.35 (0.24 to 0.48) | 0.70 (0.53 to 0.81) | 0.32 |
| jump of the focus point at a scene change (share of the frame) | 0.165 (0.139 to 0.225) | 0.128 (0.094 to 0.162) | 0.107 (0.092 to 0.153) | 0.123 (0.103 to 0.178) | 0.131 (0.120 to 0.171) | 0.159 (0.145 to 0.201) | 0.058 (0.046 to 0.098) | 0.156 |
| on-screen time per word (ms, lines held 400 ms or more) | 664 (560 to 960) | 829 (643 to 1214) | 1180 (980 to 1540) | 680 (620 to 1116) | 880 (708 to 1320) | 760 (567 to 1128) | 1622 (1216 to 1983) | 1142 |
| words on screen per second (same lines) | 2.86 (1.86 to 3.96) | 0.73 (0.34 to 1.77) | 0.64 (0.33 to 1.54) | 2.13 (1.50 to 3.59) | 1.22 (0.72 to 1.74) | 1.91 (1.38 to 2.71) | 4.89 (4.38 to 6.73) | 1.67 |
| share of time on a light theme | 0.91 (0.69 to 1.00) | 1.00 (0.89 to 1.00) | 0.24 (0.05 to 0.72) | 0.92 (0.86 to 1.00) | 1.00 (0.58 to 1.00) | 0.82 (0.35 to 0.86) | 0.38 (0.00 to 1.00) | 0.78 |
| share of the picture that is saturated colour | 0.197 (0.079 to 0.357) | 0.300 (0.104 to 0.465) | 0.409 (0.207 to 0.776) | 0.268 (0.088 to 0.515) | 0.198 (0.073 to 0.261) | 0.249 (0.220 to 0.305) | 0.320 (0.318 to 0.388) | 0.376 |
| share of the picture in the brand colour | 0.083 (0.027 to 0.207) | 0.095 (0.025 to 0.143) | 0.101 (0.054 to 0.309) | 0.107 (0.039 to 0.162) | 0.111 (0.029 to 0.178) | 0.131 (0.107 to 0.174) | 0.174 (0.062 to 0.198) | 0.142 |
| photo slots (faces) | 12 (2 to 23) | 3 (1 to 10) | 1 (0 to 6) | 17 (9 to 36) | 18 (16 to 28) | 2 (0 to 13) | 25 (20 to 35) | 6 |
| music tempo (bpm, sure grids only) | 115 (106 to 123) | 114 (99 to 120) | 136 (103 to 144) | 105 (94 to 115) | 122 (114 to 126) | 115 (104 to 139) | 126 | 129 |
| loudness (LUFS, YouTube copy) | -15.6 (-17.8 to -12.9) | -16.8 (-17.4 to -14.4) | -13.9 (-17.2 to -12.1) | -13.7 (-15.4 to -11.2) | -14.3 (-15.1 to -13.2) | -12.8 (-15.2 to -8.4) | -14.1 (-14.2 to -14.1) | -11.8 |
| voice above music (LU) | 8.8 (6.4 to 11.0) | 10.2 (7.7 to 13.6) | 9.9 (7.5 to 11.7) | 7.4 (2.6 to 9.5) | 9.1 (7.7 to 10.9) | -7.4 | 16.2 (13.1 to 21.7) | -1.1 |
| sound hits per minute | 57.0 (34.5 to 82.5) | 39.0 (17.8 to 77.5) | 34.0 (20.0 to 56.0) | 65.0 (47.0 to 80.5) | 63.0 (30.0 to 83.5) | 63.0 (28.2 to 75.2) | 54.0 (22.0 to 66.0) | 50.0 |
| sound minus picture (ms) | 9 (-11 to 35) | 14 (-10 to 42) | 28 (2 to 62) | -16 (-19 to 8) | 14 (-6 to 34) | -2 (-28 to 5) | 24 (6 to 31) | -4 |
| share of picture events with a sound | 0.31 (0.21 to 0.42) | 0.23 (0.08 to 0.41) | 0.23 (0.13 to 0.30) | 0.30 (0.20 to 0.43) | 0.25 (0.12 to 0.42) | 0.32 (0.15 to 0.40) | 0.20 (0.09 to 0.20) | 0.27 |
| cuts on the beat, above chance | -0.05 (-0.12 to 0.04) | 0.05 (-0.06 to 0.14) | -0.02 (-0.11 to 0.07) | 0.02 (-0.05 to 0.07) | -0.01 (-0.07 to 0.03) | -0.03 (-0.08 to 0.06) | 0.13 | 0.02 |
| share of videos with a voiceover | 0.93 | 1.00 | 0.69 | 0.82 | 0.91 | 0.20 | 1.00 | 1.00 |
| voice pace (words per second) | 2.79 (2.65 to 2.94) | 2.91 (2.50 to 3.08) | 2.81 (2.52 to 2.89) | 2.82 (2.66 to 2.97) | 2.79 (2.62 to 3.15) | 2.05 | 3.09 (3.02 to 3.27) | 2.79 |

## Per year (trend)

| measure | 2020 (n=8) | 2021 (n=18) | 2022 (n=20) | 2023 (n=41) | 2024 (n=36) | 2025 (n=37) | 2026 (n=44) | unknown (n=1) |
|---|---|---|---|---|---|---|---|---|
| length (s) | 55 (43 to 78) | 47 (31 to 59) | 65 (58 to 86) | 62 (48 to 66) | 65 (60 to 75) | 66 (60 to 85) | 68 (58 to 88) | 58 |
| shots per minute | 10.7 (8.5 to 15.4) | 21.6 (17.6 to 26.8) | 12.1 (9.4 to 19.9) | 14.8 (10.0 to 16.6) | 13.9 (10.8 to 16.6) | 15.9 (12.4 to 20.0) | 15.4 (12.8 to 19.9) | 29.9 |
| median shot length (s) | 4.43 (2.99 to 5.91) | 2.52 (2.15 to 3.64) | 3.21 (2.32 to 4.90) | 3.68 (3.04 to 5.06) | 3.66 (3.12 to 4.63) | 3.14 (2.62 to 4.16) | 3.27 (2.62 to 3.85) | 1.63 |
| picture events per second | 0.77 (0.66 to 0.82) | 1.02 (0.89 to 1.23) | 0.85 (0.69 to 0.92) | 0.81 (0.70 to 0.98) | 0.90 (0.80 to 1.00) | 0.92 (0.83 to 1.07) | 0.89 (0.80 to 1.00) | 1.77 |
| measured moves per second | 2.41 (1.69 to 2.72) | 2.95 (2.15 to 3.66) | 2.07 (1.53 to 2.94) | 1.97 (1.59 to 2.53) | 2.02 (1.70 to 2.43) | 2.28 (1.88 to 2.70) | 2.40 (1.90 to 2.97) | 2.85 |
| share of fully still frames (includes repeated frames) | 0.194 (0.156 to 0.249) | 0.179 (0.132 to 0.217) | 0.144 (0.130 to 0.177) | 0.136 (0.123 to 0.154) | 0.144 (0.133 to 0.159) | 0.141 (0.134 to 0.155) | 0.147 (0.131 to 0.161) | 0.135 |
| longest still stretch (s) | 3.50 (2.85 to 4.05) | 2.21 (1.62 to 3.10) | 3.28 (2.52 to 4.10) | 2.52 (2.00 to 3.20) | 2.96 (2.33 to 3.61) | 3.20 (2.40 to 3.96) | 2.54 (1.94 to 3.07) | 1.88 |
| entrance length (ms) | 576 (404 to 667) | 440 (334 to 580) | 600 (448 to 655) | 560 (440 to 700) | 630 (475 to 715) | 560 (480 to 740) | 560 (436 to 740) | 283 |
| exit length (ms) | 288 (261 to 574) | 334 (300 to 480) | 395 (291 to 460) | 560 (368 to 660) | 500 (400 to 687) | 508 (395 to 600) | 500 (383 to 680) | 433 |
| share of moves with overshoot > 3 % | 0.14 (0.14 to 0.20) | 0.15 (0.13 to 0.18) | 0.15 (0.12 to 0.17) | 0.16 (0.11 to 0.19) | 0.15 (0.11 to 0.17) | 0.14 (0.12 to 0.16) | 0.14 (0.11 to 0.17) | 0.18 |
| stagger gap (ms) | 254 (143 to 305) | 166 (129 to 246) | 130 (98 to 222) | 200 (140 to 260) | 200 (120 to 250) | 155 (120 to 200) | 170 (118 to 220) | 225 |
| stagger groups per minute | 7.8 (3.8 to 8.1) | 7.6 (3.4 to 9.0) | 6.1 (3.2 to 9.1) | 3.8 (2.7 to 7.3) | 5.1 (3.0 to 6.6) | 5.2 (3.0 to 7.7) | 5.7 (3.5 to 8.2) | 5.2 |
| whole-frame moves per minute (camera and transition moves) | 18.2 (15.7 to 21.2) | 20.7 (17.9 to 23.9) | 20.1 (17.4 to 23.5) | 22.2 (14.7 to 24.5) | 19.6 (16.5 to 21.5) | 24.0 (20.0 to 28.4) | 22.2 (15.7 to 25.8) | 31.9 |
| share of transitions that are plain hard cuts | 0.16 (0.08 to 0.22) | 0.14 (0.11 to 0.36) | 0.14 (0.11 to 0.22) | 0.09 (0.04 to 0.14) | 0.09 (0.04 to 0.13) | 0.14 (0.11 to 0.19) | 0.15 (0.07 to 0.23) | 0.18 |
| length of the other transitions (ms) | 1192 (1074 to 1347) | 914 (759 to 1190) | 1116 (1000 to 1218) | 1120 (980 to 1380) | 1130 (975 to 1385) | 1100 (880 to 1160) | 1020 (880 to 1200) | 683 |
| scene changes per minute | 11.7 (10.0 to 14.1) | 20.3 (15.8 to 23.5) | 12.2 (9.6 to 16.9) | 14.0 (10.5 to 16.0) | 13.1 (10.8 to 16.2) | 15.7 (12.1 to 18.4) | 15.3 (12.2 to 18.3) | 22.7 |
| scene changes that carry content (element stays, shape grows, match) | 0.14 (0.12 to 0.26) | 0.15 (0.10 to 0.23) | 0.15 (0.07 to 0.27) | 0.12 (0.10 to 0.18) | 0.07 (0.00 to 0.16) | 0.10 (0.05 to 0.15) | 0.07 (0.00 to 0.15) | 0.18 |
| scene changes linked by motion only | 0.43 (0.38 to 0.52) | 0.43 (0.34 to 0.67) | 0.50 (0.44 to 0.62) | 0.63 (0.56 to 0.75) | 0.71 (0.64 to 0.77) | 0.58 (0.46 to 0.67) | 0.57 (0.41 to 0.71) | 0.45 |
| scene changes with only a weak link (background, colour, focus) | 0.33 (0.25 to 0.46) | 0.30 (0.17 to 0.48) | 0.24 (0.17 to 0.33) | 0.20 (0.10 to 0.26) | 0.18 (0.08 to 0.26) | 0.26 (0.20 to 0.36) | 0.25 (0.17 to 0.35) | 0.32 |
| scene changes with no link found | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.05) | 0.00 (0.00 to 0.08) | 0.00 (0.00 to 0.06) | 0.00 (0.00 to 0.06) | 0.00 (0.00 to 0.05) | 0.06 (0.00 to 0.11) | 0.05 |
| scene changes where an element stays on screen | 0.12 (0.09 to 0.16) | 0.07 (0.00 to 0.12) | 0.11 (0.00 to 0.17) | 0.08 (0.00 to 0.15) | 0.00 (0.00 to 0.07) | 0.05 (0.00 to 0.10) | 0.00 (0.00 to 0.08) | 0.14 |
| scene changes that keep the background colour | 0.41 (0.26 to 0.61) | 0.66 (0.51 to 0.85) | 0.70 (0.62 to 0.76) | 0.67 (0.60 to 0.77) | 0.71 (0.62 to 0.79) | 0.69 (0.53 to 0.90) | 0.65 (0.46 to 0.86) | 0.64 |
| scene changes where a colour carries | 0.47 (0.25 to 0.64) | 0.50 (0.38 to 0.67) | 0.50 (0.26 to 0.63) | 0.33 (0.20 to 0.54) | 0.33 (0.09 to 0.54) | 0.32 (0.16 to 0.47) | 0.20 (0.10 to 0.42) | 0.32 |
| jump of the focus point at a scene change (share of the frame) | 0.098 (0.082 to 0.126) | 0.146 (0.115 to 0.173) | 0.155 (0.090 to 0.179) | 0.153 (0.115 to 0.201) | 0.186 (0.161 to 0.274) | 0.160 (0.140 to 0.194) | 0.148 (0.124 to 0.182) | 0.156 |
| on-screen time per word (ms, lines held 400 ms or more) | 1192 (651 to 1721) | 788 (659 to 996) | 708 (587 to 928) | 680 (560 to 1120) | 717 (597 to 1095) | 600 (500 to 880) | 910 (624 to 1286) | 1142 |
| words on screen per second (same lines) | 0.73 (0.40 to 2.51) | 2.01 (0.75 to 3.08) | 2.06 (0.94 to 2.79) | 1.80 (0.63 to 2.80) | 2.88 (1.79 to 3.61) | 2.52 (1.90 to 3.28) | 3.65 (1.63 to 6.78) | 1.67 |
| share of time on a light theme | 0.96 (0.92 to 1.00) | 1.00 (0.94 to 1.00) | 0.84 (0.71 to 0.94) | 0.87 (0.63 to 1.00) | 0.89 (0.70 to 1.00) | 0.91 (0.60 to 1.00) | 0.93 (0.64 to 1.00) | 0.78 |
| share of the picture that is saturated colour | 0.127 (0.074 to 0.280) | 0.307 (0.227 to 0.435) | 0.273 (0.162 to 0.542) | 0.255 (0.135 to 0.399) | 0.205 (0.090 to 0.382) | 0.194 (0.073 to 0.334) | 0.115 (0.058 to 0.326) | 0.376 |
| share of the picture in the brand colour | 0.029 (0.020 to 0.062) | 0.170 (0.110 to 0.261) | 0.127 (0.057 to 0.292) | 0.103 (0.045 to 0.209) | 0.093 (0.024 to 0.152) | 0.068 (0.021 to 0.182) | 0.049 (0.023 to 0.180) | 0.142 |
| photo slots (faces) | 5 (3 to 13) | 8 (2 to 16) | 6 (2 to 20) | 9 (2 to 23) | 9 (0 to 26) | 15 (4 to 23) | 14 (0 to 29) | 6 |
| music tempo (bpm, sure grids only) | 125 (113 to 136) | 118 (103 to 126) | 115 (102 to 122) | 114 (106 to 122) | 111 (106 to 120) | 110 (103 to 120) | 120 (110 to 136) | 129 |
| loudness (LUFS, YouTube copy) | -14.5 (-17.2 to -13.3) | -14.8 (-15.4 to -13.8) | -16.6 (-18.8 to -13.9) | -14.1 (-17.3 to -12.3) | -14.1 (-16.8 to -11.9) | -14.8 (-18.2 to -13.4) | -15.7 (-17.2 to -14.1) | -11.8 |
| voice above music (LU) | 11.4 (8.0 to 15.7) | 10.4 (7.7 to 12.0) | 10.6 (8.0 to 11.7) | 10.4 (8.4 to 12.6) | 8.6 (7.0 to 10.7) | 8.0 (5.6 to 9.6) | 7.1 (5.9 to 11.2) | -1.1 |
| sound hits per minute | 47.5 (29.0 to 56.0) | 56.0 (29.5 to 64.5) | 41.0 (19.8 to 80.2) | 63.0 (38.0 to 91.0) | 65.0 (24.8 to 81.8) | 63.0 (32.0 to 89.0) | 52.5 (32.8 to 70.5) | 50.0 |
| sound minus picture (ms) | 16 (-4 to 22) | 30 (-10 to 50) | 12 (-20 to 26) | 2 (-16 to 33) | 18 (-1 to 39) | 4 (-14 to 21) | 9 (-6 to 32) | -4 |
| share of picture events with a sound | 0.21 (0.16 to 0.27) | 0.24 (0.16 to 0.31) | 0.24 (0.09 to 0.42) | 0.35 (0.23 to 0.48) | 0.34 (0.18 to 0.45) | 0.32 (0.21 to 0.45) | 0.26 (0.18 to 0.35) | 0.27 |
| cuts on the beat, above chance | 0.05 (-0.09 to 0.10) | -0.03 (-0.10 to 0.05) | -0.03 (-0.08 to 0.08) | -0.05 (-0.13 to 0.06) | -0.05 (-0.11 to 0.03) | -0.03 (-0.12 to 0.04) | -0.01 (-0.07 to 0.07) | 0.02 |
| share of videos with a voiceover | 1.00 | 0.89 | 0.85 | 0.88 | 0.94 | 0.95 | 0.77 | 1.00 |
| voice pace (words per second) | 2.51 (2.09 to 2.76) | 3.04 (2.83 to 3.23) | 2.88 (2.73 to 3.05) | 2.83 (2.69 to 3.01) | 2.75 (2.61 to 2.95) | 2.73 (2.63 to 2.83) | 2.81 (2.67 to 2.95) | 2.79 |

### Transition types per year (share of all transitions; types are the analyzer's guess)

| year | morph / continuous change | cut on motion (moving before and after) | hard cut into motion | camera move | cut out of motion | hard cut | blur-out cut | whip-pan cut (motion carries across) |
|---|---|---|---|---|---|---|---|---|
| 2020 | 0.33 | 0.06 | 0.09 | 0.11 | 0.03 | 0.05 | 0.04 | 0.03 |
| 2021 | 0.27 | 0.11 | 0.12 | 0.05 | 0.03 | 0.18 | 0.06 | 0.05 |
| 2022 | 0.28 | 0.14 | 0.10 | 0.12 | 0.06 | 0.07 | 0.06 | 0.05 |
| 2023 | 0.27 | 0.20 | 0.09 | 0.12 | 0.05 | 0.07 | 0.05 | 0.06 |
| 2024 | 0.24 | 0.27 | 0.07 | 0.10 | 0.07 | 0.04 | 0.07 | 0.09 |
| 2025 | 0.24 | 0.27 | 0.11 | 0.07 | 0.11 | 0.06 | 0.05 | 0.03 |
| 2026 | 0.23 | 0.26 | 0.11 | 0.08 | 0.11 | 0.07 | 0.04 | 0.03 |
| unknown | 0.28 | 0.00 | 0.05 | 0.00 | 0.00 | 0.13 | 0.26 | 0.03 |

## Quality scores (from the written breakdowns, 1 to 5)

| video | motion | easing | transitions | design | type | colour | sound | script | pacing | polish |
|---|---|---|---|---|---|---|---|---|---|---|
| [Mikro Kapital](videos/2021-06-14_mikro-kapital_J5s0GQIaUjg/breakdown.md) | 4 | 4 | 4 | 4 | 3 | 4 | 3 | 3 | 5 | 4 |
| [Carbon Recall](videos/2023-02-17_carbon-recall_iHzwsbW_7S8/breakdown.md) | 4 | 4 | 5 | 5 | 3 | 5 | 4 | 4 | 4 | 4 |
| [Lexafide](videos/2025-09-02_lexafide_EVabkdENoLU/breakdown.md) | 5 | 5 | 4 | 5 | 4 | 4 | 3 | 4 | 4 | 5 |
| [Deeto](videos/2025-10-27_deeto_yfebAnjKuvs/breakdown.md) |  |  |  |  |  |  |  |  |  |  |
| [Opsima](videos/2025-11-10_opsima_HWupde5LgU4/breakdown.md) |  |  |  |  |  |  |  |  |  |  |
| [Shotbase launch video (HyperFrames)](videos/shotbase-launch-video-hyperframes/breakdown.md) |  |  |  |  |  |  |  |  |  |  |

## Reposts (counted once)

- Lucky Carrot for Zoom (2026-02-12) is the same picture as `2023-03-09_lucky-carrot-app-for-zoom_uEfQrlvc4qE` (hash distance 0.2 of 64 bits)

## Same brand, different videos or versions (each counted)

- Ucom 2020-06-03 (35 s); Ucom 2020-12-11 (31 s)
- Indexboard 2020-09-18 (132 s); Indexboard 2021-03-25 (176 s)
- Evocabank 2020-12-11 (45 s); Evocabank 2022-04-26 (28 s)
- Lucky Carrot 2020-12-11 (126 s); Lucky Carrot 2022-10-28 (96 s)
- Teleport 2021-04-12 (33 s); Teleport 2021-06-18 (45 s)
- Mobiclocks 2021-04-23 (46 s); Mobiclocks 2021-11-08 (39 s); Mobiclocks 2021-12-08 (43 s)
- Dowork.ai 2021-06-16 (50 s); Dowork.ai 2021-07-29 (61 s)
- Chargeflow 2021-07-27 (105 s); Chargeflow 2025-06-30 (65 s)
- Tailor Voucher 2021-08-23 (49 s); Tailor Voucher 2021-08-23 (40 s)
- Webiny 2022-11-03 (97 s); Webiny 2026-02-09 (94 s)
- Trumpet 2023-02-10 (66 s); Trumpet 2025-08-18 (85 s)
- Collato 2023-03-14 (56 s); Collato 2023-10-11 (52 s)
- BullionZ 2023-12-21 (62 s); BullionZ 2025-05-19 (85 s)
- Paytiko 2024-01-31 (61 s); Paytiko 2025-11-24 (68 s)
- Teamflect 2024-06-27 (98 s); Teamflect 2025-05-06 (86 s); Teamflect 2026-01-12 (58 s)
- ELM 2024-07-12 (98 s); ELM 2024-08-05 (75 s)
- Potloc 2024-08-22 (70 s); Potloc 2024-09-30 (57 s)
- Plivo 2024-09-06 (85 s); Plivo 2025-01-17 (80 s)
- Tabular Editor 3 2024-10-07 (78 s); Tabular Editor 3 2026-04-20 (15 s)
- KIBOSH 2025-04-29 (70 s); Kibosh 2026-04-16 (74 s)
- Freightos 2025-05-27 (66 s); Freightos 2025-07-07 (66 s); Freightos 2026-03-02 (68 s)
- 10Web.io 2025-06-02 (65 s); 10Web.io 2025-11-03 (53 s)
- Dexatel 2025-09-15 (22 s); Dexatel 2025-10-23 (28 s); Dexatel 2026-06-08 (28 s); Dexatel 2026-07-20 (27 s); Dexatel 2026-08-20 (32 s)
- Coachway 2026-01-19 (62 s); Coachway 2026-03-23 (33 s)

## Showreels and compilations (not in the numbers above)

- **Showreel 2023**: 26 of 50 shots matched to an analysed video (46% of its length): `2023-04-20_onyxia_A-FaN9RhERM` x3, `2023-04-26_pollfish_J9oabzDYjW4` x2, `2023-02-10_trumpet_MYtj0RZrZ9o` x2, `2022-11-04_fibocom_u3tIrwCSzao` x2, `2022-02-17_bardeen-ai_YeeVUVl93Eg` x2, `2021-06-16_dowork-ai_33StNvB2aZs` x2, `2023-03-14_collato_7KOLG7H9ciE` x1, `2022-11-07_sard_TOcNeUeH9dU` x1, `2023-02-17_carbon-recall_iHzwsbW_7S8` x1, `2022-07-19_tagbox_0T7JnTWQcjs` x1, `2023-03-23_miingl_itX5jBttK48` x1, `2022-04-07_easywallet-part-1_0ExTN4RDIDo` x1
- **Burnwe - Video Marketing Agency**: 35 of 53 shots matched to an analysed video (56% of its length): `2024-08-22_potloc_FNPRR0i4Mss` x4, `2024-12-19_better-match_UFGZC7ySGBM` x3, `2024-11-21_elev8-matrix_jmbqoC5JLmE` x2, `2024-03-21_sportvibez_tJjLptcCV5U` x2, `2024-09-12_limelight_lhG6p7xtkPE` x2, `2024-05-30_pollfish-ai-survey-product_GDvaEc9LfSc` x1, `2024-01-08_harmony_Qn65NeC_AtM` x1, `2024-01-25_artisan_I0hzsdTsMQ0` x1, `2024-06-27_teamflect_bI5TAtstk6g` x1, `2023-11-30_blend_H9hxJiaCjNY` x1, `2024-09-30_potloc_5cvrfNIncTg` x1, `2024-05-02_synatic-datafix_pOVc2nOAfqo` x1
- **Every AI Company Must-Have in 2026**: 46 of 141 shots matched to an analysed video (28% of its length): `2025-08-25_akirolabs_DLmQTfQGIxk` x10, `2025-07-28_mycover-hero_tkMtUKo2-Ok` x10, `2025-05-12_pando_aZY1BUrlbYg` x6, `2025-04-07_machina-sports_l5QqqTsyQYs` x6, `2023-08-08_goodcar_foCUsMFv-3A` x2, `2025-09-22_yepai_Omjxet3hhl0` x2, `2025-06-02_10web-io_w7xK4_1ZfiA` x2, `2025-07-21_traxqm_2BcXRLYacWE` x2, `2025-04-01_marvin-ai_1L8wQqHK_u0` x1, `2024-12-05_classwizard_Pu1s77Hh-aw` x1, `2022-11-04_fibocom_u3tIrwCSzao` x1, `2025-10-16_salestarget-ai-ai-copilot_1KUbk3v4HNM` x1
- **7 Best SaaS Explainer Videos for Retail & Logistics Platforms in 2026**: 21 of 50 shots matched to an analysed video (17% of its length): `2024-12-12_certainty_SgH4_2MnyHA` x7, `2025-05-12_pando_aZY1BUrlbYg` x7, `2026-08-07_onebeat_3FJP6zwGbus` x2, `2025-10-16_salestarget-ai-ai-copilot_1KUbk3v4HNM` x2, `2025-01-23_carriyo_OyATheIfI2M` x1, `2026-08-20_dexatel_XEYReYa2IBQ` x1, `2024-05-09_socialtrait_cfGoDnX4JC4` x1
- **10 Best SaaS Explainer Videos for Fintech Platforms in 2026**: 28 of 77 shots matched to an analysed video (29% of its length): `2023-12-21_bullionz_nPgcBOLUHHo` x5, `2025-12-15_conversbank_VwxpmC4zhqo` x5, `2024-12-05_classwizard_Pu1s77Hh-aw` x4, `2025-11-17_version-1_ytKn7x7qwBc` x3, `2026-05-11_version-2_SA7crEfmNw0` x3, `2025-11-24_paytiko_HxTV2S7xa1M` x3, `2025-10-16_salestarget-ai-ai-copilot_1KUbk3v4HNM` x2, `2025-09-22_yepai_Omjxet3hhl0` x1, `2021-11-08_mutable_xWyuNBQbrg0` x1, `2023-12-15_manot_ImLoeBSYk6w` x1
- **13 Best SaaS Explainer Video Examples 2026**: 40 of 139 shots matched to an analysed video (18% of its length): `2025-05-12_pando_aZY1BUrlbYg` x6, `2025-11-03_10web-io___0wj3bDeXo` x5, `2026-08-10_coldtea_uTbgFqFA9GU` x4, `2026-07-06_foyr_hjPal2l3SbA` x3, `2025-06-30_chargeflow_fKNxpLhtGg8` x3, `2024-08-22_potloc_FNPRR0i4Mss` x3, `2024-05-09_socialtrait_cfGoDnX4JC4` x2, `2026-06-01_avaturn_B9dlBPlZBHg` x2, `2025-09-22_yepai_Omjxet3hhl0` x1, `2025-02-06_ramp_TaFObXdED08` x1, `2024-03-21_sportvibez_tJjLptcCV5U` x1, `2024-09-06_plivo_BMwRcf0AoTQ` x1

