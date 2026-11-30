# Benchmark results

Recorded trials: 625 / 625 planned. Pending: 0.

Each trial runs until it finds a verified solution or reaches both checkpoints.
Time-based success, TTS and PAR-2 use the 300 s checkpoint; solutions published later do not count for it.
The work checkpoint counts moves per walk or LNS repairs. Its success rate is based on observed work outcomes.
Censored work outcomes are reported separately. Independent validation is timed separately.

No statistical significance claim; seeds are repeated measurements within each target.

Every valid trial is clean, interference (foreign CPU load on its assigned cores or a
foreign GPU compute process) or unknown (window too short, sampler failure, unmatched PIDs).
All are still counted below; re-run interference and unknown trials into a new --out and
compare before reporting. Throughput outliers (moves/s below the group median) are listed
for information only: early success and D-core pauses lower a run's average too.

| suite | target | method | solved / planned | median TTS (s) | interference | unknown | unavailable | errors | pending | PAR-2 (s) | work solved / observed | work censored |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| old233_d8_d10 | old233_26_8_12 | dcore | 3/5 | 12.968 | 4 | 1 | 0 | 0 | 0 | 244.675 | 3/5 | 0 |
| old233_d8_d10 | old233_26_8_12 | gpu_tabu | 5/5 | 12.890 | 4 | 1 | 0 | 0 | 0 | 46.510 | 3/5 | 0 |
| old233_d8_d10 | old233_26_8_12 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_26_8_12 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_26_8_12 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_27_8_10 | dcore | 5/5 | 0.318 | 0 | 5 | 0 | 0 | 0 | 0.315 | 5/5 | 0 |
| old233_d8_d10 | old233_27_8_10 | gpu_tabu | 5/5 | 0.316 | 0 | 5 | 0 | 0 | 0 | 0.314 | 5/5 | 0 |
| old233_d8_d10 | old233_27_8_10 | lns | 5/5 | 2.569 | 5 | 0 | 0 | 0 | 0 | 2.567 | 5/5 | 0 |
| old233_d8_d10 | old233_27_8_10 | pt | 5/5 | 0.184 | 0 | 5 | 0 | 0 | 0 | 0.185 | 5/5 | 0 |
| old233_d8_d10 | old233_27_8_10 | pt_dcore | 5/5 | 0.187 | 0 | 5 | 0 | 0 | 0 | 0.186 | 5/5 | 0 |
| old233_d8_d10 | old233_27_8_11 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_27_8_11 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_27_8_11 | lns | 5/5 | 17.339 | 5 | 0 | 0 | 0 | 0 | 26.043 | 0/5 | 0 |
| old233_d8_d10 | old233_27_8_11 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_27_8_11 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_27_8_12 | dcore | 2/5 | > 300 | 3 | 2 | 0 | 0 | 0 | 360.147 | 2/5 | 0 |
| old233_d8_d10 | old233_27_8_12 | gpu_tabu | 5/5 | 8.223 | 3 | 2 | 0 | 0 | 0 | 8.935 | 2/5 | 0 |
| old233_d8_d10 | old233_27_8_12 | lns | 3/5 | 229.163 | 5 | 0 | 0 | 0 | 0 | 318.090 | 0/5 | 0 |
| old233_d8_d10 | old233_27_8_12 | pt | 3/5 | 7.094 | 5 | 0 | 0 | 0 | 0 | 242.069 | 2/5 | 0 |
| old233_d8_d10 | old233_27_8_12 | pt_dcore | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 360.507 | 2/5 | 0 |
| old233_d8_d10 | old233_28_8_10 | dcore | 5/5 | 0.276 | 0 | 5 | 0 | 0 | 0 | 0.275 | 5/5 | 0 |
| old233_d8_d10 | old233_28_8_10 | gpu_tabu | 5/5 | 0.276 | 0 | 5 | 0 | 0 | 0 | 0.276 | 5/5 | 0 |
| old233_d8_d10 | old233_28_8_10 | lns | 5/5 | 3.976 | 5 | 0 | 0 | 0 | 0 | 4.071 | 5/5 | 0 |
| old233_d8_d10 | old233_28_8_10 | pt | 5/5 | 0.201 | 0 | 5 | 0 | 0 | 0 | 0.201 | 5/5 | 0 |
| old233_d8_d10 | old233_28_8_10 | pt_dcore | 5/5 | 0.198 | 0 | 5 | 0 | 0 | 0 | 0.200 | 5/5 | 0 |
| old233_d8_d10 | old233_28_8_14 | dcore | 3/5 | 54.724 | 5 | 0 | 0 | 0 | 0 | 264.802 | 0/5 | 0 |
| old233_d8_d10 | old233_28_8_14 | gpu_tabu | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 437.855 | 0/5 | 0 |
| old233_d8_d10 | old233_28_8_14 | lns | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 424.733 | 0/5 | 0 |
| old233_d8_d10 | old233_28_8_14 | pt | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 537.853 | 0/5 | 0 |
| old233_d8_d10 | old233_28_8_14 | pt_dcore | 3/5 | 26.732 | 5 | 0 | 0 | 0 | 0 | 252.101 | 1/5 | 0 |
| old233_d8_d10 | old233_29_8_6 | dcore | 5/5 | 0.180 | 0 | 5 | 0 | 0 | 0 | 0.179 | 5/5 | 0 |
| old233_d8_d10 | old233_29_8_6 | gpu_tabu | 5/5 | 0.184 | 0 | 5 | 0 | 0 | 0 | 0.182 | 5/5 | 0 |
| old233_d8_d10 | old233_29_8_6 | lns | 5/5 | 0.245 | 0 | 5 | 0 | 0 | 0 | 0.246 | 5/5 | 0 |
| old233_d8_d10 | old233_29_8_6 | pt | 5/5 | 0.123 | 0 | 5 | 0 | 0 | 0 | 0.122 | 5/5 | 0 |
| old233_d8_d10 | old233_29_8_6 | pt_dcore | 5/5 | 0.125 | 0 | 5 | 0 | 0 | 0 | 0.124 | 5/5 | 0 |
| old233_d8_d10 | old233_30_8_7 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_30_8_7 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_30_8_7 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_30_8_7 | pt | 5/5 | 52.486 | 5 | 0 | 0 | 0 | 0 | 52.337 | 0/5 | 0 |
| old233_d8_d10 | old233_30_8_7 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_31_8_7 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_31_8_7 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_31_8_7 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_31_8_7 | pt | 5/5 | 167.834 | 5 | 0 | 0 | 0 | 0 | 131.544 | 0/5 | 0 |
| old233_d8_d10 | old233_31_8_7 | pt_dcore | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 521.664 | 0/5 | 0 |
| old233_d8_d10 | old233_32_10_9 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_32_10_9 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_32_10_9 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_32_10_9 | pt | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 396.055 | 0/5 | 0 |
| old233_d8_d10 | old233_32_10_9 | pt_dcore | 3/5 | 73.731 | 5 | 0 | 0 | 0 | 0 | 265.466 | 0/5 | 0 |
| old233_d8_d10 | old233_35_8_8 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_35_8_8 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_35_8_8 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_35_8_8 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_35_8_8 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_39_8_5 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_39_8_5 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_39_8_5 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_39_8_5 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_39_8_5 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_42_8_8 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_42_8_8 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_42_8_8 | lns | 5/5 | 36.737 | 5 | 0 | 0 | 0 | 0 | 24.103 | 4/5 | 0 |
| old233_d8_d10 | old233_42_8_8 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_42_8_8 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_43_8_8 | dcore | 5/5 | 0.496 | 0 | 5 | 0 | 0 | 0 | 0.563 | 5/5 | 0 |
| old233_d8_d10 | old233_43_8_8 | gpu_tabu | 5/5 | 0.495 | 0 | 5 | 0 | 0 | 0 | 0.562 | 5/5 | 0 |
| old233_d8_d10 | old233_43_8_8 | lns | 5/5 | 11.010 | 5 | 0 | 0 | 0 | 0 | 18.044 | 5/5 | 0 |
| old233_d8_d10 | old233_43_8_8 | pt | 5/5 | 0.889 | 2 | 3 | 0 | 0 | 0 | 3.091 | 4/5 | 0 |
| old233_d8_d10 | old233_43_8_8 | pt_dcore | 5/5 | 0.892 | 2 | 3 | 0 | 0 | 0 | 7.573 | 4/5 | 0 |
| old233_d8_d10 | old233_44_10_6 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_44_10_6 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_44_10_6 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_44_10_6 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_44_10_6 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_44_8_8 | dcore | 4/5 | 7.032 | 3 | 2 | 0 | 0 | 0 | 123.396 | 4/5 | 0 |
| old233_d8_d10 | old233_44_8_8 | gpu_tabu | 5/5 | 6.024 | 3 | 2 | 0 | 0 | 0 | 11.851 | 4/5 | 0 |
| old233_d8_d10 | old233_44_8_8 | lns | 5/5 | 54.913 | 5 | 0 | 0 | 0 | 0 | 50.545 | 5/5 | 0 |
| old233_d8_d10 | old233_44_8_8 | pt | 3/5 | 40.947 | 5 | 0 | 0 | 0 | 0 | 255.642 | 0/5 | 0 |
| old233_d8_d10 | old233_44_8_8 | pt_dcore | 5/5 | 55.529 | 5 | 0 | 0 | 0 | 0 | 56.410 | 0/5 | 0 |
| old233_d8_d10 | old233_45_8_7 | dcore | 5/5 | 0.213 | 1 | 4 | 0 | 0 | 0 | 0.213 | 5/5 | 0 |
| old233_d8_d10 | old233_45_8_7 | gpu_tabu | 5/5 | 0.213 | 0 | 5 | 0 | 0 | 0 | 0.213 | 5/5 | 0 |
| old233_d8_d10 | old233_45_8_7 | lns | 5/5 | 0.734 | 2 | 3 | 0 | 0 | 0 | 1.142 | 5/5 | 0 |
| old233_d8_d10 | old233_45_8_7 | pt | 5/5 | 0.145 | 1 | 4 | 0 | 0 | 0 | 0.148 | 5/5 | 0 |
| old233_d8_d10 | old233_45_8_7 | pt_dcore | 5/5 | 0.144 | 0 | 5 | 0 | 0 | 0 | 0.178 | 5/5 | 0 |
| old233_d8_d10 | old233_48_8_8 | dcore | 5/5 | 1.839 | 5 | 0 | 0 | 0 | 0 | 1.702 | 5/5 | 0 |
| old233_d8_d10 | old233_48_8_8 | gpu_tabu | 5/5 | 1.147 | 5 | 0 | 0 | 0 | 0 | 1.418 | 5/5 | 0 |
| old233_d8_d10 | old233_48_8_8 | lns | 5/5 | 192.364 | 5 | 0 | 0 | 0 | 0 | 187.992 | 1/5 | 0 |
| old233_d8_d10 | old233_48_8_8 | pt | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 494.092 | 0/5 | 0 |
| old233_d8_d10 | old233_48_8_8 | pt_dcore | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 423.576 | 0/5 | 0 |
| old233_d8_d10 | old233_52_10_7 | dcore | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 369.511 | 0/5 | 0 |
| old233_d8_d10 | old233_52_10_7 | gpu_tabu | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 414.345 | 0/5 | 0 |
| old233_d8_d10 | old233_52_10_7 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_52_10_7 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_52_10_7 | pt_dcore | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 484.950 | 0/5 | 0 |
| old233_d8_d10 | old233_52_8_7 | dcore | 5/5 | 0.303 | 0 | 5 | 0 | 0 | 0 | 0.309 | 5/5 | 0 |
| old233_d8_d10 | old233_52_8_7 | gpu_tabu | 5/5 | 0.329 | 0 | 5 | 0 | 0 | 0 | 0.379 | 5/5 | 0 |
| old233_d8_d10 | old233_52_8_7 | lns | 5/5 | 80.435 | 5 | 0 | 0 | 0 | 0 | 60.566 | 1/5 | 0 |
| old233_d8_d10 | old233_52_8_7 | pt | 4/5 | 1.820 | 3 | 2 | 0 | 0 | 0 | 121.225 | 3/5 | 0 |
| old233_d8_d10 | old233_52_8_7 | pt_dcore | 5/5 | 2.352 | 3 | 2 | 0 | 0 | 0 | 19.485 | 3/5 | 0 |
| old233_d8_d10 | old233_54_8_7 | dcore | 5/5 | 0.324 | 0 | 5 | 0 | 0 | 0 | 0.323 | 5/5 | 0 |
| old233_d8_d10 | old233_54_8_7 | gpu_tabu | 5/5 | 0.322 | 1 | 4 | 0 | 0 | 0 | 0.323 | 5/5 | 0 |
| old233_d8_d10 | old233_54_8_7 | lns | 5/5 | 5.177 | 5 | 0 | 0 | 0 | 0 | 5.164 | 5/5 | 0 |
| old233_d8_d10 | old233_54_8_7 | pt | 5/5 | 1.309 | 3 | 2 | 0 | 0 | 0 | 1.539 | 4/5 | 0 |
| old233_d8_d10 | old233_54_8_7 | pt_dcore | 5/5 | 1.657 | 4 | 1 | 0 | 0 | 0 | 15.129 | 4/5 | 0 |
| old233_d8_d10 | old233_55_8_7 | dcore | 5/5 | 0.648 | 0 | 5 | 0 | 0 | 0 | 0.644 | 5/5 | 0 |
| old233_d8_d10 | old233_55_8_7 | gpu_tabu | 5/5 | 0.653 | 0 | 5 | 0 | 0 | 0 | 0.650 | 5/5 | 0 |
| old233_d8_d10 | old233_55_8_7 | lns | 5/5 | 45.264 | 5 | 0 | 0 | 0 | 0 | 43.631 | 5/5 | 0 |
| old233_d8_d10 | old233_55_8_7 | pt | 5/5 | 0.604 | 0 | 5 | 0 | 0 | 0 | 0.512 | 5/5 | 0 |
| old233_d8_d10 | old233_55_8_7 | pt_dcore | 5/5 | 0.558 | 0 | 5 | 0 | 0 | 0 | 0.524 | 5/5 | 0 |
| old233_d8_d10 | old233_59_10_6 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_59_10_6 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_59_10_6 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_59_10_6 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_59_10_6 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_64_10_8 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_64_10_8 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_64_10_8 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_64_10_8 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_64_10_8 | pt_dcore | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 519.774 | 0/5 | 0 |
| old233_d8_d10 | old233_64_8_7 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_64_8_7 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_64_8_7 | lns | 3/5 | 230.222 | 5 | 0 | 0 | 0 | 0 | 349.690 | 0/5 | 0 |
| old233_d8_d10 | old233_64_8_7 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_64_8_7 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |

## Trials to review

| target | seed | method | status | monitor | reasons |
|---|---:|---|---|---|---|
| old233_26_8_12 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4063725, 4067143] |
| old233_26_8_12 | 1 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4053079, 4056494] |
| old233_26_8_12 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [4059824, 4063266, 4063725] |
| old233_26_8_12 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [4067143, 4070567] |
| old233_26_8_12 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4056494, 4059824] |
| old233_26_8_12 | 2 | dcore | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [4073898] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 9.02e+06 < 0.9 x group median 1.22e+07 |
| old233_26_8_12 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.31s < 1s; compute PID [4077325] does not match solver PIDs (PID namespace?) |
| old233_26_8_12 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [4070567, 4073898] |
| old233_26_8_12 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [4077325, 4078018, 4078887] |
| old233_26_8_12 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4073898, 4077325] |
| old233_26_8_12 | 3 | dcore | SUCCESS | interference | foreign GPU process(es) [4082250] |
| old233_26_8_12 | 3 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4078887] |
| old233_26_8_12 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [4085678, 4089095] |
| old233_26_8_12 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [4082250, 4085678]; throughput outlier (info): moves/s 4.47e+07 < 0.9 x group median 5.82e+07 |
| old233_26_8_12 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4078887, 4082250]; throughput outlier (info): moves/s 4.18e+07 < 0.9 x group median 4.91e+07 |
| old233_26_8_12 | 4 | dcore | SUCCESS | interference | foreign GPU process(es) [4095314] |
| old233_26_8_12 | 4 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4095314] |
| old233_26_8_12 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [4095314, 4098760, 4098888, 4099045] |
| old233_26_8_12 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [4089095, 4092417, 4092825, 4093035, 4093053, 4093193, 4093346, 4093431, 4093470, 4094063, 4094238, 4094272, 4094456, 4094498, 4094563, 4094669, 4094929, 4094981, 4095006, 4095044, 4095060, 4095314] |
| old233_26_8_12 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4099045, 4099569, 4100185] |
| old233_26_8_12 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4107209, 4110550, 4110674, 4110842, 4111015]; throughput outlier (info): moves/s 3.54e+06 < 0.9 x group median 1.22e+07 |
| old233_26_8_12 | 5 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4100185, 4103591] |
| old233_26_8_12 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [4103733, 4103784] |
| old233_26_8_12 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [4103784, 4107209]; throughput outlier (info): moves/s 4.61e+07 < 0.9 x group median 5.82e+07 |
| old233_26_8_12 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4111015, 4114323, 4115018, 4115128, 4116313, 4117001, 4117118] |
| old233_27_8_10 | 1 | dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_27_8_10 | 1 | pt | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 1 | pt_dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 2 | dcore | SUCCESS | unknown | CPU window 0.39s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_27_8_10 | 2 | pt | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 2 | pt_dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 3 | dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.36s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_27_8_10 | 3 | pt | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 3 | pt_dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 4 | dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_27_8_10 | 4 | pt | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 4 | pt_dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 5 | dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_27_8_10 | 5 | pt | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_10 | 5 | pt_dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_27_8_11 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3992226, 3995633, 3995799, 3995927] |
| old233_27_8_11 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3995927, 3999360] |
| old233_27_8_11 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3992226] |
| old233_27_8_11 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [3984699, 3988582, 3988775]; throughput outlier (info): moves/s 5.66e+07 < 0.9 x group median 1.02e+08 |
| old233_27_8_11 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3988775, 3992226] |
| old233_27_8_11 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4002697, 4005099, 4005404] |
| old233_27_8_11 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4008894, 4012233, 4012324] |
| old233_27_8_11 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3999360] |
| old233_27_8_11 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3999360, 4002697] |
| old233_27_8_11 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4005404, 4008894] |
| old233_27_8_11 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4012324, 4015742] |
| old233_27_8_11 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4022603, 4026022] |
| old233_27_8_11 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [4019156] |
| old233_27_8_11 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [4019156, 4022484, 4022603] |
| old233_27_8_11 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4015742, 4019156]; throughput outlier (info): moves/s 6.28e+07 < 0.9 x group median 7e+07 |
| old233_27_8_11 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4032910, 4036329]; throughput outlier (info): moves/s 1.5e+07 < 0.9 x group median 1.89e+07 |
| old233_27_8_11 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4029468, 4032910] |
| old233_27_8_11 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [4026022] |
| old233_27_8_11 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [4026022, 4029468] |
| old233_27_8_11 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4036329, 4039760, 4040798] |
| old233_27_8_11 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4049254, 4052625] |
| old233_27_8_11 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4042445, 4045771] |
| old233_27_8_11 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [4045771, 4049254] |
| old233_27_8_11 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [4040798, 4042445]; throughput outlier (info): moves/s 5.24e+07 < 0.9 x group median 1.02e+08 |
| old233_27_8_11 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4052625, 4053079]; throughput outlier (info): moves/s 5.25e+07 < 0.9 x group median 7e+07 |
| old233_27_8_12 | 1 | dcore | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [385901] does not match solver PIDs (PID namespace?) |
| old233_27_8_12 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [396713] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 9.26e+06 < 0.9 x group median 1.39e+07 |
| old233_27_8_12 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [385901] |
| old233_27_8_12 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [385901] |
| old233_27_8_12 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [385901, 396713] |
| old233_27_8_12 | 2 | dcore | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [400172] does not match solver PIDs (PID namespace?) |
| old233_27_8_12 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [400172] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 9.32e+06 < 0.9 x group median 1.39e+07 |
| old233_27_8_12 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [400172, 403480] |
| old233_27_8_12 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [403480, 406896] |
| old233_27_8_12 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [396713, 400172]; throughput outlier (info): moves/s 3.64e+06 < 0.9 x group median 1.23e+07 |
| old233_27_8_12 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [406896, 410308]; throughput outlier (info): moves/s 2.83e+06 < 0.9 x group median 3.9e+06 |
| old233_27_8_12 | 3 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [410308] |
| old233_27_8_12 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [410308, 413697] |
| old233_27_8_12 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [410308] |
| old233_27_8_12 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [410308] |
| old233_27_8_12 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [417142, 420451]; throughput outlier (info): moves/s 2.82e+06 < 0.9 x group median 3.9e+06 |
| old233_27_8_12 | 4 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [420451] |
| old233_27_8_12 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [413697, 417142] |
| old233_27_8_12 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [413697]; throughput outlier (info): moves/s 3.8e+07 < 0.9 x group median 4.26e+07 |
| old233_27_8_12 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [420451] |
| old233_27_8_12 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [425995, 429459] |
| old233_27_8_12 | 5 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [429459] |
| old233_27_8_12 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [420451, 421803] |
| old233_27_8_12 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [429459] |
| old233_27_8_12 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [421803, 425115, 425995]; throughput outlier (info): moves/s 2.86e+06 < 0.9 x group median 1.23e+07 |
| old233_28_8_10 | 1 | dcore | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_28_8_10 | 1 | pt | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 1 | pt_dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 2 | dcore | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_28_8_10 | 2 | pt | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 2 | pt_dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 3 | dcore | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_28_8_10 | 3 | pt | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 3 | pt_dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 4 | dcore | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_28_8_10 | 4 | pt | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 4 | pt_dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 5 | dcore | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_28_8_10 | 5 | pt | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_10 | 5 | pt_dcore | SUCCESS | unknown | CPU window 0.25s < 1s; compute PID [3984699] does not match solver PIDs (PID namespace?) |
| old233_28_8_14 | 1 | dcore | SUCCESS | interference | foreign GPU process(es) [4117118] |
| old233_28_8_14 | 1 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4117118, 4120572]; throughput outlier (info): moves/s 8.37e+06 < 0.9 x group median 9.85e+06 |
| old233_28_8_14 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [4120572, 4120779, 4121013, 4121515, 4121626, 4121753, 4121924, 4122005, 4122344, 4122464, 4122555, 4122735, 4122826, 4123078, 4123301, 4123487, 4123599, 4123649, 4123867, 4124190, 4124361, 4124375, 4124423, 4124473] |
| old233_28_8_14 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [4124491, 4124534, 4124550, 4124587, 4124617, 4124857, 4124889, 4125118] |
| old233_28_8_14 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4117118] |
| old233_28_8_14 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4128538, 4131921]; throughput outlier (info): moves/s 3.98e+06 < 0.9 x group median 6.74e+06 |
| old233_28_8_14 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4125118, 4128538] |
| old233_28_8_14 | 2 | lns | NOT_FOUND | interference | foreign CPU load 18% on SMT siblings [1] of assigned cores; foreign GPU process(es) [4131921, 4135366] |
| old233_28_8_14 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [4135366, 4138784] |
| old233_28_8_14 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4138784, 4142151]; throughput outlier (info): moves/s 4.17e+06 < 0.9 x group median 1.01e+07 |
| old233_28_8_14 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4145521, 4148920]; throughput outlier (info): moves/s 2.64e+06 < 0.9 x group median 6.74e+06 |
| old233_28_8_14 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4148920, 4152250]; throughput outlier (info): moves/s 8.46e+06 < 0.9 x group median 9.85e+06 |
| old233_28_8_14 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [4152250, 4155681] |
| old233_28_8_14 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [4142151, 4145521] |
| old233_28_8_14 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4148920] |
| old233_28_8_14 | 4 | dcore | SUCCESS | interference | foreign GPU process(es) [4162421, 4165839] |
| old233_28_8_14 | 4 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4165839] |
| old233_28_8_14 | 4 | lns | SUCCESS | interference | foreign CPU load 16% on SMT siblings [1] of assigned cores; foreign GPU process(es) [4165839, 4169221] |
| old233_28_8_14 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [4159085, 4162421] |
| old233_28_8_14 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4155681, 4159085]; throughput outlier (info): moves/s 3.22e+06 < 0.9 x group median 1.01e+07 |
| old233_28_8_14 | 5 | dcore | SUCCESS | interference | foreign GPU process(es) [4172594] |
| old233_28_8_14 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4172594, 4176028] |
| old233_28_8_14 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [4172594] |
| old233_28_8_14 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [4169221, 4172594] |
| old233_28_8_14 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4169221] |
| old233_29_8_6 | 1 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.23s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 1 | lns | SUCCESS | unknown | CPU window 0.30s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 1 | pt | SUCCESS | unknown | CPU window 0.16s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 1 | pt_dcore | SUCCESS | unknown | CPU window 0.16s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 2 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 2 | lns | SUCCESS | unknown | CPU window 0.30s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 2 | pt | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 2 | pt_dcore | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 3 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 3 | lns | SUCCESS | unknown | CPU window 0.30s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 3 | pt | SUCCESS | unknown | CPU window 0.16s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 3 | pt_dcore | SUCCESS | unknown | CPU window 0.16s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 4 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 4 | lns | SUCCESS | unknown | CPU window 0.30s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 4 | pt | SUCCESS | unknown | CPU window 0.16s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 4 | pt_dcore | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 5 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 5 | lns | SUCCESS | unknown | CPU window 0.28s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 5 | pt | SUCCESS | unknown | CPU window 0.16s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_29_8_6 | 5 | pt_dcore | SUCCESS | unknown | CPU window 0.16s < 1s; compute PID [3590815] does not match solver PIDs (PID namespace?) |
| old233_30_8_7 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3594466, 3597823] |
| old233_30_8_7 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3590815, 3594466] |
| old233_30_8_7 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [3601238, 3604574] |
| old233_30_8_7 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [3604574] |
| old233_30_8_7 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3597823, 3601238] |
| old233_30_8_7 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3604574, 3608061] |
| old233_30_8_7 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3611555, 3614956] |
| old233_30_8_7 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [3614956, 3618320] |
| old233_30_8_7 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [3614956] |
| old233_30_8_7 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3608061, 3611555] |
| old233_30_8_7 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3625020, 3628489, 3629069, 3629171, 3629219, 3629254]; throughput outlier (info): moves/s 3.34e+07 < 0.9 x group median 5.1e+07 |
| old233_30_8_7 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3629254, 3630681, 3630716, 3630736, 3630758, 3631529, 3631572, 3632139, 3632233, 3633186, 3633214, 3633243, 3633275, 3633314] |
| old233_30_8_7 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [3621717, 3625020] |
| old233_30_8_7 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [3629254] |
| old233_30_8_7 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3618320, 3621717] |
| old233_30_8_7 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3644488, 3647924] |
| old233_30_8_7 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3634321, 3637751]; throughput outlier (info): moves/s 2.59e+07 < 0.9 x group median 2.95e+07 |
| old233_30_8_7 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [3633314, 3634321] |
| old233_30_8_7 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [3641072, 3644488] |
| old233_30_8_7 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3637751, 3641072]; throughput outlier (info): moves/s 3.76e+06 < 0.9 x group median 5.99e+06 |
| old233_30_8_7 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3651305, 3654707]; throughput outlier (info): moves/s 2.59e+07 < 0.9 x group median 5.1e+07 |
| old233_30_8_7 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3647924, 3651305]; throughput outlier (info): moves/s 2.61e+07 < 0.9 x group median 2.95e+07 |
| old233_30_8_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [3658022, 3661455] |
| old233_30_8_7 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [3654707]; throughput outlier (info): moves/s 2.54e+08 < 0.9 x group median 5.72e+08 |
| old233_30_8_7 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3654707, 3658022] |
| old233_31_8_7 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3675038, 3678422] |
| old233_31_8_7 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3671644, 3675038] |
| old233_31_8_7 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [3664840, 3668215] |
| old233_31_8_7 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [3661455, 3664840] |
| old233_31_8_7 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3668215, 3671644]; throughput outlier (info): moves/s 3.58e+06 < 0.9 x group median 4.09e+06 |
| old233_31_8_7 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3678422, 3681856]; throughput outlier (info): moves/s 2.4e+07 < 0.9 x group median 3.25e+07 |
| old233_31_8_7 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3681856, 3685240] |
| old233_31_8_7 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [3685240, 3688579] |
| old233_31_8_7 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [3688579] |
| old233_31_8_7 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3688579] |
| old233_31_8_7 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3695475, 3698815]; throughput outlier (info): moves/s 2.52e+07 < 0.9 x group median 3.25e+07 |
| old233_31_8_7 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3702233, 3705543] |
| old233_31_8_7 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [3698815, 3702233] |
| old233_31_8_7 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [3692030, 3695475] |
| old233_31_8_7 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3688579, 3692030] |
| old233_31_8_7 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3719365, 3720223, 3720490, 3721941, 3722334] |
| old233_31_8_7 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3715818, 3719244, 3719365]; throughput outlier (info): moves/s 2.56e+07 < 0.9 x group median 3.31e+07 |
| old233_31_8_7 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [3708955, 3712501] |
| old233_31_8_7 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [3705543, 3708955] |
| old233_31_8_7 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3712501, 3715818] |
| old233_31_8_7 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3733437, 3734305, 3735390] |
| old233_31_8_7 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3722334, 3723386, 3723848]; throughput outlier (info): moves/s 2.85e+07 < 0.9 x group median 3.31e+07 |
| old233_31_8_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [3730031, 3733437] |
| old233_31_8_7 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [3729612, 3730031] |
| old233_31_8_7 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3723848, 3727159, 3727417, 3729612] |
| old233_32_10_9 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [332333, 335670] |
| old233_32_10_9 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [325543, 328912]; throughput outlier (info): moves/s 3.36e+07 < 0.9 x group median 4.76e+07 |
| old233_32_10_9 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [318606, 322105] |
| old233_32_10_9 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [322105, 325543] |
| old233_32_10_9 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [328912, 332333] |
| old233_32_10_9 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [335670, 345100] |
| old233_32_10_9 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [335670] |
| old233_32_10_9 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [345100, 348536] |
| old233_32_10_9 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [335670] |
| old233_32_10_9 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [335670] |
| old233_32_10_9 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [355284, 358767] |
| old233_32_10_9 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [348536, 351938]; throughput outlier (info): moves/s 3.32e+07 < 0.9 x group median 4.76e+07 |
| old233_32_10_9 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [358767, 362151] |
| old233_32_10_9 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [362151] |
| old233_32_10_9 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [351938, 355284]; throughput outlier (info): moves/s 6.28e+07 < 0.9 x group median 2.69e+08 |
| old233_32_10_9 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [372229, 375707] |
| old233_32_10_9 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [362151, 365495] |
| old233_32_10_9 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [375707, 379138] |
| old233_32_10_9 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [368926, 372229]; throughput outlier (info): moves/s 4.53e+08 < 0.9 x group median 6.18e+08 |
| old233_32_10_9 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [365495, 368926]; throughput outlier (info): moves/s 6.16e+07 < 0.9 x group median 2.69e+08 |
| old233_32_10_9 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [382463, 385901] |
| old233_32_10_9 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [385901] |
| old233_32_10_9 | 5 | lns | NOT_FOUND | interference | foreign CPU load 10% on SMT siblings [1] of assigned cores; foreign GPU process(es) [379138, 382463] |
| old233_32_10_9 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [379138] |
| old233_32_10_9 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [385901] |
| old233_35_8_8 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3832627, 3836028] |
| old233_35_8_8 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3829269, 3832627]; throughput outlier (info): moves/s 1.31e+07 < 0.9 x group median 1.62e+07 |
| old233_35_8_8 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [3839355, 3843040] |
| old233_35_8_8 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [3836028, 3839355] |
| old233_35_8_8 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3843040, 3846436] |
| old233_35_8_8 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3846436, 3849773] |
| old233_35_8_8 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3856577, 3859934]; throughput outlier (info): moves/s 1.3e+07 < 0.9 x group median 1.62e+07 |
| old233_35_8_8 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [3853187, 3856577] |
| old233_35_8_8 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3849773, 3853187] |
| old233_35_8_8 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3859934, 3863355] |
| old233_35_8_8 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3866652, 3870076] |
| old233_35_8_8 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3863355, 3866652] |
| old233_35_8_8 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [3870076, 3873505] |
| old233_35_8_8 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [3873505, 3876832] |
| old233_35_8_8 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3876832, 3880248] |
| old233_35_8_8 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3883653, 3886987] |
| old233_35_8_8 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3893815, 3897152] |
| old233_35_8_8 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [3886987, 3890407] |
| old233_35_8_8 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [3880248, 3883653] |
| old233_35_8_8 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3890407, 3893815]; throughput outlier (info): moves/s 5.55e+07 < 0.9 x group median 7.08e+07 |
| old233_35_8_8 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3900573, 3903885] |
| old233_35_8_8 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3897152, 3900573] |
| old233_35_8_8 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [3907332, 3910845] |
| old233_35_8_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [3903885, 3907332] |
| old233_35_8_8 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3910845, 3914255] |
| old233_39_8_5 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3513264, 3514219, 3514287, 3514319, 3515134, 3516158]; throughput outlier (info): moves/s 3.33e+07 < 0.9 x group median 4.35e+07 |
| old233_39_8_5 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3506402, 3509821] |
| old233_39_8_5 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [3516158, 3516866, 3517299] |
| old233_39_8_5 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [3509821, 3513264] |
| old233_39_8_5 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3517299, 3520719, 3521369, 3521915, 3523419]; throughput outlier (info): moves/s 6e+08 < 0.9 x group median 7.98e+08 |
| old233_39_8_5 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3523419, 3526881] |
| old233_39_8_5 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3526881, 3530202] |
| old233_39_8_5 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [3531815, 3535213, 3535577, 3535924] |
| old233_39_8_5 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3530202, 3530907, 3531638, 3531815]; throughput outlier (info): moves/s 8.8e+08 < 0.9 x group median 1.01e+09 |
| old233_39_8_5 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3535924, 3539359] |
| old233_39_8_5 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3539359, 3540800, 3542357] |
| old233_39_8_5 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3545880, 3549167]; throughput outlier (info): moves/s 4.88e+07 < 0.9 x group median 7.09e+07 |
| old233_39_8_5 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [3542357, 3545880] |
| old233_39_8_5 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [3549167, 3552646] |
| old233_39_8_5 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3552646, 3556152] |
| old233_39_8_5 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3559456, 3562877] |
| old233_39_8_5 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3556152, 3559456]; throughput outlier (info): moves/s 5.95e+07 < 0.9 x group median 7.09e+07 |
| old233_39_8_5 | 4 | lns | NOT_FOUND | interference | foreign CPU load 19% on SMT siblings [1] of assigned cores; foreign GPU process(es) [3569698, 3573130, 3573907] |
| old233_39_8_5 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [3566390, 3569698] |
| old233_39_8_5 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3562877, 3566390] |
| old233_39_8_5 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3584081, 3587400] |
| old233_39_8_5 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3580654, 3584081] |
| old233_39_8_5 | 5 | lns | NOT_FOUND | interference | foreign CPU load 16% on SMT siblings [1] of assigned cores; foreign GPU process(es) [3587400, 3590815] |
| old233_39_8_5 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [3577230, 3580654] |
| old233_39_8_5 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3573907, 3577230]; throughput outlier (info): moves/s 4.77e+08 < 0.9 x group median 7.98e+08 |
| old233_42_8_8 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3924667, 3928131]; throughput outlier (info): moves/s 1.18e+07 < 0.9 x group median 1.34e+07 |
| old233_42_8_8 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3922494, 3924629, 3924667] |
| old233_42_8_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3928131] |
| old233_42_8_8 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [3914255, 3917702] |
| old233_42_8_8 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3917702, 3921105, 3921131, 3922494]; throughput outlier (info): moves/s 3e+07 < 0.9 x group median 4.08e+07 |
| old233_42_8_8 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3931580, 3934897, 3936307] |
| old233_42_8_8 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3936307, 3939618] |
| old233_42_8_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3931580] |
| old233_42_8_8 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3939618, 3943039]; throughput outlier (info): moves/s 4.18e+07 < 0.9 x group median 4.93e+07 |
| old233_42_8_8 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3928131, 3931580] |
| old233_42_8_8 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3946610, 3950032] |
| old233_42_8_8 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3950032, 3953462, 3953518]; throughput outlier (info): moves/s 9.37e+06 < 0.9 x group median 1.46e+07 |
| old233_42_8_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3950032] |
| old233_42_8_8 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [3953518, 3956953]; throughput outlier (info): moves/s 3.94e+07 < 0.9 x group median 4.93e+07 |
| old233_42_8_8 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3943039, 3946573, 3946610] |
| old233_42_8_8 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3963838, 3966715] |
| old233_42_8_8 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3956953, 3960464, 3960509] |
| old233_42_8_8 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [3956953] |
| old233_42_8_8 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [3966715, 3970178] |
| old233_42_8_8 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3960509, 3963838]; throughput outlier (info): moves/s 2.41e+07 < 0.9 x group median 4.08e+07 |
| old233_42_8_8 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3977037, 3980471, 3980526, 3981295] |
| old233_42_8_8 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3973718, 3977037]; throughput outlier (info): moves/s 1.25e+07 < 0.9 x group median 1.46e+07 |
| old233_42_8_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [3984699] |
| old233_42_8_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [3970178, 3973624, 3973718] |
| old233_42_8_8 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3981295, 3984699] |
| old233_43_8_8 | 1 | dcore | SUCCESS | unknown | CPU window 0.89s < 1s; compute PID [429459] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 5.24e+06 < 0.9 x group median 9.13e+06 |
| old233_43_8_8 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.89s < 1s; compute PID [429459] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 5.2e+06 < 0.9 x group median 9.16e+06 |
| old233_43_8_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [429459] |
| old233_43_8_8 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [429459]; throughput outlier (info): moves/s 2.24e+07 < 0.9 x group median 3e+07 |
| old233_43_8_8 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [429459, 432923]; throughput outlier (info): moves/s 2.01e+07 < 0.9 x group median 3e+07 |
| old233_43_8_8 | 2 | dcore | SUCCESS | unknown | CPU window 0.55s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.55s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [432923] |
| old233_43_8_8 | 2 | pt | SUCCESS | unknown | CPU window 0.93s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 2 | pt_dcore | SUCCESS | unknown | CPU window 0.95s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 3 | dcore | SUCCESS | unknown | CPU window 0.55s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.55s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [432923] |
| old233_43_8_8 | 3 | pt | SUCCESS | unknown | CPU window 0.55s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 3 | pt_dcore | SUCCESS | unknown | CPU window 0.55s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 4 | dcore | SUCCESS | unknown | CPU window 0.55s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.55s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [432923] |
| old233_43_8_8 | 4 | pt | SUCCESS | unknown | CPU window 0.65s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 4 | pt_dcore | SUCCESS | unknown | CPU window 0.65s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 5 | dcore | SUCCESS | unknown | CPU window 0.55s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.55s < 1s; compute PID [432923] does not match solver PIDs (PID namespace?) |
| old233_43_8_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [432923] |
| old233_43_8_8 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [432923] |
| old233_43_8_8 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [432923] |
| old233_44_10_6 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4182879, 4186310]; throughput outlier (info): moves/s 3.25e+07 < 0.9 x group median 6.62e+07 |
| old233_44_10_6 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4176028, 4179334] |
| old233_44_10_6 | 1 | lns | NOT_FOUND | interference | foreign CPU load 29% on SMT siblings [1] of assigned cores; foreign GPU process(es) [4189623, 4193053] |
| old233_44_10_6 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [4186310, 4189623] |
| old233_44_10_6 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4179334, 4182879] |
| old233_44_10_6 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [5936, 9532] |
| old233_44_10_6 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [12916, 16264]; throughput outlier (info): moves/s 3.24e+07 < 0.9 x group median 3.88e+07 |
| old233_44_10_6 | 2 | lns | NOT_FOUND | interference | foreign CPU load 11% on SMT siblings [1] of assigned cores; foreign GPU process(es) [9532, 12916] |
| old233_44_10_6 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [2616, 4193053] |
| old233_44_10_6 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [2616, 5936]; throughput outlier (info): moves/s 4.36e+08 < 0.9 x group median 5.68e+08 |
| old233_44_10_6 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [26424, 29841] |
| old233_44_10_6 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [29841, 33165] |
| old233_44_10_6 | 3 | lns | NOT_FOUND | interference | foreign CPU load 21% on SMT siblings [1] of assigned cores; foreign GPU process(es) [16264, 19676] |
| old233_44_10_6 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [19676, 23002] |
| old233_44_10_6 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [23002, 26424] |
| old233_44_10_6 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [43312, 46792] |
| old233_44_10_6 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [46792, 50210] |
| old233_44_10_6 | 4 | lns | NOT_FOUND | interference | foreign CPU load 25% on SMT siblings [1] of assigned cores; foreign GPU process(es) [33165, 36583] |
| old233_44_10_6 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [39945, 43312] |
| old233_44_10_6 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [36583, 39945]; throughput outlier (info): moves/s 3.67e+06 < 0.9 x group median 5.68e+08 |
| old233_44_10_6 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [56972, 60429]; throughput outlier (info): moves/s 3.72e+07 < 0.9 x group median 6.62e+07 |
| old233_44_10_6 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [60429, 63830]; throughput outlier (info): moves/s 3.24e+07 < 0.9 x group median 3.88e+07 |
| old233_44_10_6 | 5 | lns | NOT_FOUND | interference | foreign CPU load 10% on SMT siblings [1] of assigned cores; foreign GPU process(es) [50210, 53544] |
| old233_44_10_6 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [63830, 67246] |
| old233_44_10_6 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [53544, 56972] |
| old233_44_8_8 | 1 | dcore | SUCCESS | interference | foreign GPU process(es) [432923] |
| old233_44_8_8 | 1 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [432923] |
| old233_44_8_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [432923, 435926] |
| old233_44_8_8 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [432923] |
| old233_44_8_8 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [432923] |
| old233_44_8_8 | 2 | dcore | SUCCESS | unknown | CPU window 0.97s < 1s; compute PID [435926] does not match solver PIDs (PID namespace?) |
| old233_44_8_8 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.99s < 1s; compute PID [435926] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 4.72e+06 < 0.9 x group median 6.36e+06 |
| old233_44_8_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [435926] |
| old233_44_8_8 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [435926] |
| old233_44_8_8 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [435926] |
| old233_44_8_8 | 3 | dcore | SUCCESS | unknown | compute PID [435926] does not match solver PIDs (PID namespace?) |
| old233_44_8_8 | 3 | gpu_tabu | SUCCESS | unknown | compute PID [439345] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 4.46e+06 < 0.9 x group median 6.36e+06 |
| old233_44_8_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [435926] |
| old233_44_8_8 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [435926]; throughput outlier (info): moves/s 1.87e+07 < 0.9 x group median 2.27e+07 |
| old233_44_8_8 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [435926] |
| old233_44_8_8 | 4 | dcore | SUCCESS | interference | foreign GPU process(es) [439345] |
| old233_44_8_8 | 4 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [439345] |
| old233_44_8_8 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [439345] |
| old233_44_8_8 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [439345, 442818]; throughput outlier (info): moves/s 1.89e+07 < 0.9 x group median 2.27e+07 |
| old233_44_8_8 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [439345]; throughput outlier (info): moves/s 6.55e+06 < 0.9 x group median 8.12e+06 |
| old233_44_8_8 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [442818, 446154]; throughput outlier (info): moves/s 3.66e+06 < 0.9 x group median 4.77e+06 |
| old233_44_8_8 | 5 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [442818] |
| old233_44_8_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [442818] |
| old233_44_8_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [446154, 449584] |
| old233_44_8_8 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [442818] |
| old233_45_8_7 | 1 | dcore | SUCCESS | unknown | CPU window 0.27s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 1 | lns | SUCCESS | unknown | CPU window 0.79s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 1 | pt | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 1 | pt_dcore | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 2 | dcore | SUCCESS | interference | foreign GPU process(es) [3735390]; CPU window 0.26s < 1s |
| old233_45_8_7 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 2 | lns | SUCCESS | unknown | CPU window 0.79s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 2 | pt | SUCCESS | unknown | CPU window 0.20s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 2 | pt_dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 3 | dcore | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3735390] |
| old233_45_8_7 | 3 | pt | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 3 | pt_dcore | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 4 | dcore | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [3735390] |
| old233_45_8_7 | 4 | pt | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 4 | pt_dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 3.91e+07 < 0.9 x group median 5.88e+07 |
| old233_45_8_7 | 5 | dcore | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 5 | lns | SUCCESS | unknown | CPU window 0.79s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_45_8_7 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [3735390]; CPU window 0.16s < 1s; throughput outlier (info): moves/s 3.84e+07 < 0.9 x group median 6.04e+07 |
| old233_45_8_7 | 5 | pt_dcore | SUCCESS | unknown | CPU window 0.16s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 3.62e+07 < 0.9 x group median 5.88e+07 |
| old233_48_8_8 | 1 | dcore | SUCCESS | interference | foreign GPU process(es) [449584] |
| old233_48_8_8 | 1 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [449584] |
| old233_48_8_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [458027] |
| old233_48_8_8 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [449584] |
| old233_48_8_8 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [449584, 457742, 458027] |
| old233_48_8_8 | 2 | dcore | SUCCESS | interference | foreign GPU process(es) [464790] |
| old233_48_8_8 | 2 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [461427]; throughput outlier (info): moves/s 2.46e+06 < 0.9 x group median 4.23e+06 |
| old233_48_8_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [461427, 464790] |
| old233_48_8_8 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [464790]; throughput outlier (info): moves/s 3.21e+06 < 0.9 x group median 3.85e+06 |
| old233_48_8_8 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [461427] |
| old233_48_8_8 | 3 | dcore | SUCCESS | interference | foreign GPU process(es) [464790] |
| old233_48_8_8 | 3 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [468225] |
| old233_48_8_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [464790, 468225] |
| old233_48_8_8 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [471555, 474973] |
| old233_48_8_8 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [468225, 471555] |
| old233_48_8_8 | 4 | dcore | SUCCESS | interference | foreign GPU process(es) [474973] |
| old233_48_8_8 | 4 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [479090] |
| old233_48_8_8 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [479090] |
| old233_48_8_8 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [478391, 479090] |
| old233_48_8_8 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [474973, 478391]; throughput outlier (info): moves/s 1.99e+06 < 0.9 x group median 2.48e+06 |
| old233_48_8_8 | 5 | dcore | SUCCESS | interference | foreign GPU process(es) [491198] |
| old233_48_8_8 | 5 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [491198]; throughput outlier (info): moves/s 2.47e+06 < 0.9 x group median 4.23e+06 |
| old233_48_8_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [479090, 483622] |
| old233_48_8_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [487032, 490347, 491198]; throughput outlier (info): moves/s 3.23e+06 < 0.9 x group median 3.85e+06 |
| old233_48_8_8 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [483622, 487032] |
| old233_52_10_7 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [152562, 156043] |
| old233_52_10_7 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [166324, 169629] |
| old233_52_10_7 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [156043, 159357, 159468] |
| old233_52_10_7 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [162907, 166324]; throughput outlier (info): moves/s 2.85e+08 < 0.9 x group median 3.35e+08 |
| old233_52_10_7 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [159468, 162907] |
| old233_52_10_7 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [169629, 173072] |
| old233_52_10_7 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [176455, 179794] |
| old233_52_10_7 | 2 | lns | NOT_FOUND | interference | foreign CPU load 19% on SMT siblings [1] of assigned cores; foreign GPU process(es) [173072, 176455] |
| old233_52_10_7 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [183205, 186530] |
| old233_52_10_7 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [179794, 183205] |
| old233_52_10_7 | 3 | dcore | SUCCESS | interference | foreign GPU process(es) [196672] |
| old233_52_10_7 | 3 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [193246] |
| old233_52_10_7 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [189942, 193246] |
| old233_52_10_7 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [193246, 196672]; throughput outlier (info): moves/s 2.81e+08 < 0.9 x group median 3.35e+08 |
| old233_52_10_7 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [186530, 189942] |
| old233_52_10_7 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [200101, 203434]; throughput outlier (info): moves/s 5.91e+06 < 0.9 x group median 7.91e+06 |
| old233_52_10_7 | 4 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [210144, 213577] |
| old233_52_10_7 | 4 | lns | NOT_FOUND | interference | foreign CPU load 18% on SMT siblings [1] of assigned cores; foreign GPU process(es) [206858, 210144] |
| old233_52_10_7 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [196672, 200101] |
| old233_52_10_7 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [203434, 206858]; throughput outlier (info): moves/s 6.9e+06 < 0.9 x group median 8.5e+06 |
| old233_52_10_7 | 5 | dcore | SUCCESS | interference | foreign GPU process(es) [217060] |
| old233_52_10_7 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [220378, 223810] |
| old233_52_10_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [213577, 217060] |
| old233_52_10_7 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [223810, 227211, 227261, 227307, 227363, 227459, 227495, 227521, 227582] |
| old233_52_10_7 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [217060, 220378]; throughput outlier (info): moves/s 4.35e+06 < 0.9 x group median 8.5e+06 |
| old233_52_8_7 | 1 | dcore | SUCCESS | unknown | CPU window 0.35s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.39s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3735390] |
| old233_52_8_7 | 1 | pt | SUCCESS | unknown | CPU window 0.20s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 2.77e+07 < 0.9 x group median 4.09e+07 |
| old233_52_8_7 | 1 | pt_dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 2 | dcore | SUCCESS | unknown | CPU window 0.35s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.35s < 1s; compute PID [3735390] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3735390, 3739219, 3739509] |
| old233_52_8_7 | 2 | pt | SUCCESS | unknown | CPU window 0.57s < 1s; compute PID [3739509] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 2 | pt_dcore | SUCCESS | unknown | CPU window 0.59s < 1s; compute PID [3739509] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 3 | dcore | SUCCESS | unknown | CPU window 0.35s < 1s; compute PID [3739509] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.41s < 1s; process sampler saw no compute process, not even the solver |
| old233_52_8_7 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3739927, 3740022, 3740244] |
| old233_52_8_7 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [3739509] |
| old233_52_8_7 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3739927] |
| old233_52_8_7 | 4 | dcore | SUCCESS | unknown | CPU window 0.39s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.65s < 1s; compute PID [3740802] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 7.06e+06 < 0.9 x group median 1.31e+07 |
| old233_52_8_7 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_52_8_7 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [3740244, 3740406, 3740442, 3740484, 3740802] |
| old233_52_8_7 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3740802, 3744167]; throughput outlier (info): moves/s 5.71e+06 < 0.9 x group median 2.68e+07 |
| old233_52_8_7 | 5 | dcore | SUCCESS | unknown | CPU window 0.35s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_52_8_7 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_52_8_7 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_52_8_7 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3744167]; throughput outlier (info): moves/s 1.82e+07 < 0.9 x group median 2.68e+07 |
| old233_54_8_7 | 1 | dcore | SUCCESS | unknown | CPU window 0.39s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_54_8_7 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_54_8_7 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_54_8_7 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_54_8_7 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_54_8_7 | 2 | dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_54_8_7 | 2 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [3744167]; CPU window 0.37s < 1s |
| old233_54_8_7 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_54_8_7 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_54_8_7 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3744167]; throughput outlier (info): moves/s 5e+06 < 0.9 x group median 5.51e+07 |
| old233_54_8_7 | 3 | dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_54_8_7 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.39s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_54_8_7 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_54_8_7 | 3 | pt | SUCCESS | unknown | CPU window 0.33s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 4.72e+07 < 0.9 x group median 7e+07 |
| old233_54_8_7 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3744167]; CPU window 0.35s < 1s; throughput outlier (info): moves/s 4.58e+07 < 0.9 x group median 5.51e+07 |
| old233_54_8_7 | 4 | dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_54_8_7 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_54_8_7 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_54_8_7 | 4 | pt | SUCCESS | unknown | CPU window 0.45s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 5.45e+07 < 0.9 x group median 7e+07 |
| old233_54_8_7 | 4 | pt_dcore | SUCCESS | unknown | CPU window 0.45s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_54_8_7 | 5 | dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_54_8_7 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_54_8_7 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_54_8_7 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_54_8_7 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3744167] |
| old233_55_8_7 | 1 | dcore | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.69s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3744167, 3747902] |
| old233_55_8_7 | 1 | pt | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [3744167] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 1 | pt_dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 1.37e+07 < 0.9 x group median 2.21e+07 |
| old233_55_8_7 | 2 | dcore | SUCCESS | unknown | CPU window 0.69s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.69s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3747902] |
| old233_55_8_7 | 2 | pt | SUCCESS | unknown | CPU window 0.65s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 2 | pt_dcore | SUCCESS | unknown | CPU window 0.63s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 3 | dcore | SUCCESS | unknown | CPU window 0.71s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.71s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3747902] |
| old233_55_8_7 | 3 | pt | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 3 | pt_dcore | SUCCESS | unknown | CPU window 0.61s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 4 | dcore | SUCCESS | unknown | CPU window 0.69s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.71s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [3747902] |
| old233_55_8_7 | 4 | pt | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 1.36e+07 < 0.9 x group median 2.12e+07 |
| old233_55_8_7 | 4 | pt_dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 1.36e+07 < 0.9 x group median 2.21e+07 |
| old233_55_8_7 | 5 | dcore | SUCCESS | unknown | CPU window 0.71s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.71s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [3747902] |
| old233_55_8_7 | 5 | pt | SUCCESS | unknown | CPU window 0.89s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_55_8_7 | 5 | pt_dcore | SUCCESS | unknown | CPU window 0.89s < 1s; compute PID [3747902] does not match solver PIDs (PID namespace?) |
| old233_59_10_6 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [77378, 80723] |
| old233_59_10_6 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [67246, 70561]; throughput outlier (info): moves/s 2.58e+07 < 0.9 x group median 4.65e+07 |
| old233_59_10_6 | 1 | lns | NOT_FOUND | interference | foreign CPU load 25% on SMT siblings [1] of assigned cores; foreign GPU process(es) [73963, 77378] |
| old233_59_10_6 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [80723, 84137] |
| old233_59_10_6 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [70561, 73963] |
| old233_59_10_6 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [84137, 87526] |
| old233_59_10_6 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [90875, 94271]; throughput outlier (info): moves/s 2.86e+07 < 0.9 x group median 4.65e+07 |
| old233_59_10_6 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [97581, 101009] |
| old233_59_10_6 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [94271, 97581]; throughput outlier (info): moves/s 3.5e+08 < 0.9 x group median 4.04e+08 |
| old233_59_10_6 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [87526, 90875] |
| old233_59_10_6 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [105920, 109246]; throughput outlier (info): moves/s 3.66e+07 < 0.9 x group median 5.3e+07 |
| old233_59_10_6 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [109246, 112673, 112691] |
| old233_59_10_6 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [115980, 118687] |
| old233_59_10_6 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [112691, 115980] |
| old233_59_10_6 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [101009, 104410, 104639, 104669, 104881, 105591, 105860, 105882, 105920] |
| old233_59_10_6 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [128050, 131454, 131468] |
| old233_59_10_6 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [135223, 138531, 138578] |
| old233_59_10_6 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [131468, 134833, 135223] |
| old233_59_10_6 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [118687, 122119, 122143, 122167, 122463, 122842, 123166] |
| old233_59_10_6 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [123166, 126553, 126763, 128050] |
| old233_59_10_6 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [145376, 145829] |
| old233_59_10_6 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [142045, 145376] |
| old233_59_10_6 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [138578, 142045] |
| old233_59_10_6 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [145829, 149130] |
| old233_59_10_6 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [149130, 152562]; throughput outlier (info): moves/s 8.31e+06 < 0.9 x group median 1.11e+07 |
| old233_64_10_8 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [242062, 245507] |
| old233_64_10_8 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [227582, 230881] |
| old233_64_10_8 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [234323, 237611, 238475, 238697] |
| old233_64_10_8 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [230881, 234323] |
| old233_64_10_8 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [238697, 242062] |
| old233_64_10_8 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [259621, 262925]; throughput outlier (info): moves/s 2.77e+06 < 0.9 x group median 3.56e+06 |
| old233_64_10_8 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [252830, 256197] |
| old233_64_10_8 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [245507, 248793, 252216, 252830] |
| old233_64_10_8 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [256197, 259592, 259621] |
| old233_64_10_8 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [252830] |
| old233_64_10_8 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [276938, 280352, 281704]; throughput outlier (info): moves/s 2.79e+06 < 0.9 x group median 3.56e+06 |
| old233_64_10_8 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [262925, 266354] |
| old233_64_10_8 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [270209, 273628, 276938] |
| old233_64_10_8 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [266354, 270209] |
| old233_64_10_8 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [281704, 285153]; throughput outlier (info): moves/s 3.32e+06 < 0.9 x group median 3.71e+06 |
| old233_64_10_8 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [291892, 294219, 295437] |
| old233_64_10_8 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [288565, 291892] |
| old233_64_10_8 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [298834, 302186] |
| old233_64_10_8 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [285153, 288565] |
| old233_64_10_8 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [295437, 298834] |
| old233_64_10_8 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [309166, 311886] |
| old233_64_10_8 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [315305, 318606] |
| old233_64_10_8 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [305597, 309166] |
| old233_64_10_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [302186, 305597] |
| old233_64_10_8 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [311886, 315305] |
| old233_64_8_7 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3747902, 3751466] |
| old233_64_8_7 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3751466, 3754881] |
| old233_64_8_7 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3754881, 3758285] |
| old233_64_8_7 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [3758285, 3761624] |
| old233_64_8_7 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3761624, 3765043] |
| old233_64_8_7 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3771793, 3775193] |
| old233_64_8_7 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3775193, 3778508] |
| old233_64_8_7 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3768381, 3771793] |
| old233_64_8_7 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3765043, 3768381] |
| old233_64_8_7 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3778508, 3781956] |
| old233_64_8_7 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3781956, 3785359] |
| old233_64_8_7 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3792108, 3795403] |
| old233_64_8_7 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3792108] |
| old233_64_8_7 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [3785359, 3788680] |
| old233_64_8_7 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3788680, 3792108] |
| old233_64_8_7 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3795403, 3798827] |
| old233_64_8_7 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3809001, 3812322] |
| old233_64_8_7 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [3798827, 3802272] |
| old233_64_8_7 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [3805581, 3809001] |
| old233_64_8_7 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3802272, 3805581] |
| old233_64_8_7 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3822474, 3825896]; throughput outlier (info): moves/s 1.48e+06 < 0.9 x group median 2.46e+06 |
| old233_64_8_7 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3819143, 3822474] |
| old233_64_8_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [3815739, 3819143] |
| old233_64_8_7 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [3825896, 3829269] |
| old233_64_8_7 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3812322, 3815739] |

Raw commands, CPU affinity and every attempt are retained in results.jsonl and each trial/result.json.
Machine, binary/source hashes, fixed inputs, plan and upstream revision are retained in provenance.json.
