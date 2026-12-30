"""Find short transients, score their acoustic features, and locate their phase."""

from __future__ import annotations

from dataclasses import dataclass
import csv
from io import BytesIO
from math import gcd
from pathlib import Path

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile


SAMPLE_RATE = 16_000
SECTORS = 8
BEFORE = round(0.040 * SAMPLE_RATE)
AFTER = round(0.140 * SAMPLE_RATE)
PHASE_TOLERANCE = 0.045
FEATURE_BANDS = (350, 550, 750, 950, 1200, 1500, 1900, 2400, 3000, 3900, 4800, 6100, 7600)
FILTER = signal.butter(4, 350, btype="highpass", fs=SAMPLE_RATE, output="sos")


@dataclass
class Candidates:
    time_s: np.ndarray
    features: np.ndarray
    prominence: np.ndarray


def read_audio(source: Path | BytesIO) -> np.ndarray:
    rate, audio = wavfile.read(source)
    if np.issubdtype(audio.dtype, np.signedinteger):
        audio = audio.astype(np.float32) / (-np.iinfo(audio.dtype).min)
    elif np.issubdtype(audio.dtype, np.unsignedinteger):
        midpoint = (np.iinfo(audio.dtype).max + 1) / 2
        audio = (audio.astype(np.float32) - midpoint) / midpoint
    elif np.issubdtype(audio.dtype, np.floating):
        audio = audio.astype(np.float32)
    else:
        raise ValueError(f"Unsupported WAV sample format: {audio.dtype}")
    if audio.ndim == 2:
        audio = audio.mean(axis=1)
    if audio.size < rate / 4 or not np.isfinite(audio).all():
        raise ValueError("Provide at least 0.25 seconds of finite audio.")
    divisor = gcd(rate, SAMPLE_RATE)
    return signal.resample_poly(audio, SAMPLE_RATE // divisor, rate // divisor)


def find_candidates(audio: np.ndarray) -> Candidates:
    """Detect audio peaks and extract frequency, decay and waveform features."""
    high = signal.sosfiltfilt(FILTER, audio)
    env = np.sqrt(np.maximum(ndimage.uniform_filter1d(high * high, 96), 0))
    noise = float(np.median(env))
    peaks, props = signal.find_peaks(
        env, height=max(0.0017, 1.42 * noise), prominence=max(0.0011, 0.35 * noise),
        distance=round(0.085 * SAMPLE_RATE),
    )

    padded = np.pad(high, (BEFORE, AFTER))
    features = []
    for peak in peaks:
        clip = padded[peak:peak + BEFORE + AFTER]
        active = clip[BEFORE - 120:BEFORE + 1240]
        spectrum = np.abs(np.fft.rfft(active * np.hanning(active.size), 2048)) ** 2
        hz = np.fft.rfftfreq(2048, 1 / SAMPLE_RATE)
        total = spectrum.sum() + 1e-12
        bands = [np.log1p(1000 * spectrum[(hz >= low) & (hz < high_hz)].sum() / total)
                 for low, high_hz in zip(FEATURE_BANDS, FEATURE_BANDS[1:])]
        envelope_edges_ms = (-35, -18, -4, 4, 12, 24, 40, 64, 95, 135)
        envelope = []
        for a, b in zip(envelope_edges_ms, envelope_edges_ms[1:]):
            first = BEFORE + round(a * SAMPLE_RATE / 1000)
            last = BEFORE + round(b * SAMPLE_RATE / 1000)
            envelope.append(np.log1p(20 * np.sqrt(np.mean(clip[first:last] ** 2))
                                     / (env[peak] + 1e-8)))
        centroid = float((spectrum @ hz) / total) / 1000
        flatness = float(np.exp(np.log(spectrum + 1e-12).mean()) / (spectrum.mean() + 1e-12))
        normalized_height = np.log1p(float(env[peak]) / (noise + 1e-6))
        features.append([*bands, *envelope, centroid, flatness, normalized_height])

    # Locate the onset locally inside the smoothed peak, with an absolute floor for quiet input.
    onsets = []
    for peak in peaks:
        start = max(0, peak - round(0.040 * SAMPLE_RATE))
        crosses = np.flatnonzero(env[start:peak + 1] <= max(1.3 * noise, 0.22 * env[peak]))
        # The centered envelope can rise up to 3 ms before the raw transient.
        onset = start + int(crosses[-1]) + 1 if crosses.size else start
        onsets.append(min(peak, onset + 48) / SAMPLE_RATE)

    prominence = props["prominences"] / (noise + 1e-6)
    shape = len(FEATURE_BANDS) - 1 + 9 + 3
    return Candidates(np.asarray(onsets), np.asarray(features, dtype=np.float32).reshape(-1, shape), prominence)


def read_encoder(path: Path) -> np.ndarray:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = csv.DictReader(handle)
        if not {"time_s", "encoder_index"} <= set(rows.fieldnames or []):
            raise ValueError("Encoder CSV needs time_s and encoder_index columns.")
        markers = [float(row["time_s"]) for row in rows if row["encoder_index"].strip() == "1"]
    markers = np.asarray(markers, dtype=float)
    if markers.size < 2 or not np.isfinite(markers).all() or np.any(np.diff(markers) <= 0):
        raise ValueError("Provide at least two increasing encoder index timestamps.")
    return markers


def rotation_phase(times: np.ndarray, markers: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Normalize times within the surrounding encoder index pulses."""
    cycles = np.searchsorted(markers, times, side="right") - 1
    starts = markers[np.maximum(cycles, 0)]
    periods = np.r_[np.diff(markers), markers[-1] - markers[-2]]
    phase = (times - starts) / periods[np.maximum(cycles, 0)]
    phase[(cycles < 0) | (phase >= 1)] = np.nan
    return cycles, phase


def score_model(candidates: Candidates, estimator) -> np.ndarray:
    if not candidates.features.size:
        return np.empty(0)
    return estimator.predict_proba(candidates.features)[:, 1]


def select_events(candidates, scores, threshold, markers=None):
    """Select credible peaks and require phase recurrence when an encoder is supplied."""
    indices = np.flatnonzero(scores >= threshold)
    times, scores = candidates.time_s[indices], scores[indices]
    if markers is None:
        return [{"time_s": round(float(t), 6), "score": round(float(score), 6),
                 "revolution": None, "sector": None, "phase_deg": None}
                for t, score in zip(times, scores)]

    cycles, phase = rotation_phase(times, markers)
    events = []
    for i, pos in enumerate(phase):
        if not np.isfinite(pos):
            continue
        distances = np.abs(phase - pos)
        repeated = (np.minimum(distances, 1 - distances) <= PHASE_TOLERANCE) & (cycles != cycles[i])
        if repeated.any():
            events.append({"time_s": round(float(times[i]), 6), "score": round(float(scores[i]), 6),
                           "revolution": int(cycles[i]) + 1,
                           "sector": min(SECTORS, int(pos * SECTORS) + 1),
                           "phase_deg": round(float(pos * 360), 3)})
    return events
