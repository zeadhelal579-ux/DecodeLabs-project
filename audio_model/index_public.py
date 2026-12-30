"""Index the DCASE 2025 development gearbox archive without changing its labels."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from hashlib import file_digest
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

import joblib
from sklearn.metrics import roc_auc_score

from .detection import find_candidates, read_audio, score_model

DATASET = "DCASE 2025 Challenge Task 2 Development Dataset — Gearbox"
SOURCE = "https://zenodo.org/records/15097779"
MD5 = "9542948d980fd575426f60f2a41060b8"
LABELS = re.compile(r"section_(\d+)_(source|target)_(train|test)_(normal|anomaly)_")
SUPPLEMENTAL = re.compile(r"section_(\d+)_(machine|noise)_(?:(source|target)_)?")


def entries(archive: zipfile.ZipFile):
    for name in sorted(archive.namelist()):
        path = PurePosixPath(name)
        if path.suffix.lower() != ".wav" or path.name.startswith("._") or "__MACOSX" in path.parts:
            continue
        labeled = LABELS.match(path.name)
        if labeled is not None:
            section, domain, split, label = labeled.groups()
        else:
            supplemental = SUPPLEMENTAL.match(path.name)
            if supplemental is None:
                raise ValueError(f"Unexpected dataset WAV name: {name}")
            section, label, domain = supplemental.groups()
            split = "supplemental"
            domain = domain or "unspecified"
        yield {"archive_member": name, "section": section, "domain": domain, "split": split,
               "clip_label": label, "event_timestamps_available": False, "encoder_available": False}


def evaluate_clips(archive: zipfile.ZipFile, rows: list[dict], model_path: Path) -> dict:
    """Exploratory clip ranking from V1 scores. No event or phase labels are involved."""
    model = joblib.load(model_path)["mlp"]
    scores_by_domain = {"source": ([], []), "target": ([], [])}
    for row in rows:
        if row["split"] != "test":
            continue
        with archive.open(row["archive_member"]) as wav:
            audio = read_audio(BytesIO(wav.read()))
        peaks = find_candidates(audio)
        scores = score_model(peaks, model)
        observed, predicted = scores_by_domain[row["domain"]]
        observed.append(int(row["clip_label"] == "anomaly"))
        predicted.append(float(scores.max()) if scores.size else 0.0)
    return {domain: {"clips": len(labels), "clip_auc": float(roc_auc_score(labels, scores))}
            for domain, (labels, scores) in scores_by_domain.items()}


def index(archive_path: Path, model_path: Path | None) -> None:
    with archive_path.open("rb") as handle:
        digest = file_digest(handle, "md5").hexdigest()
    if digest != MD5:
        raise ValueError("The DCASE 2025 gearbox archive differs from the Zenodo checksum.")

    with zipfile.ZipFile(archive_path) as archive:
        rows = list(entries(archive))
        if not rows:
            raise ValueError("The archive contains no indexable WAV files.")
        archive_dir = archive_path.parent
        with (archive_dir / "manifest.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        summary = {
            "dataset": DATASET, "url": SOURCE, "authors": "Hitachi and NTT Corporation",
            "license": "CC BY-NC-SA 4.0", "verified_archive_md5": digest,
            "wav_count": len(rows), "split_counts": dict(Counter(row["split"] for row in rows)),
            "test_labels": dict(Counter(row["clip_label"] for row in rows if row["split"] == "test")),
            "annotation_level": "whole clip only, without encoder or event timestamps",
        }
        if model_path is not None:
            summary["v1_exploratory_clip_ranking"] = evaluate_clips(archive, rows, model_path)
        (archive_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--benchmark", type=Path)
    args = parser.parse_args()
    index(args.archive, args.benchmark)


if __name__ == "__main__":
    main()
