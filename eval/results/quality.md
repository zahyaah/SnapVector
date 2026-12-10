# Mask quality predictor

Trained on 1800 predictions from 600 images, tested on 150 predictions from 150 other images.

| Predictor | CV MAE (train) | Eval MAE [95% CI] | Eval Spearman [95% CI] | ECE |
|---|---|---|---|---|
| lightgbm | 0.0698 | 0.0692 [0.0561, 0.0850] | 0.809 [0.739, 0.857] | 0.0184 |
| ridge | 0.0792 | 0.0754 [0.0628, 0.0928] | 0.744 [0.648, 0.824] | 0.0117 |
| sam_score_calibrated | 0.0905 | 0.0887 [0.0740, 0.1069] | 0.645 [0.519, 0.747] | 0.0154 |
| sam_score_raw | 0.1418 | 0.1389 [0.1167, 0.1641] | 0.645 [0.519, 0.747] | 0.1376 |

## Flagging bad masks (true IoU < 0.5), shipped model: lightgbm

| Flag if predicted below | Flagged | Precision | Recall |
|---|---|---|---|
| 0.50 | 4 | 0.75 | 0.30 |
| 0.60 | 10 | 0.60 | 0.60 |
| 0.70 | 20 | 0.35 | 0.70 |
| 0.80 | 44 | 0.20 | 0.90 |
| 0.90 | 118 | 0.08 | 1.00 |
| 0.53 | 5 | 0.60 | 0.30 |

The app uses 0.53 (the last row), chosen on train cross-validation.

![Calibration](calibration.png)
