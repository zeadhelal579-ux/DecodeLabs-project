"""Optional frequency-by-time contrast features for acoustic peaks."""

from dataclasses import replace

import numpy as np
from scipy import signal

from .detection import FILTER, SAMPLE_RATE

WINDOW_SAMPLES = 512
FREQUENCY_EDGES = [350, 650, 1000, 1600, 2500, 3500, 5000, 7600]


def add_transient_features(audio, candidates):
    """Compare frequency-band energy across steady, attack and decay windows."""
    offsets_ms = np.asarray([-42, 0, 20, 48, 82])
    offsets = np.rint(offsets_ms * SAMPLE_RATE / 1000).astype(int)
    starts = np.rint(candidates.time_s * SAMPLE_RATE).astype(int)[:, None] + offsets
    if not len(starts):
        feature_count = candidates.features.shape[1] + (len(offsets) - 1) * (len(FREQUENCY_EDGES) - 1)
        empty = np.empty((0, feature_count), dtype=np.float32)
        return replace(candidates, features=empty)

    high = signal.sosfiltfilt(FILTER, audio)
    padded = np.pad(high, (-offsets[0], offsets[-1] + WINDOW_SAMPLES))
    positions = starts[..., None] - offsets[0] + np.arange(WINDOW_SAMPLES)
    frames = padded[positions] * np.hanning(WINDOW_SAMPLES)
    spectra = np.abs(np.fft.rfft(frames, axis=-1)) ** 2
    freqs = np.fft.rfftfreq(WINDOW_SAMPLES, 1 / SAMPLE_RATE)
    bands = np.stack([
        spectra[..., (freqs >= low) & (freqs < high_hz)].sum(axis=-1)
        for low, high_hz in zip(FREQUENCY_EDGES, FREQUENCY_EDGES[1:])
    ], axis=-1)
    contrast = np.log10(bands[:, 1:] + 1e-4) - np.log10(bands[:, :1] + 1e-4)
    features = np.column_stack((candidates.features, contrast.reshape(len(starts), -1)))
    return replace(candidates, features=features.astype(np.float32))
