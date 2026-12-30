"""Build a larger, time-labeled acoustic corpus with independent recording runs."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import json

import numpy as np
from scipy import signal
from scipy.io import wavfile

from .detection import SAMPLE_RATE
from .synthetic import impact, put_clip

SPLITS = {
    "train": (800, 21871),
    "validation": (200, 31019),
    "test": (200, 45053),
}
FAULTS = ("crack", "chip", "wear")


def ring_down(rng, fault_type: str) -> np.ndarray:
    t = np.arange(round(SAMPLE_RATE * 0.15)) / SAMPLE_RATE
    fundamental = rng.uniform(510, 1450)
    if fault_type == "crack":
        ratios, decay = (1, 1.65, 2.7), rng.uniform(18, 85)
    elif fault_type == "chip":
        ratios, decay = (1, 2.0, 3.35), rng.uniform(53, 133)
    else:
        ratios, decay = (1, 1.36, 2.25), rng.uniform(11, 55)
    frequencies = fundamental * np.array(ratios) * rng.uniform(0.90, 1.10, 3)
    response = sum(rng.uniform(0.07, 0.24) * np.sin(2 * np.pi * f * t) for f in frequencies)
    response *= np.exp(-decay * t)
    response += rng.normal(0, rng.uniform(0.025, 0.16), t.size) * np.exp(-rng.uniform(60, 370) * t)
    if fault_type == "wear":
        for delay in rng.uniform(0.016, 0.068, 2):
            start = round(delay * SAMPLE_RATE)
            response[start:] += 0.08 * response[:len(response) - start].copy()
    return response


def make_recording(split: str, index: int, seed: int):
    rng = np.random.default_rng(np.random.SeedSequence([seed, index]))
    revolutions = int(rng.integers(2, 5))
    base_period = rng.uniform(5.7, 10.3)
    periods = base_period * rng.uniform(0.90, 1.10, revolutions)
    markers = np.r_[0, np.cumsum(periods)]
    t = np.arange(round(markers[-1] * SAMPLE_RATE)) / SAMPLE_RATE

    teeth = int(rng.choice([16, 20, 24, 28, 32, 36]))
    motor_hz = rng.uniform(42, 68)
    motor = sum(rng.uniform(0.008, 0.034) * np.sin(2 * np.pi * motor_hz * h * t + rng.uniform(0, 6))
                for h in (1, 2, 3))
    shaft = np.zeros_like(t)
    for cycle, (start, period) in enumerate(zip(markers, periods)):
        mask = (t >= start) & (t < markers[cycle + 1])
        shaft[mask] = cycle + (t[mask] - start) / period
    mesh = 0.52 + 0.48 * np.abs(np.cos(2 * np.pi * teeth * shaft))
    audio = motor + mesh * sum(rng.uniform(0.006, 0.025) * np.sin(2 * np.pi * hz * t)
                               for hz in rng.uniform(125, 755, 4))
    profile = ("quiet", "ventilation", "mixed_noise", "reverberant")[(index // 2) % 4]
    noise_std = rng.uniform(0.002, 0.016 if profile == "quiet" else 0.043)
    white = rng.normal(0, noise_std, t.size)
    audio += white
    if profile != "quiet":
        low = signal.butter(2, rng.uniform(440, 1450), fs=SAMPLE_RATE, output="sos")
        audio += signal.sosfilt(low, rng.normal(0, rng.uniform(0.015, 0.075), t.size))
    if profile in {"mixed_noise", "reverberant"}:
        for frequency in rng.uniform(190, 1700, 5):
            audio += rng.uniform(0.004, 0.012) * np.sin(2 * np.pi * frequency * t + rng.uniform(0, 6))

    # Include repeated healthy mechanical sounds and isolated knocks near real faults.
    nuisance_phase = rng.uniform(0.08, 0.92)
    if rng.random() < 0.70:
        nuisance = impact(rng, False, False)
        for start, period in zip(markers, periods):
            put_clip(audio, start + nuisance_phase * period + rng.uniform(-0.03, 0.03), nuisance)
    for instant in rng.uniform(0.2, markers[-1] - 0.16, size=rng.integers(3, 13)):
        put_clip(audio, instant, impact(rng, False, False))

    fault_type = FAULTS[(index // 2) % len(FAULTS)] if index % 2 else None
    fault_events = []
    nominal_phase = None
    condition = ("mild", "moderate", "strong")[(index // 8) % 3] if fault_type else None
    if fault_type:
        nominal_phase = float(rng.uniform(0.055, 0.945))
        signature = ring_down(rng, fault_type)
        level = {"mild": (0.09, 0.30), "moderate": (0.22, 0.62), "strong": (0.55, 1.18)}[condition]
        for j, (start, period) in enumerate(zip(markers, periods)):
            instant = start + nominal_phase * period + rng.uniform(-0.016, 0.016)
            if condition == "mild" and revolutions > 2 and rng.random() < 0.15:
                continue
            put_clip(audio, instant, rng.uniform(*level) * signature)
            audio_start = round(instant * SAMPLE_RATE) / SAMPLE_RATE
            phase = (audio_start - start) / period
            fault_events.append({"time_s": audio_start, "revolution": j + 1,
                                 "phase_deg": phase * 360, "sector": int(phase * 8) + 1})

    if profile == "reverberant" or (split == "test" and index % 5 == 0):
        original = audio.copy()
        for delay, amplitude in [(rng.uniform(0.009, 0.028), 0.31), (rng.uniform(0.035, 0.078), 0.17)]:
            offset = round(delay * SAMPLE_RATE)
            audio[offset:] += amplitude * original[:-offset]
    if split == "test" and index % 7 == 0:
        # Keep one additional sensor response out of training and validation.
        filt = signal.butter(3, rng.uniform(1600, 3500), fs=SAMPLE_RATE, output="sos")
        audio = signal.sosfilt(filt, audio)

    audio *= rng.uniform(0.55, 1.55)
    pcm = np.round(np.clip(audio, -1, 1) * 32767).astype(np.int16)
    run_id = f"v2-{split}-{index:04d}"
    return pcm, {
        "run_id": run_id, "split": split, "wav": f"{split}/{run_id}.wav",
        "sample_rate_hz": SAMPLE_RATE, "duration_s": pcm.size / SAMPLE_RATE,
        "encoder_index_s": markers.tolist(), "faults_s": [e["time_s"] for e in fault_events],
        "events": fault_events, "fault_type": fault_type, "fault_strength": condition,
        "nominal_fault_phase": nominal_phase, "noise_profile": profile,
        "source": "local_synthetic_v2", "teeth": teeth,
    }


def generate(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    manifest = []
    for split, (count, seed) in SPLITS.items():
        (output / split).mkdir(exist_ok=True)
        for index in range(count):
            audio, row = make_recording(split, index, seed)
            wavfile.write(output / row["wav"], SAMPLE_RATE, audio)
            manifest.append(row)
        print(f"{split}: {count} recordings", flush=True)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    stats = {
        "recordings": len(manifest),
        "total_hours": round(sum(row["duration_s"] for row in manifest) / 3600, 4),
        "split_counts": dict(Counter(row["split"] for row in manifest)),
        "fault_type_counts": dict(Counter(row["fault_type"] or "healthy" for row in manifest)),
        "fault_events": sum(len(row["events"]) for row in manifest),
        "sample_rate_hz": SAMPLE_RATE,
        "independent_split_seeds": {split: seed for split, (_, seed) in SPLITS.items()},
    }
    (output / "summary.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/audio_data/synthetic_v2"))
    args = parser.parse_args()
    generate(args.out)


if __name__ == "__main__":
    main()
