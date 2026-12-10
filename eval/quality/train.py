"""Trains the mask quality predictor and reports it on the 150 eval instances.

Training rows: the browser models on the train split (600 images disjoint from eval,
three loop variants each). Hyperparameters, the shipped model and the warning threshold
are all chosen by image-grouped cross-validation on the train rows only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402
from sklearn.linear_model import LinearRegression, Ridge  # noqa: E402
from sklearn.model_selection import GroupKFold  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import CACHE, REPO, RESULTS, SEED, read_json, write_json  # noqa: E402
from features import FEATURE_NAMES  # noqa: E402
from model_json import convert_tree, predict  # noqa: E402

FOLDS = 5
BAD_IOU = 0.5  # a mask below this true IoU counts as bad
FLAG_THRESHOLDS = (0.5, 0.6, 0.7, 0.8, 0.9)
ROUND_GRID = (100, 200, 400, 800)
ALPHA_GRID = (0.1, 1.0, 10.0, 100.0)
ECE_BINS = 10
RESAMPLES = 1000
LGB_PARAMS = {
    "objective": "regression",
    "num_leaves": 15,
    "learning_rate": 0.02,
    "min_data_in_leaf": 30,
    "feature_fraction": 0.9,
    "seed": SEED,
    "deterministic": True,
    "num_threads": 1,
    "verbose": -1,
}


def load(split: str):
    rows = [r for r in read_json(CACHE / f"pred_onnx_{split}.json")["rows"] if r["prompt"] == "loop"]
    x = np.array([[r["features"][name] for name in FEATURE_NAMES] for r in rows], float)
    y = np.array([r["iou"] for r in rows], float)
    groups = np.array([r["image_id"] for r in rows])
    return x, y, groups


def out_of_fold(fit, x, y, groups) -> np.ndarray:
    predictions = np.zeros_like(y)
    for train_index, test_index in GroupKFold(FOLDS).split(x, y, groups):
        predictions[test_index] = np.clip(fit(x[train_index], y[train_index])(x[test_index]), 0, 1)
    return predictions


def fit_lgb(rounds):
    def fit(x, y):
        booster = lgb.train(LGB_PARAMS, lgb.Dataset(x, y, feature_name=list(FEATURE_NAMES)), rounds)
        fit.booster = booster
        return booster.predict

    return fit


def fit_ridge(alpha):
    def fit(x, y):
        scaler = StandardScaler().fit(x)
        model = Ridge(alpha=alpha).fit(scaler.transform(x), y)
        fit.parts = (scaler, model)
        return lambda z: model.predict(scaler.transform(z))

    return fit


def fit_calibrated_score(x, y):
    column = FEATURE_NAMES.index("predicted_iou")
    model = LinearRegression().fit(x[:, [column]], y)
    return lambda z: model.predict(z[:, [column]])


def mae(y, p) -> float:
    return float(np.abs(y - p).mean())


def calibration(y, p):
    edges = np.linspace(0, 1, ECE_BINS + 1)
    which = np.clip(np.digitize(p, edges[1:-1]), 0, ECE_BINS - 1)
    bins = [
        {"n": int((which == i).sum()), "mean_predicted": float(p[which == i].mean()), "mean_true": float(y[which == i].mean())}
        for i in range(ECE_BINS)
        if (which == i).any()
    ]
    ece = sum(b["n"] * abs(b["mean_predicted"] - b["mean_true"]) for b in bins) / len(y)
    return float(ece), bins


def bootstrap(statistic, n) -> list[float]:
    rng = np.random.default_rng(SEED)
    values = [statistic(rng.integers(0, n, n)) for _ in range(RESAMPLES)]
    return [float(np.nanpercentile(values, 2.5)), float(np.nanpercentile(values, 97.5))]


def flags(y, p, threshold) -> dict:
    flagged, bad = p < threshold, y < BAD_IOU
    hits = int((flagged & bad).sum())
    return {
        "threshold": float(threshold),
        "flagged": int(flagged.sum()),
        "precision": hits / int(flagged.sum()) if flagged.any() else None,
        "recall": hits / int(bad.sum()) if bad.any() else None,
    }


def best_threshold(y, p) -> float:
    def f1(t):
        row = flags(y, p, t)
        precision, recall = row["precision"] or 0, row["recall"] or 0
        return 2 * precision * recall / (precision + recall) if precision + recall else 0

    return float(max(np.round(np.arange(0.30, 0.96, 0.01), 2), key=f1))


def main() -> None:
    x, y, groups = load("train")
    x_eval, y_eval, groups_eval = load("eval")
    assert not set(groups) & set(groups_eval), "image leakage between train and eval"

    rounds = min(ROUND_GRID, key=lambda r: mae(y, out_of_fold(fit_lgb(r), x, y, groups)))
    alpha = min(ALPHA_GRID, key=lambda a: mae(y, out_of_fold(fit_ridge(a), x, y, groups)))
    candidates = {"lightgbm": fit_lgb(rounds), "ridge": fit_ridge(alpha), "sam_score_calibrated": fit_calibrated_score}
    oof = {name: out_of_fold(fit, x, y, groups) for name, fit in candidates.items()}
    column = FEATURE_NAMES.index("predicted_iou")
    oof["sam_score_raw"] = np.clip(x[:, column], 0, 1)
    final = {name: fit(x, y) for name, fit in candidates.items()}
    predictions = {name: np.clip(f(x_eval), 0, 1) for name, f in final.items()}
    predictions["sam_score_raw"] = np.clip(x_eval[:, column], 0, 1)

    shipped = min(("lightgbm", "ridge"), key=lambda name: mae(y, oof[name]))
    threshold = best_threshold(y, oof[shipped])

    model: dict = {"features": list(FEATURE_NAMES), "threshold": threshold}
    if shipped == "lightgbm":
        dump = candidates["lightgbm"].booster.dump_model()
        model["trees"] = [convert_tree(t["tree_structure"]) for t in dump["tree_info"]]
    else:
        scaler, ridge = candidates["ridge"].parts
        model["linear"] = {
            "mean": scaler.mean_.tolist(),
            "scale": scaler.scale_.tolist(),
            "coefficients": ridge.coef_.tolist(),
            "intercept": float(ridge.intercept_),
        }
    exported = np.array([predict(model, dict(zip(FEATURE_NAMES, row))) for row in x_eval])
    assert np.allclose(exported, predictions[shipped], atol=1e-6), "exported model differs from the trained one"
    (REPO / "src/lib/quality/model.json").write_text(json.dumps(model, separators=(",", ":")) + "\n")

    report: dict = {
        "train": {"images": int(len(set(groups))), "rows": int(len(y)), "bad_fraction": float((y < BAD_IOU).mean())},
        "eval": {"images": int(len(set(groups_eval))), "rows": int(len(y_eval)), "bad_fraction": float((y_eval < BAD_IOU).mean())},
        "bad_iou": BAD_IOU,
        "folds": FOLDS,
        "chosen": {"lightgbm_rounds": rounds, "ridge_alpha": alpha, "shipped": shipped, "threshold": threshold},
        "models": {},
    }
    baseline = predictions["sam_score_raw"]
    calibrated = predictions["sam_score_calibrated"]
    for name, p in predictions.items():
        ece, bins = calibration(y_eval, p)
        entry = {
            "cv_mae": mae(y, oof[name]),
            "mae": mae(y_eval, p),
            "mae_ci95": bootstrap(lambda i: mae(y_eval[i], p[i]), len(y_eval)),
            "spearman": float(spearmanr(p, y_eval).statistic),
            "spearman_ci95": bootstrap(lambda i: spearmanr(p[i], y_eval[i]).statistic, len(y_eval)),
            "ece": ece,
            "calibration_bins": bins,
            "flag_table": [flags(y_eval, p, t) for t in FLAG_THRESHOLDS],
            "at_own_validation_threshold": flags(y_eval, p, best_threshold(y, oof[name])),
        }
        # Paired differences against the two SAM-score baselines. Negative MAE and
        # positive Spearman differences favour this model.
        for label, other in (("raw", baseline), ("calibrated", calibrated)):
            entry[f"mae_minus_sam_{label}"] = {
                "value": mae(y_eval, p) - mae(y_eval, other),
                "ci95": bootstrap(lambda i: mae(y_eval[i], p[i]) - mae(y_eval[i], other[i]), len(y_eval)),
            }
        entry["spearman_minus_sam_raw"] = {
            "value": float(spearmanr(p, y_eval).statistic - spearmanr(baseline, y_eval).statistic),
            "ci95": bootstrap(
                lambda i: spearmanr(p[i], y_eval[i]).statistic - spearmanr(baseline[i], y_eval[i]).statistic,
                len(y_eval),
            ),
        }
        report["models"][name] = entry
    if shipped == "lightgbm":
        gain = candidates["lightgbm"].booster.feature_importance("gain")
        report["lightgbm_gain_share"] = {n: float(g / gain.sum()) for n, g in zip(FEATURE_NAMES, gain)}
    write_json(RESULTS / "quality.json", report)
    write_markdown(report)
    plot(report)
    print(json.dumps(report["chosen"]))
    for name, entry in report["models"].items():
        print(f"{name:22s} cv_mae={entry['cv_mae']:.4f} mae={entry['mae']:.4f} spearman={entry['spearman']:.3f} ece={entry['ece']:.4f}")


def write_markdown(report: dict) -> None:
    lines = [
        "# Mask quality predictor",
        "",
        f"Trained on {report['train']['rows']} predictions from {report['train']['images']} images, "
        f"tested on {report['eval']['rows']} predictions from {report['eval']['images']} other images.",
        "",
        "| Predictor | CV MAE (train) | Eval MAE [95% CI] | Eval Spearman [95% CI] | ECE |",
        "|---|---|---|---|---|",
    ]
    for name, m in report["models"].items():
        lines.append(
            f"| {name} | {m['cv_mae']:.4f} | {m['mae']:.4f} [{m['mae_ci95'][0]:.4f}, {m['mae_ci95'][1]:.4f}] | "
            f"{m['spearman']:.3f} [{m['spearman_ci95'][0]:.3f}, {m['spearman_ci95'][1]:.3f}] | {m['ece']:.4f} |"
        )
    shipped = report["chosen"]["shipped"]
    lines += ["", f"## Flagging bad masks (true IoU < {report['bad_iou']}), shipped model: {shipped}", "",
              "| Flag if predicted below | Flagged | Precision | Recall |", "|---|---|---|---|"]
    rows = report["models"][shipped]["flag_table"] + [report["models"][shipped]["at_own_validation_threshold"]]
    for row in rows:
        fmt = lambda v: "n/a" if v is None else f"{v:.2f}"  # noqa: E731
        lines.append(f"| {row['threshold']:.2f} | {row['flagged']} | {fmt(row['precision'])} | {fmt(row['recall'])} |")
    lines += ["", f"The app uses {report['chosen']['threshold']:.2f} (the last row), chosen on train cross-validation.", "", "![Calibration](calibration.png)", ""]
    (RESULTS / "quality.md").write_text("\n".join(lines))


def plot(report: dict) -> None:
    figure, axis = plt.subplots(figsize=(5.5, 5))
    axis.plot([0, 1], [0, 1], "k--", linewidth=1, label="perfect")
    for name, m in report["models"].items():
        bins = m["calibration_bins"]
        axis.plot([b["mean_predicted"] for b in bins], [b["mean_true"] for b in bins], marker="o", label=name)
    axis.set_xlabel("mean predicted IoU in bin")
    axis.set_ylabel("mean true IoU in bin")
    axis.legend(fontsize=8)
    axis.grid(alpha=0.3)
    figure.tight_layout()
    figure.savefig(RESULTS / "calibration.png", dpi=130)


if __name__ == "__main__":
    main()
