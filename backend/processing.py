"""Validate uploaded recordings and prepare the monitoring data."""

from __future__ import annotations

import csv
from io import BytesIO, StringIO
import math
import wave

import numpy as np

from audio_model.detection import SAMPLE_RATE, read_audio
from audio_model.infer import analyze_samples

MAX_WAV_BYTES = 32 * 1024 * 1024
MAX_ENCODER_BYTES = 1024 * 1024
MAX_DURATION_S = 120
WAVEFORM_POINTS = 512


def decode_wav(payload: bytes) -> np.ndarray:
    try:
        with wave.open(BytesIO(payload), "rb") as wav:
            rate, frames = wav.getframerate(), wav.getnframes()
            channels, width = wav.getnchannels(), wav.getsampwidth()
            if channels not in (1, 2) or width not in (1, 2, 3, 4) or not 8000 <= rate <= 192000:
                raise ValueError("Use a mono or stereo PCM WAV at 8–192 kHz.")
            if not 0.25 <= frames / rate <= MAX_DURATION_S:
                raise ValueError(f"WAV duration must be between 0.25 and {MAX_DURATION_S} seconds.")
            if len(wav.readframes(frames)) != frames * channels * width:
                raise ValueError("The WAV audio data is truncated.")
        return read_audio(BytesIO(payload))
    except (wave.Error, EOFError) as exc:
        raise ValueError("Use a valid uncompressed PCM WAV.") from exc


def encoder_markers(payload: bytes, duration_s: float) -> np.ndarray:
    try:
        raw = payload.decode("utf-8-sig")
        rows = csv.DictReader(StringIO(raw, newline=""), strict=True)
        if not {"time_s", "encoder_index"} <= set(rows.fieldnames or []):
            raise ValueError("Encoder CSV needs time_s and encoder_index columns.")
        markers = []
        previous = -1.0
        for row in rows:
            if row.get("time_s") is None or row.get("encoder_index") is None:
                raise ValueError("Each encoder row must have a timestamp and an index flag.")
            flag = row["encoder_index"].strip()
            try:
                timestamp = float(row["time_s"])
            except ValueError as exc:
                raise ValueError("Encoder timestamps must be numbers.") from exc
            if not math.isfinite(timestamp) or not 0 <= timestamp <= duration_s + 0.001:
                raise ValueError("Encoder timestamps must fall inside the recording.")
            if timestamp <= previous or flag not in ("0", "1"):
                raise ValueError("Encoder times must increase and encoder_index must be 0 or 1.")
            previous = timestamp
            if flag == "1":
                markers.append(timestamp)
    except (UnicodeError, csv.Error) as exc:
        raise ValueError("Use a valid UTF-8 encoder CSV.") from exc
    if len(markers) < 2 or markers[1] >= duration_s:
        raise ValueError("Encoder reference must include at least two turn starts inside the recording.")
    return np.asarray(markers, dtype=float)


def waveform(audio: np.ndarray) -> dict:
    edges = np.linspace(0, len(audio), min(len(audio), WAVEFORM_POINTS) + 1, dtype=int)
    peaks = [[round(float(audio[a:b].min()), 5), round(float(audio[a:b].max()), 5)]
             for a, b in zip(edges, edges[1:])]
    return {"duration_s": round(len(audio) / SAMPLE_RATE, 6), "peaks": peaks, "format": "min_max"}


def inspect(payload: bytes, encoder: bytes | None, *, filename: str, bundle: dict, gear_scope: tuple[str, ...]):
    audio = decode_wav(payload)
    duration = len(audio) / SAMPLE_RATE
    markers = encoder_markers(encoder, duration) if encoder is not None else None
    result = analyze_samples(audio, bundle, markers, audio_name=filename, gear_scope=gear_scope)
    return result, waveform(audio)
