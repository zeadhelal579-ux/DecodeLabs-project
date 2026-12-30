"""Synthesize matched healthy and faulty recordings for the Blender gearbox."""

from pathlib import Path
import wave

import numpy as np


FPS = 24
ROTATION_SECONDS = 8
REVOLUTIONS = 2
DURATION = ROTATION_SECONDS * REVOLUTIONS
FAULT_GEAR = "G17"
FAULT_SECTOR = 4
FAULT_OFFSET = 3.5
FAULT_TIMES = tuple(FAULT_OFFSET + ROTATION_SECONDS * i for i in range(REVOLUTIONS))
SAMPLE_RATE = 48_000
TEETH = 24


def write_wav(path: Path, signal: np.ndarray) -> None:
    pcm = np.round(np.clip(signal, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        output.writeframes(pcm.tobytes())


def create_recordings(folder: Path) -> dict[str, Path]:
    """Return two aligned recordings differing only in the fault impulses."""
    folder.mkdir(parents=True, exist_ok=True)
    time = np.arange(DURATION * SAMPLE_RATE) / SAMPLE_RATE
    rng = np.random.default_rng(17)
    normal = rng.normal(0, 0.012, time.size)
    mesh_rate = TEETH / ROTATION_SECONDS
    mesh_phase = np.cos(2 * np.pi * mesh_rate * time)
    mesh_phase *= mesh_phase
    mesh_envelope = 0.55 + 0.45 * mesh_phase * mesh_phase

    for frequency, level in [(50, 0.035), (100, 0.016), (153, 0.009), (307, 0.005)]:
        normal += level * np.sin(2 * np.pi * frequency * time)
    for frequency, level in [(189, 0.017), (381, 0.010), (623, 0.006)]:
        normal += level * mesh_envelope * np.sin(2 * np.pi * frequency * time)
    normal *= np.clip(np.minimum(time, DURATION - time) / 0.07, 0, 1)

    faulty = normal.copy()
    transient_time = np.arange(round(0.15 * SAMPLE_RATE)) / SAMPLE_RATE
    ring = np.exp(-transient_time * 35) * (
        0.30 * np.sin(2 * np.pi * 820 * transient_time)
        + 0.21 * np.sin(2 * np.pi * 1420 * transient_time)
        + 0.12 * np.sin(2 * np.pi * 2310 * transient_time)
    )
    ring += rng.normal(0, 0.18, transient_time.size) * np.exp(-transient_time * 210)
    for instant in FAULT_TIMES:
        start = round(instant * SAMPLE_RATE)
        faulty[start:start + len(ring)] += ring

    paths = {kind: folder / f"gearbox_{kind}.wav" for kind in ("healthy", "faulty")}
    write_wav(paths["healthy"], normal)
    write_wav(paths["faulty"], faulty)
    return paths
