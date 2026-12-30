"""Inspect a WAV and optionally measure fault phase using an encoder CSV."""

from __future__ import annotations

import argparse
import json
from io import BytesIO
from pathlib import Path

import joblib

from .boosted import acoustic_scores, phase_events
from .detection import SAMPLE_RATE, find_candidates, read_audio, read_encoder, score_model, select_events
from .yamnet import WEIGHTS, Yamnet

DEFAULT_BUNDLE = Path("runs/audio_model/v1/gearbox_audio.joblib")


def load_bundle(bundle_path: Path | BytesIO) -> dict:
    bundle = joblib.load(bundle_path)
    if bundle["schema"] not in (1, 2) or bundle["sample_rate"] != SAMPLE_RATE:
        raise ValueError("The model artifact is incompatible with this version of the detector.")
    return bundle


def analyze_samples(audio, bundle: dict, markers=None, *, audio_name: str,
                    approach: str = "auto", yamnet_path: Path = WEIGHTS, gear_scope=()) -> dict:
    """Run inference using decoded audio and an already-loaded model bundle."""
    selected = bundle["preferred_by_validation"] if approach == "auto" else approach
    if selected not in bundle["thresholds"]:
        raise ValueError(f"Approach {selected} is unavailable for this bundle.")
    candidates = find_candidates(audio)
    if selected == "boosted_phase":
        scores = acoustic_scores(audio, candidates, bundle)
    elif selected == "dsp":
        scores = candidates.prominence
    elif selected == "yamnet_context" and candidates.time_s.size:
        context = Yamnet(yamnet_path).context(audio, candidates.time_s)
        scores = bundle["yamnet_context"].predict_proba(context)[:, 1]
    else:
        scores = score_model(candidates, bundle[selected])

    threshold = bundle["thresholds"][selected]
    if selected == "boosted_phase":
        events = phase_events(candidates, scores, threshold, markers, **bundle["phase_grouping"])
    else:
        events = select_events(candidates, scores, threshold, markers)
    for event in events:
        event["candidate_gear_ids"] = list(dict.fromkeys(gear_scope))

    if markers is None:
        status = "phase_reference_missing"
    else:
        status = "repeating_fault_detected" if events else "no_repeating_fault_detected"
    return {
        "schema": 1, "audio": audio_name, "duration_s": round(audio.size / SAMPLE_RATE, 6),
        "model": selected, "threshold": threshold, "status": status,
        "encoder_index_available": markers is not None,
        "gear_scope_source": "configured_sensor_mapping" if gear_scope else None,
        "events": events,
    }


def analyze(wav: Path, bundle_path: Path, encoder: Path | None = None, *,
            approach: str = "auto", yamnet_path: Path = WEIGHTS, gear_scope=()) -> dict:
    markers = read_encoder(encoder) if encoder is not None else None
    return analyze_samples(read_audio(wav), load_bundle(bundle_path), markers, audio_name=wav.name,
                           approach=approach, yamnet_path=yamnet_path, gear_scope=gear_scope)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path)
    parser.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE)
    parser.add_argument("--encoder", type=Path)
    parser.add_argument("--approach", choices=("auto", "dsp", "mlp", "yamnet_context", "boosted_phase"), default="auto")
    parser.add_argument("--yamnet", type=Path, default=WEIGHTS)
    parser.add_argument("--candidate-gear", action="append", default=[],
                        help="Gear ID scoped by this sensor. Repeat to declare a gear group.")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = analyze(args.wav, args.bundle, args.encoder, approach=args.approach,
                     yamnet_path=args.yamnet, gear_scope=args.candidate_gear)
    output = json.dumps(result, indent=2) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
