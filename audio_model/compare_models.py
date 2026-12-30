"""Compare data expansion, model choice and transient features on the same runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .detection import find_candidates, read_audio, score_model
from .features import add_transient_features
from .synthetic import Run
from .train import calibrate, evaluate, labels


def load_features(dataset):
    manifest = json.loads((dataset / "manifest.json").read_text())
    if len({row["run_id"] for row in manifest}) != len(manifest):
        raise ValueError("Run IDs must be unique across the training, validation and test splits.")
    standard, richer = {}, {}
    for split in ("train", "validation", "test"):
        standard[split], richer[split] = [], []
        for row in manifest:
            if row["split"] != split:
                continue
            audio = read_audio(dataset / row["wav"])
            run = Run(row["run_id"], audio, np.asarray(row["encoder_index_s"]), np.asarray(row["faults_s"]))
            candidates = find_candidates(audio)
            standard[split].append((run, candidates))
            richer[split].append((run, add_transient_features(audio, candidates)))
        print(f"{split}: extracted acoustic features for {len(standard[split])} runs", flush=True)
    return standard, richer


def fit_mlp(features, y, weights):
    model = make_pipeline(StandardScaler(), MLPClassifier(
        hidden_layer_sizes=(32, 16), random_state=17, max_iter=420,
        batch_size=128, alpha=0.008, n_iter_no_change=25, tol=0.0008,
    ))
    return model.fit(features, y, mlpclassifier__sample_weight=weights)


def fit_hgb(features, y, weights):
    return HistGradientBoostingClassifier(
        learning_rate=0.08, max_iter=160, max_leaf_nodes=21, l2_regularization=0.4,
        early_stopping=False, random_state=17,
    ).fit(features, y, sample_weight=weights)


def compare(dataset, v1_path, output):
    standard, richer = load_features(dataset)
    old = joblib.load(v1_path)
    labels_train = np.concatenate([labels(run, cand) for run, cand in standard["train"]])
    weights = np.where(labels_train, (labels_train == 0).sum() / labels_train.sum(), 1.0)
    x = np.concatenate([cand.features for _, cand in standard["train"]])
    x_rich = np.concatenate([cand.features for _, cand in richer["train"]])

    settings = [
        ("v1_mlp_frozen", old["mlp"], standard, old["thresholds"]["mlp"]),
        ("v2_mlp_same_features", fit_mlp(x, labels_train, weights), standard, None),
        ("v2_boosting_same_features", fit_hgb(x, labels_train, weights), standard, None),
        ("v2_mlp_transient_features", fit_mlp(x_rich, labels_train, weights), richer, None),
    ]
    report = {"dataset": str(dataset), "threshold_selection": "validation only; original threshold frozen for V1",
              "splits": {split: len(rows) for split, rows in standard.items()}, "models": {}}

    for name, estimator, records, threshold in settings:
        val_scores = [score_model(c, estimator) for _, c in records["validation"]]
        if threshold is None:
            threshold, validation = calibrate(records["validation"], val_scores, np.linspace(0.08, 0.99, 92))
        else:
            validation = evaluate(records["validation"], val_scores, threshold)
        test_scores = [score_model(c, estimator) for _, c in records["test"]]
        test = evaluate(records["test"], test_scores, threshold)
        report["models"][name] = {"threshold": threshold, "validation": validation, "test": test}
        print(f"{name}: val F1={validation['f1']:.3f}, test F1={test['f1']:.3f}, "
              f"{test['detected']} detected, {test['missed']} missed, {test['false_alarms']} false alerts", flush=True)

    report["best_by_validation"] = max(
        report["models"], key=lambda key: report["models"][key]["validation"]["f1"]
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("runs/audio_data/synthetic_v2"))
    parser.add_argument("--v1", type=Path, default=Path("runs/audio_model/v1/gearbox_audio.joblib"))
    parser.add_argument("--out", type=Path, default=Path("runs/audio_data/model_comparison.json"))
    args = parser.parse_args()
    compare(args.dataset, args.v1, args.out)


if __name__ == "__main__":
    main()
