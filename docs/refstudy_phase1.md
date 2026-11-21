# Reference study phase 1: aggregate summary

Reference set: n = 54 vertical short videos (source platform TikTok; our target is YouTube Shorts).
Aggregate numbers only. Measured by `scripts/refstudy/metrics.py`; no frames, titles or creator data here.

## Distributions (reference median, IQR) and our films

| metric | median | IQR | ours mean | gap / IQR |
|---|---|---|---|---|
| hook.first_event_s | 2.25 | 0.1 to 4.52 | 0.133 | 0.48 |
| hook.first_text_s | 0 | 0 to 0 | 0.75 | inf |
| cuts.cuts_per_min | 6.58 | 2.08 to 9.26 | 5.92 | 0.09 |
| cuts.shot_len_median | 6.67 | 4.8 to 17 | 8.12 | 0.12 |
| cuts.share_in_shots_over_4s | 0.938 | 0.863 to 1 | 0.862 | 0.56 |
| events.events_per_10s_median | 2.75 | 2 to 3.88 | 21 | 9.73 |
| events.longest_event_gap_s | 15.1 | 10.3 to 19.8 | 7.12 | 0.84 |
| events.hold_share_over_2_5s | 0 | 0 to 0.0363 | 0 | 0.00 |
| events.changed_frac_median | 0.0515 | 0.0187 to 0.11 | 0.0527 | 0.01 |
| camera.pan_share | 0.0279 | 0.0137 to 0.0622 | 0.0232 | 0.10 |
| camera.zoom_share | 0.22 | 0.111 to 0.382 | 0.0912 | 0.48 |
| camera.static_share | 0.724 | 0.56 to 0.875 | 0.886 | 0.51 |
| camera.parallax_ratio_moving | 3.44 | 2.7 to 4.78 | 4.6 | 0.56 |
| animation.unique_frame_frac | 0.773 | 0.535 to 0.913 | 0.683 | 0.24 |
| animation.animation_fps | 30 | 30 to 30 | 18 | inf |
| style.grid_logical_width | 90 | 38 to 288 | 135 | 0.18 |
| style.antialias_share | 0.344 | 0.294 to 0.381 | 0.0355 | 3.56 |
| style.flat_share | 0.661 | 0.548 to 0.784 | 0.818 | 0.66 |
| style.dither_checker_share | 0.000204 | 3.02e-05 to 0.000417 | 0 | 0.53 |
| colour.mean_saturation | 0.595 | 0.513 to 0.659 | 0.376 | 1.50 |
| colour.warm_cool_ratio | 0.214 | 0.0503 to 0.56 | 1.05 | 1.63 |
| colour.distinct_colours_per_frame | 98 | 77.1 to 128 | 39 | 1.17 |
| colour.palette_chroma_mean | 17 | 12.9 to 19.8 | 20.3 | 0.47 |
| colour.palette_drift_median | 0.374 | 0.256 to 0.461 | 0.279 | 0.46 |
| light.lum_top | 0.131 | 0.0902 to 0.212 | 0.244 | 0.93 |
| light.lum_mid | 0.277 | 0.195 to 0.34 | 0.481 | 1.42 |
| light.lum_bot | 0.245 | 0.183 to 0.298 | 0.445 | 1.73 |
| light.vignette | 0.412 | 0.296 to 0.598 | 0.477 | 0.22 |
| light.glow | 0.0882 | 0.0587 to 0.103 | -0.00639 | 2.13 |
| light.outline_share | 0.0294 | 0.0204 to 0.0376 | 0.0747 | 2.64 |
| light.value_range | 0.749 | 0.682 to 0.823 | 0.769 | 0.14 |
| light.shadow_p2 | 0.0216 | 0.00784 to 0.0382 | 0.0804 | 1.94 |
| light.highlight_p98 | 0.793 | 0.729 to 0.851 | 0.867 | 0.60 |
| text.text_present_share | 0.957 | 0.786 to 1 | 0.918 | 0.18 |
| text.text_area_share | 0.0411 | 0.0281 to 0.048 | 0.039 | 0.11 |
| text.text_pos_top | 0.903 | 0.855 to 0.929 | 0.806 | 1.32 |
| text.text_pos_bottom | 0.0291 | 0.0116 to 0.0434 | 0.0949 | 2.07 |
| text.chars_on_screen | 38.9 | 24.4 to 49.9 | 25.5 | 0.52 |
| text.text_changes_per_10s | 2.6 | 2.35 to 2.94 | 3.74 | 1.93 |
| text.text_height_px540 | 29 | 27.2 to 31 | 32 | 0.80 |
| loop.loop_ssim | 0.872 | 0.706 to 0.939 | 0.646 | 0.97 |

Style class counts (heuristic): {'pixel': 43, 'hybrid': 11}
Speech in a 20 s excerpt: {'False': 54}
Clusters: k = 3 (silhouette k3=0.17, k4=0.18, k5=0.15, k6=0.11)

Exploratory; n is small and correlations with views are hypotheses to test, not rules.
