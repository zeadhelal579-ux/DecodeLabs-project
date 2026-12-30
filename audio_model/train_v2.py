"""Fit boosting, calibrate on validation, compare on a fresh independent simulation."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import partial
import json
from pathlib import Path

import joblib
import numpy as np

from .boosted import phase_events
from .compare_models import fit_hgb
from .detection import SAMPLE_RATE, find_candidates, read_audio, score_model
from .expand_data import make_recording
from .features import add_transient_features
from .train import calibrate, evaluate, labels

FRESH_SEED = 69421
FRESH_RUNS = 160
APPROACH = "boosted_phase"


@dataclass
class Measurement:
    audio: np.ndarray
    markers: np.ndarray
    faults: np.ndarray


def features(audio, row):
    candidate = find_candidates(audio)
    run = Measurement(audio, np.asarray(row["encoder_index_s"]), np.asarray(row["faults_s"]))
    return (run, candidate), add_transient_features(audio, candidate)


def prepare(dataset):
    manifest = json.loads((dataset / "manifest.json").read_text())
    result = {}
    for split in ("train", "validation"):
        records, rich = [], []
        for row in manifest:
            if row["split"] == split:
                pair, enhanced = features(read_audio(dataset / row["wav"]), row)
                records.append(pair)
                rich.append(enhanced)
        if not records:
            raise ValueError(f"Missing {split} recordings.")
        result[split] = records, rich
        print(f"{split}: {len(records)} runs prepared", flush=True)
    return result


def score_pairs(records, rich, basic, temporal):
    raw = [score_model(c, basic) for _, c in records]
    contrasts = [score_model(c, temporal) for c in rich]
    return {"basic": raw, "contrast": contrasts,
            "blend": [(a + b) / 2 for a, b in zip(raw, contrasts, strict=True)]}


def choose(records, scores):
    best = None
    for mode, values in scores.items():
        for tolerance in (.008, .015, .026):
            for ratio in (.65, .88):
                selector = partial(phase_events, tolerance=tolerance, support_ratio=ratio)
                for threshold in np.arange(.35, .961, .035):
                    metrics = evaluate(records, values, float(threshold), selector)
                    key = (metrics["f1"], -metrics["false_alarms"], -metrics["missed"])
                    if best is None or key > best[0]:
                        best = (key, mode, tolerance, ratio, float(threshold), metrics)
    return best[1:]


def train(dataset, v1, output):
    prepared = prepare(dataset)
    training, rich_training = prepared["train"]
    validation, rich_validation = prepared["validation"]
    y = np.concatenate([labels(run, candidates) for run, candidates in training])
    weights = np.where(y, (y == 0).sum() / y.sum(), 1.0)
    basic = fit_hgb(np.concatenate([c.features for _, c in training]), y, weights)
    temporal = fit_hgb(np.concatenate([c.features for c in rich_training]), y, weights)
    print(f"Boosting trained on {len(y)} candidate peaks.", flush=True)

    val_scores = score_pairs(validation, rich_validation, basic, temporal)
    baseline_threshold, baseline_validation = calibrate(validation, val_scores["basic"], np.linspace(.08, .99, 92))
    mode, tolerance, ratio, threshold, metrics = choose(validation, val_scores)
    print(f"Validation selected {mode}, threshold={threshold:.3f}, tolerance={tolerance}, F1={metrics['f1']:.3f}.",
          flush=True)

    # Create the final validation-independent signals only after parameters are selected.
    holdout = []
    rich_holdout = []
    for index in range(FRESH_RUNS):
        pcm, row = make_recording("test", index, FRESH_SEED)
        item, rich = features(pcm.astype(np.float32) / 32768, row)
        holdout.append(item)
        rich_holdout.append(rich)
    frozen = joblib.load(v1)
    test_scores = score_pairs(holdout, rich_holdout, basic, temporal)
    v1_predictions = [score_model(c, frozen["mlp"]) for _, c in holdout]
    phases = {"tolerance": tolerance, "support_ratio": ratio}
    selector = partial(phase_events, **phases)
    report = {
        "training_runs": len(training),
        "validation_runs": len(validation),
        "test": {"source": "fresh synthetic reference-aligned recordings",
                 "new_seed": FRESH_SEED, "runs": FRESH_RUNS,
                 "duration_s": sum(len(run.audio) / SAMPLE_RATE for run, _ in holdout)},
        "selection": {"feature_mode": mode, "threshold": threshold, **phases, "validation": metrics},
        "v1_mlp": evaluate(holdout, v1_predictions, frozen["thresholds"]["mlp"]),
        "boosting_legacy_grouping": {"threshold": baseline_threshold, "validation": baseline_validation,
                                     "test": evaluate(holdout, test_scores["basic"], baseline_threshold)},
        "v2": evaluate(holdout, test_scores[mode], threshold, selector),
    }
    output.mkdir(parents=True, exist_ok=True)
    bundle = {"schema": 2, "sample_rate": SAMPLE_RATE, "preferred_by_validation": APPROACH,
              "feature_mode": mode, "boosting": basic, "temporal_boosting": temporal,
              "phase_grouping": phases, "thresholds": {APPROACH: threshold}}
    joblib.dump(bundle, output / "gearbox_audio.joblib", compress=3)
    (output / "training_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("runs/audio_data/synthetic_v2"))
    parser.add_argument("--v1", type=Path, default=Path("runs/audio_model/v1/gearbox_audio.joblib"))
    parser.add_argument("--out", type=Path, default=Path("runs/audio_model/v2"))
    args = parser.parse_args()
    train(args.dataset, args.v1, args.out)


if __name__ == "__main__":
    main()
