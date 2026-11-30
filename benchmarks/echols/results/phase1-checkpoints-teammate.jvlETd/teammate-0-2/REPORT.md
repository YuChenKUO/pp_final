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
| old233_d8_d10 | old233_25_10_8 | dcore | 5/5 | 0.182 | 0 | 5 | 0 | 0 | 0 | 0.184 | 5/5 | 0 |
| old233_d8_d10 | old233_25_10_8 | gpu_tabu | 5/5 | 0.184 | 1 | 4 | 0 | 0 | 0 | 0.184 | 5/5 | 0 |
| old233_d8_d10 | old233_25_10_8 | lns | 5/5 | 0.389 | 0 | 5 | 0 | 0 | 0 | 0.386 | 5/5 | 0 |
| old233_d8_d10 | old233_25_10_8 | pt | 5/5 | 0.135 | 0 | 5 | 0 | 0 | 0 | 0.135 | 5/5 | 0 |
| old233_d8_d10 | old233_25_10_8 | pt_dcore | 5/5 | 0.131 | 0 | 5 | 0 | 0 | 0 | 0.133 | 5/5 | 0 |
| old233_d8_d10 | old233_26_8_11 | dcore | 5/5 | 0.208 | 0 | 5 | 0 | 0 | 0 | 0.283 | 5/5 | 0 |
| old233_d8_d10 | old233_26_8_11 | gpu_tabu | 5/5 | 0.211 | 0 | 5 | 0 | 0 | 0 | 0.284 | 5/5 | 0 |
| old233_d8_d10 | old233_26_8_11 | lns | 5/5 | 0.220 | 2 | 3 | 0 | 0 | 0 | 1.073 | 5/5 | 0 |
| old233_d8_d10 | old233_26_8_11 | pt | 5/5 | 3.040 | 4 | 1 | 0 | 0 | 0 | 6.416 | 2/5 | 0 |
| old233_d8_d10 | old233_26_8_11 | pt_dcore | 5/5 | 18.810 | 5 | 0 | 0 | 0 | 0 | 14.297 | 2/5 | 0 |
| old233_d8_d10 | old233_32_8_8 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_32_8_8 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_32_8_8 | lns | 5/5 | 3.192 | 5 | 0 | 0 | 0 | 0 | 3.028 | 3/5 | 0 |
| old233_d8_d10 | old233_32_8_8 | pt | 4/5 | 192.103 | 5 | 0 | 0 | 0 | 0 | 257.811 | 0/5 | 0 |
| old233_d8_d10 | old233_32_8_8 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_33_8_8 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_33_8_8 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_33_8_8 | lns | 5/5 | 12.424 | 5 | 0 | 0 | 0 | 0 | 23.720 | 0/5 | 0 |
| old233_d8_d10 | old233_33_8_8 | pt | 3/5 | 28.318 | 5 | 0 | 0 | 0 | 0 | 249.466 | 1/5 | 0 |
| old233_d8_d10 | old233_33_8_8 | pt_dcore | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 403.480 | 1/5 | 0 |
| old233_d8_d10 | old233_34_8_8 | dcore | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 486.184 | 0/5 | 0 |
| old233_d8_d10 | old233_34_8_8 | gpu_tabu | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 508.784 | 0/5 | 0 |
| old233_d8_d10 | old233_34_8_8 | lns | 5/5 | 45.623 | 5 | 0 | 0 | 0 | 0 | 49.848 | 0/5 | 0 |
| old233_d8_d10 | old233_34_8_8 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_34_8_8 | pt_dcore | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 495.417 | 0/5 | 0 |
| old233_d8_d10 | old233_36_10_7 | dcore | 5/5 | 0.563 | 2 | 3 | 0 | 0 | 0 | 0.854 | 5/5 | 0 |
| old233_d8_d10 | old233_36_10_7 | gpu_tabu | 5/5 | 0.922 | 2 | 3 | 0 | 0 | 0 | 0.968 | 5/5 | 0 |
| old233_d8_d10 | old233_36_10_7 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_36_10_7 | pt | 4/5 | 27.447 | 5 | 0 | 0 | 0 | 0 | 138.927 | 0/5 | 0 |
| old233_d8_d10 | old233_36_10_7 | pt_dcore | 5/5 | 19.071 | 5 | 0 | 0 | 0 | 0 | 63.081 | 0/5 | 0 |
| old233_d8_d10 | old233_37_8_8 | dcore | 5/5 | 0.478 | 0 | 5 | 0 | 0 | 0 | 0.477 | 5/5 | 0 |
| old233_d8_d10 | old233_37_8_8 | gpu_tabu | 5/5 | 0.478 | 0 | 5 | 0 | 0 | 0 | 0.479 | 5/5 | 0 |
| old233_d8_d10 | old233_37_8_8 | lns | 5/5 | 12.872 | 5 | 0 | 0 | 0 | 0 | 12.951 | 5/5 | 0 |
| old233_d8_d10 | old233_37_8_8 | pt | 5/5 | 2.899 | 4 | 1 | 0 | 0 | 0 | 5.284 | 4/5 | 0 |
| old233_d8_d10 | old233_37_8_8 | pt_dcore | 5/5 | 3.065 | 4 | 1 | 0 | 0 | 0 | 11.300 | 4/5 | 0 |
| old233_d8_d10 | old233_38_8_6 | dcore | 5/5 | 53.321 | 5 | 0 | 0 | 0 | 0 | 54.306 | 1/5 | 0 |
| old233_d8_d10 | old233_38_8_6 | gpu_tabu | 5/5 | 53.073 | 5 | 0 | 0 | 0 | 0 | 57.092 | 1/5 | 0 |
| old233_d8_d10 | old233_38_8_6 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_38_8_6 | pt | 5/5 | 56.421 | 5 | 0 | 0 | 0 | 0 | 70.381 | 0/5 | 0 |
| old233_d8_d10 | old233_38_8_6 | pt_dcore | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 390.556 | 0/5 | 0 |
| old233_d8_d10 | old233_43_10_8 | dcore | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 483.314 | 0/5 | 0 |
| old233_d8_d10 | old233_43_10_8 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_43_10_8 | lns | 3/5 | 127.347 | 5 | 0 | 0 | 0 | 0 | 290.847 | 1/5 | 0 |
| old233_d8_d10 | old233_43_10_8 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_43_10_8 | pt_dcore | 3/5 | 202.079 | 5 | 0 | 0 | 0 | 0 | 281.210 | 0/5 | 0 |
| old233_d8_d10 | old233_45_10_6 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_45_10_6 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_45_10_6 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_45_10_6 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_45_10_6 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_45_8_8 | dcore | 5/5 | 12.541 | 5 | 0 | 0 | 0 | 0 | 21.578 | 3/5 | 0 |
| old233_d8_d10 | old233_45_8_8 | gpu_tabu | 5/5 | 22.571 | 5 | 0 | 0 | 0 | 0 | 34.784 | 3/5 | 0 |
| old233_d8_d10 | old233_45_8_8 | lns | 5/5 | 9.891 | 5 | 0 | 0 | 0 | 0 | 27.199 | 5/5 | 0 |
| old233_d8_d10 | old233_45_8_8 | pt | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 481.426 | 1/5 | 0 |
| old233_d8_d10 | old233_45_8_8 | pt_dcore | 3/5 | 41.898 | 5 | 0 | 0 | 0 | 0 | 253.598 | 1/5 | 0 |
| old233_d8_d10 | old233_46_10_7 | dcore | 5/5 | 0.177 | 0 | 5 | 0 | 0 | 0 | 0.208 | 5/5 | 0 |
| old233_d8_d10 | old233_46_10_7 | gpu_tabu | 5/5 | 0.307 | 0 | 5 | 0 | 0 | 0 | 0.258 | 5/5 | 0 |
| old233_d8_d10 | old233_46_10_7 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_46_10_7 | pt | 5/5 | 0.225 | 0 | 5 | 0 | 0 | 0 | 0.262 | 5/5 | 0 |
| old233_d8_d10 | old233_46_10_7 | pt_dcore | 5/5 | 24.953 | 3 | 2 | 0 | 0 | 0 | 35.181 | 5/5 | 0 |
| old233_d8_d10 | old233_46_8_7 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_46_8_7 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_46_8_7 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_46_8_7 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_46_8_7 | pt_dcore | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 493.704 | 0/5 | 0 |
| old233_d8_d10 | old233_46_8_8 | dcore | 5/5 | 0.457 | 0 | 5 | 0 | 0 | 0 | 0.459 | 5/5 | 0 |
| old233_d8_d10 | old233_46_8_8 | gpu_tabu | 5/5 | 0.466 | 0 | 5 | 0 | 0 | 0 | 0.465 | 5/5 | 0 |
| old233_d8_d10 | old233_46_8_8 | lns | 5/5 | 13.749 | 5 | 0 | 0 | 0 | 0 | 13.838 | 5/5 | 0 |
| old233_d8_d10 | old233_46_8_8 | pt | 5/5 | 0.433 | 1 | 4 | 0 | 0 | 0 | 0.432 | 5/5 | 0 |
| old233_d8_d10 | old233_46_8_8 | pt_dcore | 5/5 | 0.430 | 0 | 5 | 0 | 0 | 0 | 0.432 | 5/5 | 0 |
| old233_d8_d10 | old233_47_8_8 | dcore | 5/5 | 0.835 | 0 | 5 | 0 | 0 | 0 | 0.827 | 5/5 | 0 |
| old233_d8_d10 | old233_47_8_8 | gpu_tabu | 5/5 | 0.845 | 0 | 5 | 0 | 0 | 0 | 0.843 | 5/5 | 0 |
| old233_d8_d10 | old233_47_8_8 | lns | 5/5 | 19.970 | 0 | 0 | 0 | 0 | 0 | 19.975 | 5/5 | 0 |
| old233_d8_d10 | old233_47_8_8 | pt | 4/5 | 29.429 | 0 | 0 | 0 | 0 | 0 | 135.178 | 2/5 | 0 |
| old233_d8_d10 | old233_47_8_8 | pt_dcore | 5/5 | 15.846 | 0 | 0 | 0 | 0 | 0 | 36.137 | 4/5 | 0 |
| old233_d8_d10 | old233_51_10_7 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_51_10_7 | gpu_tabu | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 482.318 | 0/5 | 0 |
| old233_d8_d10 | old233_51_10_7 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_51_10_7 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_51_10_7 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_53_8_7 | dcore | 5/5 | 0.612 | 0 | 5 | 0 | 0 | 0 | 0.612 | 5/5 | 0 |
| old233_d8_d10 | old233_53_8_7 | gpu_tabu | 5/5 | 0.611 | 0 | 5 | 0 | 0 | 0 | 0.554 | 5/5 | 0 |
| old233_d8_d10 | old233_53_8_7 | lns | 5/5 | 81.333 | 5 | 0 | 0 | 0 | 0 | 78.935 | 2/5 | 0 |
| old233_d8_d10 | old233_53_8_7 | pt | 5/5 | 1.791 | 4 | 1 | 0 | 0 | 0 | 2.783 | 4/5 | 0 |
| old233_d8_d10 | old233_53_8_7 | pt_dcore | 5/5 | 2.007 | 4 | 1 | 0 | 0 | 0 | 13.769 | 4/5 | 0 |
| old233_d8_d10 | old233_56_8_7 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_56_8_7 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_56_8_7 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_56_8_7 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_56_8_7 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_57_8_7 | dcore | 4/5 | 34.384 | 4 | 1 | 0 | 0 | 0 | 139.305 | 2/5 | 0 |
| old233_d8_d10 | old233_57_8_7 | gpu_tabu | 5/5 | 14.322 | 4 | 1 | 0 | 0 | 0 | 48.991 | 2/5 | 0 |
| old233_d8_d10 | old233_57_8_7 | lns | 5/5 | 34.827 | 5 | 0 | 0 | 0 | 0 | 47.967 | 1/5 | 0 |
| old233_d8_d10 | old233_57_8_7 | pt | 3/5 | 9.681 | 5 | 0 | 0 | 0 | 0 | 243.775 | 1/5 | 0 |
| old233_d8_d10 | old233_57_8_7 | pt_dcore | 5/5 | 25.163 | 5 | 0 | 0 | 0 | 0 | 64.270 | 1/5 | 0 |
| old233_d8_d10 | old233_58_10_6 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_58_10_6 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_58_10_6 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_58_10_6 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_58_10_6 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_58_8_7 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_58_8_7 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_58_8_7 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_58_8_7 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_58_8_7 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_59_8_7 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_59_8_7 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_59_8_7 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_59_8_7 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_59_8_7 | pt_dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_61_10_8 | dcore | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_61_10_8 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_61_10_8 | lns | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_61_10_8 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_61_10_8 | pt_dcore | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 430.009 | 0/5 | 0 |
| old233_d8_d10 | old233_62_10_8 | dcore | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 495.252 | 0/5 | 0 |
| old233_d8_d10 | old233_62_10_8 | gpu_tabu | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_62_10_8 | lns | 2/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 430.966 | 1/5 | 0 |
| old233_d8_d10 | old233_62_10_8 | pt | 0/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_62_10_8 | pt_dcore | 1/5 | > 300 | 5 | 0 | 0 | 0 | 0 | 485.562 | 0/5 | 0 |
| old233_d8_d10 | old233_63_10_8 | dcore | 4/5 | 63.966 | 3 | 0 | 0 | 0 | 0 | 162.257 | 0/5 | 0 |
| old233_d8_d10 | old233_63_10_8 | gpu_tabu | 0/5 | > 300 | 2 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_63_10_8 | lns | 4/5 | 98.016 | 1 | 0 | 0 | 0 | 0 | 199.069 | 5/5 | 0 |
| old233_d8_d10 | old233_63_10_8 | pt | 0/5 | > 300 | 2 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |
| old233_d8_d10 | old233_63_10_8 | pt_dcore | 0/5 | > 300 | 1 | 0 | 0 | 0 | 0 | 600.000 | 0/5 | 0 |

## Trials to review

| target | seed | method | status | monitor | reasons |
|---|---:|---|---|---|---|
| old233_25_10_8 | 1 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 1 | lns | SUCCESS | unknown | CPU window 0.45s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 1 | pt | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 1 | pt_dcore | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 2 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 2 | lns | SUCCESS | unknown | CPU window 0.43s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 2 | pt | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 2 | pt_dcore | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 3 | dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 3 | lns | SUCCESS | unknown | CPU window 0.45s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 3 | pt | SUCCESS | unknown | CPU window 0.16s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 6.63e+07 < 0.9 x group median 9.36e+07 |
| old233_25_10_8 | 3 | pt_dcore | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 6.35e+07 < 0.9 x group median 9.42e+07 |
| old233_25_10_8 | 4 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 4 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [224038]; CPU window 0.22s < 1s |
| old233_25_10_8 | 4 | lns | SUCCESS | unknown | CPU window 0.45s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 4 | pt | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 4 | pt_dcore | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 5 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 5 | lns | SUCCESS | unknown | CPU window 0.43s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 5 | pt | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_25_10_8 | 5 | pt_dcore | SUCCESS | unknown | CPU window 0.18s < 1s; compute PID [224038] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 1 | dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.27s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 1 | lns | SUCCESS | unknown | CPU window 0.27s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_26_8_11 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_26_8_11 | 2 | dcore | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 2 | lns | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_26_8_11 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4120648]; throughput outlier (info): moves/s 9.01e+06 < 0.9 x group median 1.31e+07 |
| old233_26_8_11 | 3 | dcore | SUCCESS | unknown | CPU window 0.27s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 3 | lns | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_26_8_11 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_26_8_11 | 4 | dcore | SUCCESS | unknown | CPU window 0.45s < 1s; compute PID [4124502] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 1.05e+07 < 0.9 x group median 2.03e+07 |
| old233_26_8_11 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.45s < 1s; compute PID [4124502] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 1.04e+07 < 0.9 x group median 1.99e+07 |
| old233_26_8_11 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [4124502] |
| old233_26_8_11 | 4 | pt | SUCCESS | unknown | CPU window 0.73s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_26_8_11 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4120648, 4124502] |
| old233_26_8_11 | 5 | dcore | SUCCESS | unknown | CPU window 0.47s < 1s; compute PID [4124502] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 1.02e+07 < 0.9 x group median 2.03e+07 |
| old233_26_8_11 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.45s < 1s; compute PID [4124502] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 1.04e+07 < 0.9 x group median 1.99e+07 |
| old233_26_8_11 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [4124502] |
| old233_26_8_11 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [4124502]; throughput outlier (info): moves/s 6.3e+07 < 0.9 x group median 1.32e+08 |
| old233_26_8_11 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4124502] |
| old233_32_8_8 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3916884, 3920303] |
| old233_32_8_8 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3913481, 3916884] |
| old233_32_8_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3920303] |
| old233_32_8_8 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [3920303] |
| old233_32_8_8 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3910067, 3913481] |
| old233_32_8_8 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3930866, 3934262, 3934328] |
| old233_32_8_8 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3927070, 3930459, 3930866] |
| old233_32_8_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3923634] |
| old233_32_8_8 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [3920303, 3923634] |
| old233_32_8_8 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3923634, 3927070] |
| old233_32_8_8 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3934328, 3937679] |
| old233_32_8_8 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3937679, 3941099] |
| old233_32_8_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3944391] |
| old233_32_8_8 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [3934328] |
| old233_32_8_8 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3941099, 3944391] |
| old233_32_8_8 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3955053, 3958374, 3958543] |
| old233_32_8_8 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3951626, 3955053] |
| old233_32_8_8 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [3951626] |
| old233_32_8_8 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [3947833, 3951251, 3951626] |
| old233_32_8_8 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3944391, 3947833] |
| old233_32_8_8 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3965333, 3968653] |
| old233_32_8_8 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3958543, 3961925] |
| old233_32_8_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [3958543] |
| old233_32_8_8 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [3961925, 3965333] |
| old233_32_8_8 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3968653, 3972072] |
| old233_33_8_8 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3972072, 3975500] |
| old233_33_8_8 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3975500, 3978820] |
| old233_33_8_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3978820] |
| old233_33_8_8 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [3978820] |
| old233_33_8_8 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3972072] |
| old233_33_8_8 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3990529, 3993979, 3994061]; throughput outlier (info): moves/s 4.49e+06 < 0.9 x group median 5.97e+06 |
| old233_33_8_8 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3982254, 3985626, 3986066, 3986112, 3986138, 3986178, 3986192, 3986264, 3986386, 3986508, 3986597, 3986688, 3986800, 3986860, 3986900, 3987037, 3987067, 3987161, 3987187, 3987201] |
| old233_33_8_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3987201] |
| old233_33_8_8 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3987201, 3990529] |
| old233_33_8_8 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3978820, 3982254]; throughput outlier (info): moves/s 6.48e+06 < 0.9 x group median 7.21e+06 |
| old233_33_8_8 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3997497, 4000827, 4001379] |
| old233_33_8_8 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3994061, 3997497] |
| old233_33_8_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3994061] |
| old233_33_8_8 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [3994061] |
| old233_33_8_8 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4001379, 4004684] |
| old233_33_8_8 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4004684, 4008129] |
| old233_33_8_8 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4011472, 4014869] |
| old233_33_8_8 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [4011472] |
| old233_33_8_8 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [4004684] |
| old233_33_8_8 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4008129, 4011472] |
| old233_33_8_8 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4014869, 4018298]; throughput outlier (info): moves/s 4.49e+06 < 0.9 x group median 5.97e+06 |
| old233_33_8_8 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4018298, 4021601, 4021862] |
| old233_33_8_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [4021862] |
| old233_33_8_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [4025224, 4028644, 4028739] |
| old233_33_8_8 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4021862, 4025224]; throughput outlier (info): moves/s 5.92e+06 < 0.9 x group median 7.21e+06 |
| old233_34_8_8 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4032036, 4035459] |
| old233_34_8_8 | 1 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4038908, 4042271] |
| old233_34_8_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [4038908] |
| old233_34_8_8 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [4035459, 4038908] |
| old233_34_8_8 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4028739, 4032036]; throughput outlier (info): moves/s 3.02e+06 < 0.9 x group median 5.59e+06 |
| old233_34_8_8 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4045630, 4049060] |
| old233_34_8_8 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4042271, 4045630] |
| old233_34_8_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [4049592, 4053007] |
| old233_34_8_8 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [4053007, 4056424] |
| old233_34_8_8 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4049060, 4049592]; throughput outlier (info): moves/s 4.91e+06 < 0.9 x group median 5.59e+06 |
| old233_34_8_8 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4057606, 4060910] |
| old233_34_8_8 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4060910, 4064334] |
| old233_34_8_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [4060910] |
| old233_34_8_8 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [4056424, 4057606] |
| old233_34_8_8 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4064334, 4067752] |
| old233_34_8_8 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4067752, 4071067] |
| old233_34_8_8 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4077905, 4081283, 4081428] |
| old233_34_8_8 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [4074507, 4077905] |
| old233_34_8_8 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [4071067, 4074490, 4074507] |
| old233_34_8_8 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4077905] |
| old233_34_8_8 | 5 | dcore | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_34_8_8 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4084987, 4088406] |
| old233_34_8_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_34_8_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [4081428, 4084847, 4084987] |
| old233_34_8_8 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4088406, 4091710] |
| old233_36_10_7 | 1 | dcore | SUCCESS | unknown | CPU window 0.61s < 1s; compute PID [104017] does not match solver PIDs (PID namespace?) |
| old233_36_10_7 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.61s < 1s; compute PID [104017] does not match solver PIDs (PID namespace?) |
| old233_36_10_7 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [100715, 104017] |
| old233_36_10_7 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [104017] |
| old233_36_10_7 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [104017] |
| old233_36_10_7 | 2 | dcore | SUCCESS | interference | foreign GPU process(es) [104017] |
| old233_36_10_7 | 2 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [104017] |
| old233_36_10_7 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [104017, 108127] |
| old233_36_10_7 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [104017] |
| old233_36_10_7 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [104017] |
| old233_36_10_7 | 3 | dcore | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [118307] does not match solver PIDs (PID namespace?) |
| old233_36_10_7 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.97s < 1s; compute PID [111562] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 2.67e+07 < 0.9 x group median 3.25e+07 |
| old233_36_10_7 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [111562, 114892] |
| old233_36_10_7 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [108127, 111562]; throughput outlier (info): moves/s 3.58e+08 < 0.9 x group median 4.02e+08 |
| old233_36_10_7 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [114892, 118307]; throughput outlier (info): moves/s 4.55e+08 < 0.9 x group median 8.31e+08 |
| old233_36_10_7 | 4 | dcore | SUCCESS | interference | foreign GPU process(es) [121624]; throughput outlier (info): moves/s 3.24e+07 < 0.9 x group median 5.4e+07 |
| old233_36_10_7 | 4 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [121624] |
| old233_36_10_7 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [118307, 121624] |
| old233_36_10_7 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [121624] |
| old233_36_10_7 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [121624]; throughput outlier (info): moves/s 3.81e+08 < 0.9 x group median 8.31e+08 |
| old233_36_10_7 | 5 | dcore | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [125104] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 3.87e+07 < 0.9 x group median 5.4e+07 |
| old233_36_10_7 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.39s < 1s; compute PID [121624] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 2.39e+07 < 0.9 x group median 3.25e+07 |
| old233_36_10_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [121624, 125104] |
| old233_36_10_7 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [121624] |
| old233_36_10_7 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [125104] |
| old233_37_8_8 | 1 | dcore | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?) |
| old233_37_8_8 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?) |
| old233_37_8_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 1 | pt | SUCCESS | unknown | CPU window 0.63s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 3.62e+07 < 0.9 x group median 4.54e+07 |
| old233_37_8_8 | 1 | pt_dcore | SUCCESS | unknown | CPU window 0.63s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 3.58e+07 < 0.9 x group median 4.28e+07 |
| old233_37_8_8 | 2 | dcore | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?) |
| old233_37_8_8 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?) |
| old233_37_8_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 3 | dcore | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?) |
| old233_37_8_8 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?) |
| old233_37_8_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4091710]; throughput outlier (info): moves/s 1.1e+07 < 0.9 x group median 4.28e+07 |
| old233_37_8_8 | 4 | dcore | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?) |
| old233_37_8_8 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?) |
| old233_37_8_8 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 5 | dcore | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?) |
| old233_37_8_8 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4091710] does not match solver PIDs (PID namespace?) |
| old233_37_8_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_37_8_8 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_38_8_6 | 1 | dcore | SUCCESS | interference | foreign GPU process(es) [3513283] |
| old233_38_8_6 | 1 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [3513283]; throughput outlier (info): moves/s 2.58e+07 < 0.9 x group median 3.09e+07 |
| old233_38_8_6 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [3506443, 3509840] |
| old233_38_8_6 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [3509840, 3513283] |
| old233_38_8_6 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3506443]; throughput outlier (info): moves/s 2.66e+07 < 0.9 x group median 5.39e+07 |
| old233_38_8_6 | 2 | dcore | SUCCESS | interference | foreign GPU process(es) [3513283, 3516758] |
| old233_38_8_6 | 2 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [3513283]; throughput outlier (info): moves/s 2.7e+07 < 0.9 x group median 3.09e+07 |
| old233_38_8_6 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [3516758, 3520072] |
| old233_38_8_6 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [3516758] |
| old233_38_8_6 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3513283] |
| old233_38_8_6 | 3 | dcore | SUCCESS | interference | foreign GPU process(es) [3520072] |
| old233_38_8_6 | 3 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [3520072] |
| old233_38_8_6 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [3523523, 3526934] |
| old233_38_8_6 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [3520072] |
| old233_38_8_6 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3520072, 3523523]; throughput outlier (info): moves/s 1.07e+07 < 0.9 x group median 5.39e+07 |
| old233_38_8_6 | 4 | dcore | SUCCESS | interference | foreign GPU process(es) [3530254] |
| old233_38_8_6 | 4 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [3533704] |
| old233_38_8_6 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [3530254, 3533704] |
| old233_38_8_6 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [3526934, 3530254]; throughput outlier (info): moves/s 3.55e+08 < 0.9 x group median 4.22e+08 |
| old233_38_8_6 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3530254] |
| old233_38_8_6 | 5 | dcore | SUCCESS | interference | foreign GPU process(es) [3540475] |
| old233_38_8_6 | 5 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [3537147, 3540475] |
| old233_38_8_6 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [3533704, 3537147] |
| old233_38_8_6 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [3533704] |
| old233_38_8_6 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3540475, 3543888] |
| old233_43_10_8 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [224038, 227701]; throughput outlier (info): moves/s 2.12e+07 < 0.9 x group median 3.5e+07 |
| old233_43_10_8 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [227701, 231019] |
| old233_43_10_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [234462] |
| old233_43_10_8 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [231019, 234462] |
| old233_43_10_8 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [224038] |
| old233_43_10_8 | 2 | dcore | SUCCESS | interference | foreign GPU process(es) [234462] |
| old233_43_10_8 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [248422] |
| old233_43_10_8 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [244944, 248422] |
| old233_43_10_8 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [234462, 241594] |
| old233_43_10_8 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [241594, 244944]; throughput outlier (info): moves/s 1.64e+06 < 0.9 x group median 2.03e+06 |
| old233_43_10_8 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [248422, 253560, 255874] |
| old233_43_10_8 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [255874, 259174] |
| old233_43_10_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [248422] |
| old233_43_10_8 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [259174, 262605]; throughput outlier (info): moves/s 2.34e+08 < 0.9 x group median 3.28e+08 |
| old233_43_10_8 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [259174] |
| old233_43_10_8 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [272881] |
| old233_43_10_8 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [269453, 272881] |
| old233_43_10_8 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [272881, 278625] |
| old233_43_10_8 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [262605, 266143] |
| old233_43_10_8 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [266143, 269453]; throughput outlier (info): moves/s 1.32e+06 < 0.9 x group median 2.03e+06 |
| old233_43_10_8 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [278625, 282143] |
| old233_43_10_8 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [282143, 285494] |
| old233_43_10_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [278625] |
| old233_43_10_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [285494, 288889]; throughput outlier (info): moves/s 2.36e+08 < 0.9 x group median 3.28e+08 |
| old233_43_10_8 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [288889, 292294] |
| old233_45_10_6 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4138177, 4141612] |
| old233_45_10_6 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4124502, 4127891] |
| old233_45_10_6 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [4127891, 4131349] |
| old233_45_10_6 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [4134858, 4138177] |
| old233_45_10_6 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4131349, 4134858]; throughput outlier (info): moves/s 3.84e+08 < 0.9 x group median 5.58e+08 |
| old233_45_10_6 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4141612, 4145029] |
| old233_45_10_6 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4151990, 4155422] |
| old233_45_10_6 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [4155422, 4158731] |
| old233_45_10_6 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [4148366, 4151885, 4151990] |
| old233_45_10_6 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4145029, 4148366] |
| old233_45_10_6 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4165498, 4165959, 4167975] |
| old233_45_10_6 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4162228, 4165498] |
| old233_45_10_6 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [4170695, 4174134, 4174453, 4175730] |
| old233_45_10_6 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [4158731, 4162228] |
| old233_45_10_6 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4167975, 4170393, 4170695] |
| old233_45_10_6 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [4175730, 4179099]; throughput outlier (info): moves/s 2.96e+07 < 0.9 x group median 3.65e+07 |
| old233_45_10_6 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [4185965, 4189390] |
| old233_45_10_6 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [4179099, 4182643] |
| old233_45_10_6 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [4182643, 4185965]; throughput outlier (info): moves/s 5.64e+08 < 0.9 x group median 1.05e+09 |
| old233_45_10_6 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4189390, 4192820] |
| old233_45_10_6 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [5702, 9281] |
| old233_45_10_6 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [2283, 4192820] |
| old233_45_10_6 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [9281, 12601] |
| old233_45_10_6 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [12601, 16029] |
| old233_45_10_6 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [2283, 5702] |
| old233_45_8_8 | 1 | dcore | SUCCESS | interference | foreign GPU process(es) [4095646] |
| old233_45_8_8 | 1 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4091710] |
| old233_45_8_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [4095646] |
| old233_45_8_8 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [4091710, 4095431, 4095554, 4095646] |
| old233_45_8_8 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4095646, 4099082] |
| old233_45_8_8 | 2 | dcore | SUCCESS | interference | foreign GPU process(es) [4102513]; throughput outlier (info): moves/s 6.05e+06 < 0.9 x group median 1.33e+07 |
| old233_45_8_8 | 2 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4103698] |
| old233_45_8_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [4099082] |
| old233_45_8_8 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [4099082, 4102513] |
| old233_45_8_8 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4103698, 4107081]; throughput outlier (info): moves/s 4.47e+06 < 0.9 x group median 1.47e+07 |
| old233_45_8_8 | 3 | dcore | SUCCESS | interference | foreign GPU process(es) [4110454] |
| old233_45_8_8 | 3 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4110454] |
| old233_45_8_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [4110454] |
| old233_45_8_8 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [4107081, 4110454] |
| old233_45_8_8 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [4110454, 4113909] |
| old233_45_8_8 | 4 | dcore | SUCCESS | interference | foreign GPU process(es) [4113909]; throughput outlier (info): moves/s 6.47e+06 < 0.9 x group median 1.33e+07 |
| old233_45_8_8 | 4 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4113909] |
| old233_45_8_8 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [4113909] |
| old233_45_8_8 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [4113909] |
| old233_45_8_8 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4113909] |
| old233_45_8_8 | 5 | dcore | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_45_8_8 | 5 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_45_8_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_45_8_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [4113909, 4117248, 4117621, 4118182] |
| old233_45_8_8 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [4118182, 4120648] |
| old233_46_10_7 | 1 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [125104] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [128563] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [125104, 128563] |
| old233_46_10_7 | 1 | pt | SUCCESS | unknown | CPU window 0.30s < 1s; compute PID [125104] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [125104]; throughput outlier (info): moves/s 1.51e+06 < 0.9 x group median 5.25e+06 |
| old233_46_10_7 | 2 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [131912] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [131912] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [128563, 131912] |
| old233_46_10_7 | 2 | pt | SUCCESS | unknown | CPU window 0.16s < 1s; compute PID [131912] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 1.12e+08 < 0.9 x group median 2.54e+08 |
| old233_46_10_7 | 2 | pt_dcore | SUCCESS | unknown | CPU window 0.14s < 1s; compute PID [131912] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 3 | dcore | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [131912] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.22s < 1s; compute PID [131912] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [131912, 135399] |
| old233_46_10_7 | 3 | pt | SUCCESS | unknown | CPU window 0.57s < 1s; compute PID [135399] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [131912] |
| old233_46_10_7 | 4 | dcore | SUCCESS | unknown | CPU window 0.27s < 1s; compute PID [138738] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 2e+07 < 0.9 x group median 2.32e+07 |
| old233_46_10_7 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [135399] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [135399, 138738] |
| old233_46_10_7 | 4 | pt | SUCCESS | unknown | CPU window 0.24s < 1s; compute PID [135399] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 1.3e+08 < 0.9 x group median 2.54e+08 |
| old233_46_10_7 | 4 | pt_dcore | SUCCESS | unknown | CPU window 0.14s < 1s; compute PID [138738] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 5 | dcore | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [142180] does not match solver PIDs (PID namespace?); throughput outlier (info): moves/s 1.31e+07 < 0.9 x group median 2.32e+07 |
| old233_46_10_7 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [142180] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [138738, 142180] |
| old233_46_10_7 | 5 | pt | SUCCESS | unknown | CPU window 0.26s < 1s; compute PID [138738] does not match solver PIDs (PID namespace?) |
| old233_46_10_7 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [142180, 145609]; throughput outlier (info): moves/s 3.27e+06 < 0.9 x group median 5.25e+06 |
| old233_46_8_7 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3550624, 3553912] |
| old233_46_8_7 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3557349, 3560748]; throughput outlier (info): moves/s 1.37e+07 < 0.9 x group median 2.48e+07 |
| old233_46_8_7 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [3553912, 3557349] |
| old233_46_8_7 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [3543888, 3547202] |
| old233_46_8_7 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3547202, 3550624] |
| old233_46_8_7 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3560748, 3564087] |
| old233_46_8_7 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3567522, 3570907] |
| old233_46_8_7 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [3564087, 3567522] |
| old233_46_8_7 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3570907, 3574235]; throughput outlier (info): moves/s 7.19e+07 < 0.9 x group median 8.57e+07 |
| old233_46_8_7 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3570907] |
| old233_46_8_7 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3574235, 3577655]; throughput outlier (info): moves/s 3.67e+06 < 0.9 x group median 4.12e+06 |
| old233_46_8_7 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3584384, 3587813] |
| old233_46_8_7 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [3580964, 3584384] |
| old233_46_8_7 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [3587813, 3591228, 3591276, 3591324, 3591372, 3591418, 3591444]; throughput outlier (info): moves/s 6.4e+07 < 0.9 x group median 8.57e+07 |
| old233_46_8_7 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3577655, 3580964] |
| old233_46_8_7 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3605740, 3609065] |
| old233_46_8_7 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3598313, 3601683] |
| old233_46_8_7 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [3591444, 3594880] |
| old233_46_8_7 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [3594880, 3598313] |
| old233_46_8_7 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3601683, 3605099, 3605740] |
| old233_46_8_7 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3616238, 3619625] |
| old233_46_8_7 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3622976, 3626375]; throughput outlier (info): moves/s 1.97e+07 < 0.9 x group median 2.48e+07 |
| old233_46_8_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [3612574, 3615975, 3616238] |
| old233_46_8_7 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [3619625, 3622976] |
| old233_46_8_7 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3609065, 3612574] |
| old233_46_8_8 | 1 | dcore | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_46_8_8 | 1 | pt | SUCCESS | unknown | CPU window 0.49s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 1 | pt_dcore | SUCCESS | unknown | CPU window 0.49s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 2 | dcore | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_46_8_8 | 2 | pt | SUCCESS | unknown | CPU window 0.49s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 2 | pt_dcore | SUCCESS | unknown | CPU window 0.49s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 3 | dcore | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_46_8_8 | 3 | pt | SUCCESS | unknown | CPU window 0.49s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 3 | pt_dcore | SUCCESS | unknown | CPU window 0.49s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 4 | dcore | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.53s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_46_8_8 | 4 | pt | SUCCESS | unknown | CPU window 0.49s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 4 | pt_dcore | SUCCESS | unknown | CPU window 0.47s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 5 | dcore | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.51s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_46_8_8 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [4120648] |
| old233_46_8_8 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [4120648]; CPU window 0.47s < 1s |
| old233_46_8_8 | 5 | pt_dcore | SUCCESS | unknown | CPU window 0.49s < 1s; compute PID [4120648] does not match solver PIDs (PID namespace?) |
| old233_47_8_8 | 1 | dcore | SUCCESS | unknown | CPU window 0.87s < 1s; process sampler saw no compute process, not even the solver |
| old233_47_8_8 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.89s < 1s; process sampler saw no compute process, not even the solver |
| old233_47_8_8 | 2 | dcore | SUCCESS | unknown | CPU window 0.91s < 1s; process sampler saw no compute process, not even the solver |
| old233_47_8_8 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.91s < 1s; process sampler saw no compute process, not even the solver |
| old233_47_8_8 | 3 | dcore | SUCCESS | unknown | CPU window 0.91s < 1s; process sampler saw no compute process, not even the solver |
| old233_47_8_8 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.91s < 1s; process sampler saw no compute process, not even the solver |
| old233_47_8_8 | 4 | dcore | SUCCESS | unknown | CPU window 0.89s < 1s; process sampler saw no compute process, not even the solver |
| old233_47_8_8 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.91s < 1s; process sampler saw no compute process, not even the solver |
| old233_47_8_8 | 5 | dcore | SUCCESS | unknown | CPU window 0.87s < 1s; process sampler saw no compute process, not even the solver |
| old233_47_8_8 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.93s < 1s; process sampler saw no compute process, not even the solver |
| old233_51_10_7 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [148943, 152359] |
| old233_51_10_7 | 1 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [159177] |
| old233_51_10_7 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [145609, 148943] |
| old233_51_10_7 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [155812, 159177] |
| old233_51_10_7 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [152359, 155812]; throughput outlier (info): moves/s 4.46e+07 < 0.9 x group median 7.12e+07 |
| old233_51_10_7 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [169373, 172821] |
| old233_51_10_7 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [162625, 165958] |
| old233_51_10_7 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [172821, 176153] |
| old233_51_10_7 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [159177, 162625] |
| old233_51_10_7 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [165958, 169373] |
| old233_51_10_7 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [179569, 182954] |
| old233_51_10_7 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [183262, 186551] |
| old233_51_10_7 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [186551, 190000] |
| old233_51_10_7 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [176153, 179569] |
| old233_51_10_7 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [182954, 183262]; throughput outlier (info): moves/s 1.11e+07 < 0.9 x group median 7.12e+07 |
| old233_51_10_7 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [204241, 207684]; throughput outlier (info): moves/s 4.23e+06 < 0.9 x group median 1.97e+07 |
| old233_51_10_7 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [200906, 204241] |
| old233_51_10_7 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [197521, 200906] |
| old233_51_10_7 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [193759, 197143, 197521]; throughput outlier (info): moves/s 2.93e+08 < 0.9 x group median 4.87e+08 |
| old233_51_10_7 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [190000, 193384, 193759] |
| old233_51_10_7 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [210988, 213715]; throughput outlier (info): moves/s 5.08e+06 < 0.9 x group median 1.97e+07 |
| old233_51_10_7 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [207684, 210988]; throughput outlier (info): moves/s 2.61e+07 < 0.9 x group median 4.13e+07 |
| old233_51_10_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [220702, 224038] |
| old233_51_10_7 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [217289, 220702]; throughput outlier (info): moves/s 2.79e+08 < 0.9 x group median 4.87e+08 |
| old233_51_10_7 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [213715, 217136, 217289] |
| old233_53_8_7 | 1 | dcore | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3626375] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 1 | gpu_tabu | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3626375] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3626375] |
| old233_53_8_7 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [3626375] |
| old233_53_8_7 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3626375] |
| old233_53_8_7 | 2 | dcore | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3630370] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 2 | gpu_tabu | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3630370] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3626375, 3629753, 3630370] |
| old233_53_8_7 | 2 | pt | SUCCESS | interference | foreign GPU process(es) [3630370] |
| old233_53_8_7 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3626375] |
| old233_53_8_7 | 3 | dcore | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3630370] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 3 | gpu_tabu | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3630370] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3630370] |
| old233_53_8_7 | 3 | pt | SUCCESS | interference | foreign GPU process(es) [3630370] |
| old233_53_8_7 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3630370]; throughput outlier (info): moves/s 5.26e+06 < 0.9 x group median 2.88e+07 |
| old233_53_8_7 | 4 | dcore | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3630370] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3630370] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [3630370] |
| old233_53_8_7 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [3630370] |
| old233_53_8_7 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3630370] |
| old233_53_8_7 | 5 | dcore | SUCCESS | unknown | CPU window 0.67s < 1s; compute PID [3630370] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 5 | gpu_tabu | SUCCESS | unknown | CPU window 0.37s < 1s; compute PID [3633914] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [3630370, 3633914] |
| old233_53_8_7 | 5 | pt | SUCCESS | unknown | CPU window 0.45s < 1s; compute PID [3633914] does not match solver PIDs (PID namespace?) |
| old233_53_8_7 | 5 | pt_dcore | SUCCESS | unknown | CPU window 0.43s < 1s; compute PID [3633914] does not match solver PIDs (PID namespace?) |
| old233_56_8_7 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3644790, 3648231] |
| old233_56_8_7 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3637266, 3640696] |
| old233_56_8_7 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [3640696, 3644101] |
| old233_56_8_7 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [3633914, 3637266] |
| old233_56_8_7 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3644101, 3644790]; throughput outlier (info): moves/s 2.55e+06 < 0.9 x group median 3.14e+06 |
| old233_56_8_7 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3659323, 3662644] |
| old233_56_8_7 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3651530, 3654948, 3655837] |
| old233_56_8_7 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [3655837, 3659323] |
| old233_56_8_7 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3648231, 3651530]; throughput outlier (info): moves/s 3.04e+07 < 0.9 x group median 6.31e+07 |
| old233_56_8_7 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3662644, 3665120] |
| old233_56_8_7 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3671945, 3675369]; throughput outlier (info): moves/s 3.63e+06 < 0.9 x group median 7.63e+06 |
| old233_56_8_7 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3675369, 3678771] |
| old233_56_8_7 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [3678771, 3682106] |
| old233_56_8_7 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [3665120, 3668406] |
| old233_56_8_7 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3668406, 3671945] |
| old233_56_8_7 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3697401, 3700738] |
| old233_56_8_7 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3695260, 3697401] |
| old233_56_8_7 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [3685528, 3688893, 3691240, 3691834] |
| old233_56_8_7 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [3682106, 3685528] |
| old233_56_8_7 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3691834, 3695260] |
| old233_56_8_7 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3700738, 3704141]; throughput outlier (info): moves/s 6.19e+06 < 0.9 x group median 7.63e+06 |
| old233_56_8_7 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3712758, 3716198] |
| old233_56_8_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [3709339, 3712758] |
| old233_56_8_7 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [3704141, 3707444]; throughput outlier (info): moves/s 3.1e+07 < 0.9 x group median 6.31e+07 |
| old233_56_8_7 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3707444, 3709339] |
| old233_57_8_7 | 1 | dcore | SUCCESS | interference | foreign GPU process(es) [3719532] |
| old233_57_8_7 | 1 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [3719532]; throughput outlier (info): moves/s 8.29e+06 < 0.9 x group median 1.06e+07 |
| old233_57_8_7 | 1 | lns | SUCCESS | interference | foreign GPU process(es) [3716198, 3719532] |
| old233_57_8_7 | 1 | pt | SUCCESS | interference | foreign GPU process(es) [3716198]; throughput outlier (info): moves/s 2.8e+07 < 0.9 x group median 3.68e+07 |
| old233_57_8_7 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3719532] |
| old233_57_8_7 | 2 | dcore | SUCCESS | interference | foreign GPU process(es) [3722998] |
| old233_57_8_7 | 2 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [3726410] |
| old233_57_8_7 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [3719532, 3722998] |
| old233_57_8_7 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3722998, 3726410] |
| old233_57_8_7 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3726410]; throughput outlier (info): moves/s 2.92e+06 < 0.9 x group median 9.78e+06 |
| old233_57_8_7 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3733825, 3737174, 3737188, 3737265, 3737291, 3737349, 3737375, 3737411, 3737495, 3737521, 3737589, 3738514, 3738532, 3738548, 3738600]; throughput outlier (info): moves/s 3.05e+06 < 0.9 x group median 7.27e+06 |
| old233_57_8_7 | 3 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [3733825]; throughput outlier (info): moves/s 8.28e+06 < 0.9 x group median 1.06e+07 |
| old233_57_8_7 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [3726410, 3729873] |
| old233_57_8_7 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [3729873, 3730432] |
| old233_57_8_7 | 3 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3730432, 3733825]; throughput outlier (info): moves/s 6.59e+06 < 0.9 x group median 9.78e+06 |
| old233_57_8_7 | 4 | dcore | SUCCESS | unknown | CPU window 0.47s < 1s; compute PID [3738600] does not match solver PIDs (PID namespace?) |
| old233_57_8_7 | 4 | gpu_tabu | SUCCESS | unknown | CPU window 0.47s < 1s; compute PID [3738600] does not match solver PIDs (PID namespace?) |
| old233_57_8_7 | 4 | lns | SUCCESS | interference | foreign GPU process(es) [3738600] |
| old233_57_8_7 | 4 | pt | SUCCESS | interference | foreign GPU process(es) [3739944, 3739978] |
| old233_57_8_7 | 4 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3738600, 3739827, 3739845, 3739863] |
| old233_57_8_7 | 5 | dcore | SUCCESS | interference | foreign GPU process(es) [3740316] |
| old233_57_8_7 | 5 | gpu_tabu | SUCCESS | interference | foreign GPU process(es) [3739978, 3740316] |
| old233_57_8_7 | 5 | lns | SUCCESS | interference | foreign GPU process(es) [3739978] |
| old233_57_8_7 | 5 | pt | SUCCESS | interference | foreign GPU process(es) [3740316]; throughput outlier (info): moves/s 2.65e+07 < 0.9 x group median 3.68e+07 |
| old233_57_8_7 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [3740316] |
| old233_58_10_6 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [22784, 26188] |
| old233_58_10_6 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [16029, 19395]; throughput outlier (info): moves/s 2.8e+07 < 0.9 x group median 3.13e+07 |
| old233_58_10_6 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [29511, 32929] |
| old233_58_10_6 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [19395, 22784] |
| old233_58_10_6 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [26188, 29511] |
| old233_58_10_6 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [39663, 43087] |
| old233_58_10_6 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [36327, 39663] |
| old233_58_10_6 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [46474, 49825] |
| old233_58_10_6 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [32929, 36327] |
| old233_58_10_6 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [43087, 46474]; throughput outlier (info): moves/s 1.29e+07 < 0.9 x group median 1.43e+08 |
| old233_58_10_6 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [63391, 66709] |
| old233_58_10_6 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [59992, 63391]; throughput outlier (info): moves/s 2.59e+07 < 0.9 x group median 3.13e+07 |
| old233_58_10_6 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [49825, 53259] |
| old233_58_10_6 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [53259, 56557] |
| old233_58_10_6 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [56557, 59992] |
| old233_58_10_6 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [70139, 73541] |
| old233_58_10_6 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [73541, 76894] |
| old233_58_10_6 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [80335, 83656] |
| old233_58_10_6 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [66709, 70139] |
| old233_58_10_6 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [76894, 80335]; throughput outlier (info): moves/s 8.6e+06 < 0.9 x group median 1.43e+08 |
| old233_58_10_6 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [83656, 87057] |
| old233_58_10_6 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [97288, 100715] |
| old233_58_10_6 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [87057, 90486] |
| old233_58_10_6 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [93863, 97288] |
| old233_58_10_6 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [90486, 93863] |
| old233_58_8_7 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3740316, 3743781, 3743801] |
| old233_58_8_7 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3754232, 3757672]; throughput outlier (info): moves/s 8.11e+06 < 0.9 x group median 9.33e+06 |
| old233_58_8_7 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [3743801, 3744741, 3745721, 3745789, 3745807, 3745958, 3746122, 3746220, 3746251, 3746285, 3746303, 3746347, 3747185, 3747297, 3747434, 3747638, 3747672, 3747708, 3747780, 3747883] |
| old233_58_8_7 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [3750909, 3754232] |
| old233_58_8_7 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3747883, 3748323, 3748387, 3748988, 3749031, 3749053, 3749075, 3749614, 3749708, 3750206, 3750248, 3750270, 3750292, 3750314, 3750885, 3750909] |
| old233_58_8_7 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3760193, 3763536] |
| old233_58_8_7 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3766955, 3770368] |
| old233_58_8_7 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [3770368, 3772956] |
| old233_58_8_7 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3757672, 3760193] |
| old233_58_8_7 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3763536, 3766955]; throughput outlier (info): moves/s 2.21e+07 < 0.9 x group median 2.54e+07 |
| old233_58_8_7 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3772956, 3776374] |
| old233_58_8_7 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3776374, 3779801] |
| old233_58_8_7 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [3783184, 3786606] |
| old233_58_8_7 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [3779801, 3783184] |
| old233_58_8_7 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3786606, 3790023]; throughput outlier (info): moves/s 2.15e+07 < 0.9 x group median 2.54e+07 |
| old233_58_8_7 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3794629, 3797984] |
| old233_58_8_7 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3801403, 3804722] |
| old233_58_8_7 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [3790023, 3793367, 3794629] |
| old233_58_8_7 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [3804722, 3808146] |
| old233_58_8_7 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3797984, 3801403] |
| old233_58_8_7 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3811550, 3814890] |
| old233_58_8_7 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3814890, 3818368] |
| old233_58_8_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [3821701, 3825108] |
| old233_58_8_7 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [3808146, 3811550]; throughput outlier (info): moves/s 2.57e+07 < 0.9 x group median 3.39e+07 |
| old233_58_8_7 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3818368, 3821701] |
| old233_59_8_7 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3831875, 3835307]; throughput outlier (info): moves/s 5.4e+06 < 0.9 x group median 6.8e+06 |
| old233_59_8_7 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3825108, 3828558] |
| old233_59_8_7 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [3838693, 3842283] |
| old233_59_8_7 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [3835307, 3838693] |
| old233_59_8_7 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3828558, 3831875] |
| old233_59_8_7 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3855870, 3859178] |
| old233_59_8_7 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3852431, 3855870] |
| old233_59_8_7 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [3842283, 3845696] |
| old233_59_8_7 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [3849018, 3852431] |
| old233_59_8_7 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3845696, 3849018] |
| old233_59_8_7 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3859178, 3862598]; throughput outlier (info): moves/s 5.44e+06 < 0.9 x group median 6.8e+06 |
| old233_59_8_7 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3866026, 3869332] |
| old233_59_8_7 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [3862598, 3866026] |
| old233_59_8_7 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [3869332, 3872752] |
| old233_59_8_7 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3872752, 3876051] |
| old233_59_8_7 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3886222, 3889640] |
| old233_59_8_7 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3882922, 3886222] |
| old233_59_8_7 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [3876051, 3879500] |
| old233_59_8_7 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [3879500, 3882922] |
| old233_59_8_7 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3889640, 3893060] |
| old233_59_8_7 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [3906542, 3910067] |
| old233_59_8_7 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [3899799, 3903208] |
| old233_59_8_7 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [3896379, 3899799] |
| old233_59_8_7 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [3893060, 3896379] |
| old233_59_8_7 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [3903208, 3906542] |
| old233_61_10_8 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [295704, 299186] |
| old233_61_10_8 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [299186, 302575]; throughput outlier (info): moves/s 1.05e+07 < 0.9 x group median 1.48e+07 |
| old233_61_10_8 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [292294, 295704] |
| old233_61_10_8 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [302575, 305924] |
| old233_61_10_8 | 1 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [292294] |
| old233_61_10_8 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [321422, 324931] |
| old233_61_10_8 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [318110, 321422]; throughput outlier (info): moves/s 1.11e+07 < 0.9 x group median 1.48e+07 |
| old233_61_10_8 | 2 | lns | NOT_FOUND | interference | foreign GPU process(es) [311061, 314572] |
| old233_61_10_8 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [314572, 318110] |
| old233_61_10_8 | 2 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [305924, 311061] |
| old233_61_10_8 | 3 | dcore | NOT_FOUND | interference | foreign GPU process(es) [331683, 332513]; throughput outlier (info): moves/s 3.51e+06 < 0.9 x group median 5.01e+06 |
| old233_61_10_8 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [342986, 346398] |
| old233_61_10_8 | 3 | lns | NOT_FOUND | interference | foreign GPU process(es) [332513, 335915, 336283, 339673, 342986] |
| old233_61_10_8 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [328328, 331683]; throughput outlier (info): moves/s 4.22e+07 < 0.9 x group median 5.95e+07 |
| old233_61_10_8 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [324931, 328328] |
| old233_61_10_8 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [349728, 353146]; throughput outlier (info): moves/s 4.06e+06 < 0.9 x group median 5.01e+06 |
| old233_61_10_8 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [356449, 359884] |
| old233_61_10_8 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [359884, 363285, 363725] |
| old233_61_10_8 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [346398, 349728] |
| old233_61_10_8 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [353146, 356449]; throughput outlier (info): moves/s 3.75e+06 < 0.9 x group median 4.53e+06 |
| old233_61_10_8 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [373857, 377306] |
| old233_61_10_8 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [367154, 370507] |
| old233_61_10_8 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [377306, 380606, 382198] |
| old233_61_10_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [363725, 367154] |
| old233_61_10_8 | 5 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [370507, 373857] |
| old233_62_10_8 | 1 | dcore | NOT_FOUND | interference | foreign GPU process(es) [403467, 404767]; throughput outlier (info): moves/s 7.09e+06 < 0.9 x group median 8.12e+06 |
| old233_62_10_8 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [400113, 403431] |
| old233_62_10_8 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [385602, 388940, 392346, 392562, 395936, 396632, 396648] |
| old233_62_10_8 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [396648, 400097, 400113] |
| old233_62_10_8 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [382198, 385602] |
| old233_62_10_8 | 2 | dcore | NOT_FOUND | interference | foreign GPU process(es) [408088, 411549, 411580, 411736, 411762]; throughput outlier (info): moves/s 3.9e+06 < 0.9 x group median 8.12e+06 |
| old233_62_10_8 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [414411, 417807] |
| old233_62_10_8 | 2 | lns | SUCCESS | interference | foreign GPU process(es) [417807, 421198, 421276, 421298] |
| old233_62_10_8 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [404767, 408088] |
| old233_62_10_8 | 2 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [411762, 414382, 414411] |
| old233_62_10_8 | 3 | dcore | SUCCESS | interference | foreign GPU process(es) [424724] |
| old233_62_10_8 | 3 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [428102, 431474, 431690, 431841, 432379, 432463, 432611] |
| old233_62_10_8 | 3 | lns | SUCCESS | interference | foreign GPU process(es) [432611, 433085, 433141, 433197, 433223, 433340, 433389, 433415, 433488, 433690, 433952, 434035, 434111, 434267, 435380, 435609, 435692, 435795] |
| old233_62_10_8 | 3 | pt | NOT_FOUND | interference | foreign GPU process(es) [421298, 424724] |
| old233_62_10_8 | 3 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [424724, 428102]; throughput outlier (info): moves/s 8.35e+06 < 0.9 x group median 1.77e+07 |
| old233_62_10_8 | 4 | dcore | NOT_FOUND | interference | foreign GPU process(es) [435795, 436240, 436464, 436500, 437187, 437223, 437862, 438188, 438654, 438690] |
| old233_62_10_8 | 4 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [440894, 444199, 444923, 445463, 446097]; throughput outlier (info): moves/s 1.09e+07 < 0.9 x group median 1.46e+07 |
| old233_62_10_8 | 4 | lns | NOT_FOUND | interference | foreign GPU process(es) [449546, 452898, 453042, 453126, 456434] |
| old233_62_10_8 | 4 | pt | NOT_FOUND | interference | foreign GPU process(es) [439404, 439440, 439539, 440090, 440749, 440894]; throughput outlier (info): moves/s 4.73e+07 < 0.9 x group median 6.09e+07 |
| old233_62_10_8 | 4 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [446097, 449546]; throughput outlier (info): moves/s 1.5e+07 < 0.9 x group median 1.77e+07 |
| old233_62_10_8 | 5 | dcore | NOT_FOUND | interference | foreign GPU process(es) [456434, 459881] |
| old233_62_10_8 | 5 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [461487, 462564, 462660] |
| old233_62_10_8 | 5 | lns | NOT_FOUND | interference | foreign GPU process(es) [466666, 468818, 469003] |
| old233_62_10_8 | 5 | pt | NOT_FOUND | interference | foreign GPU process(es) [462660, 465592, 465673, 466570, 466666] |
| old233_62_10_8 | 5 | pt_dcore | SUCCESS | interference | foreign GPU process(es) [456434] |
| old233_63_10_8 | 1 | dcore | SUCCESS | interference | foreign GPU process(es) [475883, 478509]; throughput outlier (info): moves/s 5.12e+06 < 0.9 x group median 8.98e+06 |
| old233_63_10_8 | 1 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [482721, 486137]; throughput outlier (info): moves/s 1.53e+07 < 0.9 x group median 1.78e+07 |
| old233_63_10_8 | 1 | lns | NOT_FOUND | interference | foreign GPU process(es) [478509, 481847, 481922, 482721] |
| old233_63_10_8 | 1 | pt | NOT_FOUND | interference | foreign GPU process(es) [472383, 475785, 475883]; throughput outlier (info): moves/s 4.34e+07 < 0.9 x group median 7.4e+07 |
| old233_63_10_8 | 1 | pt_dcore | NOT_FOUND | interference | foreign GPU process(es) [469003, 472383]; throughput outlier (info): moves/s 7.89e+06 < 0.9 x group median 1.43e+07 |
| old233_63_10_8 | 2 | dcore | SUCCESS | interference | foreign GPU process(es) [489449]; throughput outlier (info): moves/s 4.54e+06 < 0.9 x group median 8.98e+06 |
| old233_63_10_8 | 2 | gpu_tabu | NOT_FOUND | interference | foreign GPU process(es) [489449, 492893, 492986]; throughput outlier (info): moves/s 1.27e+07 < 0.9 x group median 1.78e+07 |
| old233_63_10_8 | 2 | pt | NOT_FOUND | interference | foreign GPU process(es) [486137, 489449]; throughput outlier (info): moves/s 3.56e+07 < 0.9 x group median 7.4e+07 |
| old233_63_10_8 | 5 | dcore | SUCCESS | interference | foreign CPU load 13% on SMT siblings [3] of assigned cores |

Raw commands, CPU affinity and every attempt are retained in results.jsonl and each trial/result.json.
Machine, binary/source hashes, fixed inputs, plan and upstream revision are retained in provenance.json.
