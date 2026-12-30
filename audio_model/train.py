"""Train on waveform runs and select thresholds on separate validation runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .detection import SAMPLE_RATE, find_candidates, rotation_phase, score_model, select_events
from .synthetic import make_run, write_dataset
from .yamnet import SHA256, WEIGHTS, Yamnet

MATCH_SECONDS = 0.075
SPLITS = {"train": (112, 1701), "validation": (32, 2783), "test": (40, 3899)}


def match(events, faults):
    pairs = sorted((abs(event["time_s"] - actual), i, j)
                   for i, event in enumerate(events) for j, actual in enumerate(faults))
    used_predictions, used_faults, matches = set(), set(), []
    for error, prediction, fault in pairs:
        if error > MATCH_SECONDS:
            break
        if prediction not in used_predictions and fault not in used_faults:
            used_predictions.add(prediction)
            used_faults.add(fault)
            matches.append((prediction, fault, error))
    return matches


def evaluate(records, predictions, threshold, event_selector=select_events):
    tp = fp = fn = exact = 0
    seconds = 0.0
    errors = []
    for (run, candidates), scores in zip(records, predictions):
        events = event_selector(candidates, scores, threshold, run.markers)
        matches = match(events, run.faults)
        tp += len(matches)
        fp += len(events) - len(matches)
        fn += len(run.faults) - len(matches)
        seconds += run.audio.size / SAMPLE_RATE
        _, phases = rotation_phase(run.faults, run.markers)
        for event, actual, error in matches:
            exact += int(events[event]["sector"] == int(phases[actual] * 8) + 1)
            errors.append(error * 1000)
    return {
        "detected": tp, "false_alarms": fp, "missed": fn,
        "precision": tp / max(1, tp + fp), "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
        "false_alarms_per_hour": fp * 3600 / seconds,
        "matched_sector_accuracy": exact / tp if tp else None,
        "median_timing_error_ms": float(np.median(errors)) if errors else None,
    }


def calibrate(records, scores, thresholds):
    evaluated = [(float(t), evaluate(records, scores, t)) for t in thresholds]
    return max(evaluated, key=lambda pair: (pair[1]["f1"], pair[1]["recall"], pair[0]))


def labels(run, candidates):
    if not run.faults.size:
        return np.zeros(candidates.time_s.size, dtype=int)
    differences = np.abs(candidates.time_s[:, None] - run.faults)
    return (differences.min(axis=1) <= MATCH_SECONDS).astype(int)


def train(output: Path, yamnet_path: Path):
    start = time.perf_counter()
    output.mkdir(parents=True, exist_ok=True)
    runs = {split: [make_run(split, i, seed) for i in range(count)]
            for split, (count, seed) in SPLITS.items()}
    write_dataset(output / "dataset", runs)
    records = {split: [(run, find_candidates(run.audio)) for run in data]
               for split, data in runs.items()}
    train_records = records["train"]
    x = np.concatenate([c.features for _, c in train_records])
    y = np.concatenate([labels(run, c) for run, c in train_records])
    print(f"{sum(map(len, runs.values()))} WAV runs, {len(y)} training candidates, {y.sum()} positive", flush=True)
    sample_weights = np.where(y, (y == 0).sum() / y.sum(), 1.0)

    primary = make_pipeline(StandardScaler(), MLPClassifier(
        hidden_layer_sizes=(32, 16), random_state=17, max_iter=420,
        batch_size=128, alpha=0.008, n_iter_no_change=25, tol=0.0008,
    ))
    primary.fit(x, y, mlpclassifier__sample_weight=sample_weights)
    print(f"MLP fit complete after {primary[-1].n_iter_} iterations.", flush=True)

    yamnet = Yamnet(yamnet_path)
    context = {}
    for split, data in records.items():
        context[split] = [yamnet.context(run.audio, c.time_s) for run, c in data]
        print(f"YAMNet context extracted for {split}.", flush=True)
    comparator = make_pipeline(LogisticRegression(C=0.15, class_weight="balanced", max_iter=1000))
    comparator.fit(np.concatenate(context["train"]), y)

    score_sets = {
        "dsp": {s: [c.prominence for _, c in records[s]] for s in ("validation", "test")},
        "mlp": {s: [score_model(c, primary) for _, c in records[s]] for s in ("validation", "test")},
        "yamnet_context": {s: [comparator.predict_proba(x_val)[:, 1] if len(x_val) else np.empty(0)
                               for x_val in context[s]] for s in ("validation", "test")},
    }
    report = {
        "data": "synthetic gearbox audio, with independent run seeds and held-out test perturbations",
        "matching_tolerance_ms": round(MATCH_SECONDS * 1000),
        "split_counts": {s: len(r) for s, r in runs.items()},
        "test_duration_s": sum(run.audio.size / SAMPLE_RATE for run in runs["test"]),
        "train_candidate_count": len(y), "train_positive_candidates": int(y.sum()),
        "mlp_iterations": primary[-1].n_iter_,
        "models": {},
    }
    for name, scores in score_sets.items():
        thresholds = np.geomspace(0.35, 28, 90) if name == "dsp" else np.linspace(0.08, 0.99, 92)
        threshold, validation = calibrate(records["validation"], scores["validation"], thresholds)
        test = evaluate(records["test"], scores["test"], threshold)
        report["models"][name] = {"threshold_from_validation": threshold, "validation": validation, "test": test}
        print(f"{name}: threshold {threshold:.3f}, test F1 {test['f1']:.3f}, "
              f"detected {test['detected']}, false alarms {test['false_alarms']}, missed {test['missed']}", flush=True)

    # Compare approaches on validation only. The held-out test never selects the deployed estimator.
    recommendation = max(score_sets, key=lambda name: report["models"][name]["validation"]["f1"])
    report["preferred_by_validation"] = recommendation
    report["training_seconds"] = round(time.perf_counter() - start, 2)
    joblib.dump({
        "schema": 1, "sample_rate": SAMPLE_RATE, "mlp": primary, "yamnet_context": comparator,
        "yamnet_sha256": SHA256, "preferred_by_validation": recommendation,
        "thresholds": {k: v["threshold_from_validation"] for k, v in report["models"].items()},
    }, output / "gearbox_audio.joblib", compress=3)
    (output / "training_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/audio_model/v1"))
    parser.add_argument("--yamnet", type=Path, default=WEIGHTS)
    args = parser.parse_args()
    train(args.out, args.yamnet)


if __name__ == "__main__":
    main()
