"""Create the presentation's multi-fault recordings and simulator ground truth."""

from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path

import numpy as np

from .acoustics import SAMPLE_RATE, write_wav
from .fleet import PILOT, PROFILES, REVOLUTIONS, ROOT, SENSOR, machines, sensor_map, signal_for

OUTPUT = ROOT / "runs/gearbox-showcase"
SCENARIOS = ROOT / "frontend/src/fault-showcase.json"
SIGNATURES = {
    "crack": ((820, 1420, 2310), 34, .17),
    "chip": ((940, 1550, 2470), 45, .16),
    "wear": ((740, 1220, 2090), 27, .13),
}


def configuration() -> dict:
    return json.loads(SCENARIOS.read_text(encoding="utf-8"))


def showcase_sensor_map() -> dict:
    mapping = sensor_map()
    for machine, faults in configuration()["machines"].items():
        indices = {int(fault["gearId"][1:]) for fault in faults}
        layout_size = len(next(layout for layout in machines() if layout["id"] == machine)["gears"])
        if machine != "GBX-01":
            # Illustrative sensor coverage near fault locations. Exact injected IDs
            # remain in the scenario manifest and are never passed to the model.
            scope = {near for index in indices for near in (index - 1, index, index + 1)
                     if 1 <= near <= layout_size}
            mapping[machine] = {SENSOR: [f"G{index:02}" for index in sorted(scope)]}
    return mapping


def add_fault(audio, period, fault, rng) -> list[float]:
    frequencies, decay, noise = SIGNATURES[fault["kind"]]
    t = np.arange(round(.15 * SAMPLE_RATE)) / SAMPLE_RATE
    shape = sum(level * np.sin(2 * np.pi * hz * t)
                for level, hz in zip((.31, .20, .12), frequencies))
    shape *= np.exp(-decay * t)
    shape += rng.normal(0, noise, t.size) * np.exp(-214 * t)
    times = []
    for turn in range(REVOLUTIONS):
        start = round((turn + fault["phase"]) * period * SAMPLE_RATE)
        size = min(shape.size, audio.size - start)
        audio[start:start + size] += shape[:size] * (1 - .035 * turn)
        times.append(start / SAMPLE_RATE)
    return times


def build_showcase(output: Path = OUTPUT) -> list[dict]:
    spec = configuration()
    output.mkdir(parents=True, exist_ok=True)
    manifest = []
    for index, machine in enumerate(machines()):
        key, period = machine["id"], machine["period"]
        faults = spec["machines"][key]
        known = {gear["id"] for gear in machine["gears"]}
        sectors = {int(fault["phase"] * 8) + 1 for fault in faults}
        if not faults or not {fault["gearId"] for fault in faults} <= known or len(sectors) != len(faults):
            raise ValueError(f"Invalid fault map for {key}")
        if key == "GBX-01":
            audio_path = PILOT / "audio" / "gearbox_faulty.wav"
            encoder = PILOT / "phase_reference.csv"
            events = [{**faults[0], "sector": 4, "times_s": [3.5, 11.5]}]
        else:
            folder = output / key
            folder.mkdir(exist_ok=True)
            rng = np.random.default_rng(813 + index)
            audio, _ = signal_for({**PROFILES[key], "fault": None}, period, 41 + index)
            events = [
                {**fault, "sector": int(fault["phase"] * 8) + 1,
                 "times_s": add_fault(audio, period, fault, rng)}
                for fault in faults
            ]
            audio_path = folder / (key + "_fault_showcase.wav")
            encoder = folder / "phase_reference.csv"
            write_wav(audio_path, audio)
            with encoder.open("w", encoding="utf-8", newline="") as handle:
                rows = csv.writer(handle)
                rows.writerow(["time_s", "encoder_index"])
                rows.writerows((f"{turn * period:.6f}", 1) for turn in range(REVOLUTIONS + 1))
        manifest.append({
            "machine_id": key, "capture_id": spec["captureId"], "gear_count": len(known),
            "sensor_id": SENSOR, "audio": str(audio_path), "encoder": str(encoder),
            "period_s": period, "injected_faults": events,
        })
    # Persist paths relative to manifest.json. The live uploader uses the original paths.
    portable = [
        {**row, "audio": os.path.relpath(row["audio"], output),
         "encoder": os.path.relpath(row["encoder"], output)}
        for row in manifest
    ]
    (output / "manifest.json").write_text(json.dumps(portable, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sensor-map", action="store_true")
    args = parser.parse_args()
    print(json.dumps(showcase_sensor_map() if args.sensor_map else build_showcase(), indent=2))


if __name__ == "__main__":
    main()
