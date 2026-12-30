"""Boosted acoustic classification with encoder-phase consensus."""

from __future__ import annotations

import numpy as np

from .detection import SECTORS, rotation_phase, score_model, select_events
from .features import add_transient_features


def acoustic_scores(audio, candidates, bundle):
    scores = score_model(candidates, bundle["boosting"])
    if bundle["feature_mode"] == "basic":
        return scores
    richer = add_transient_features(audio, candidates)
    temporal_scores = score_model(richer, bundle["temporal_boosting"])
    return temporal_scores if bundle["feature_mode"] == "contrast" else (scores + temporal_scores) * 0.5


def phase_events(candidates, scores, threshold, markers=None, *, tolerance=.012, support_ratio=.65):
    """Return at most one peak per turn for each accepted repeating phase."""
    if markers is None:
        return select_events(candidates, scores, threshold)

    indices = np.flatnonzero(scores >= threshold * support_ratio)
    if indices.size < 2:
        return []
    times = candidates.time_s[indices]
    scores = scores[indices]
    turns, phase = rotation_phase(times, markers)
    valid = np.isfinite(phase)
    available = valid.copy()
    events = []

    for anchor in np.argsort(-scores, kind="stable"):
        if scores[anchor] < threshold:
            break
        if not available[anchor]:
            continue
        distance = np.abs(phase - phase[anchor])
        neighborhood = available & (np.minimum(distance, 1 - distance) <= tolerance)
        matched_turns = np.unique(turns[neighborhood])
        if matched_turns.size < 2:
            continue
        group = []
        for turn in matched_turns:
            options = np.flatnonzero(neighborhood & (turns == turn))
            group.append(options[np.argmax(scores[options])])
        leading = sorted((scores[peak] for peak in group), reverse=True)
        if np.sqrt(leading[0] * leading[1]) < threshold:
            continue

        # Use one consensus sector for the group, so small encoder jitter at a
        # sector boundary does not create two duplicate maintenance alerts.
        directions = np.exp(2j * np.pi * phase[group])
        consensus = (np.angle(np.sum(directions * scores[group])) / (2 * np.pi)) % 1
        sector = min(SECTORS, int(consensus * SECTORS) + 1)
        for peak in group:
            events.append({"time_s": round(float(times[peak]), 6), "score": round(float(scores[peak]), 6),
                           "revolution": int(turns[peak]) + 1, "sector": sector,
                           "phase_deg": round(float(phase[peak] * 360), 3)})
        available[neighborhood] = False

    return sorted(events, key=lambda item: item["time_s"])
