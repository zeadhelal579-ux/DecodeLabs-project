"""Generate repeatable acoustic training runs with independent split seeds."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json

import numpy as np
from scipy import signal
from scipy.io import wavfile

from .detection import SAMPLE_RATE


@dataclass
class Run:
    id: str
    audio: np.ndarray
    markers: np.ndarray
    faults: np.ndarray


def put_clip(audio, at, clip):
    start = round(at * SAMPLE_RATE)
    stop = min(start + clip.size, audio.size)
    if 0 <= start < stop:
        audio[start:stop] += clip[:stop - start]


def impact(rng, test, fault):
    """Vary resonances and decay, with spectral overlap between fault and nuisance."""
    t = np.arange(round(SAMPLE_RATE * 0.13)) / SAMPLE_RATE
    scale = rng.uniform(0.36, 1.15)
    base = rng.uniform(570, 1250) if fault else rng.uniform(230, 1750)
    decay = rng.uniform(23, 70) if fault else rng.uniform(55, 190)
    frequencies = base * np.array([1, rng.uniform(1.48, 1.96), rng.uniform(2.5, 3.1)])
    clip = sum(a * np.sin(2 * np.pi * f * t) for f, a in zip(frequencies, (0.25, 0.16, 0.09)))
    clip *= np.exp(-decay * t)
    clip += rng.normal(0, 0.13, t.size) * np.exp(-rng.uniform(160, 480) * t)
    if test and fault:
        clip += 0.04 * signal.chirp(t, base * 1.2, t[-1], base * 2.4) * np.exp(-53 * t)
    if not fault and rng.random() < 0.35:
        clip = rng.normal(0, 0.18, t.size) * np.exp(-rng.uniform(85, 250) * t)
    return scale * clip


def make_run(split: str, index: int, seed: int) -> Run:
    rng = np.random.default_rng(np.random.SeedSequence([seed, index]))
    period = rng.uniform(6.5, 9.2)
    periods = period * rng.uniform(0.94, 1.06, 3)
    markers = np.r_[0, np.cumsum(periods)]
    t = np.arange(round(markers[-1] * SAMPLE_RATE)) / SAMPLE_RATE
    test = split == "test"
    noise_level = rng.uniform(0.004, 0.035 if test else 0.024)
    audio = rng.normal(0, noise_level, size=t.size)
    electrical = rng.uniform(46, 63)
    load = rng.uniform(0.7, 1.3)
    mesh_rate = 24 / period
    envelope = 0.55 + 0.45 * np.abs(np.cos(2 * np.pi * mesh_rate * t))
    for harmonic, amplitude in enumerate((0.035, 0.018, 0.010), 1):
        audio += load * amplitude * np.sin(2 * np.pi * electrical * harmonic * t + rng.uniform(0, 2 * np.pi))
    for frequency in rng.uniform(160, 640, 4):
        audio += rng.uniform(0.004, 0.022) * envelope * np.sin(2 * np.pi * frequency * t)

    # One-off shop noises and a recurring mechanism in a subset of healthy and faulty runs.
    for instant in rng.uniform(0.23, markers[-1] - 0.3, size=rng.integers(3, 11)):
        put_clip(audio, instant, impact(rng, test, fault=False))
    if index % 3 != 0:
        pos = rng.uniform(0.08, 0.91)
        nuisance = impact(rng, test, fault=False)
        for start, duration in zip(markers, periods):
            put_clip(audio, start + duration * pos + rng.uniform(-0.025, 0.025), nuisance)

    faults = np.empty(0)
    if index % 2:
        fault_phase = rng.uniform(0.09, 0.90)
        faults = markers[:-1] + fault_phase * periods + rng.uniform(-0.012, 0.012, 3)
        signature = impact(rng, test, fault=True)
        for instant in faults:
            put_clip(audio, instant, rng.uniform(0.65, 1.30) * signature)

    gain = rng.uniform(0.55, 1.32)
    audio = np.clip(audio * gain, -1.0, 1.0).astype(np.float32)
    return Run(f"{split}-{index:03}", audio, markers, faults)


def write_dataset(folder: Path, runs: dict[str, list[Run]]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    manifest = []
    for split, records in runs.items():
        (folder / split).mkdir(exist_ok=True)
        for record in records:
            wave_path = Path(split) / f"{record.id}.wav"
            wavfile.write(folder / wave_path, SAMPLE_RATE, np.round(record.audio * 32767).astype(np.int16))
            manifest.append({"run_id": record.id, "split": split, "wav": wave_path.as_posix(),
                             "encoder_index_s": record.markers.tolist(), "faults_s": record.faults.tolist()})
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
