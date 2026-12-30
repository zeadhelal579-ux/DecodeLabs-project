"""Render unique synthetic recordings and reference pulses for the six-machine demo."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .acoustics import SAMPLE_RATE, write_wav

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "frontend/src/machines.json"
PILOT = ROOT / "runs/gearbox"
DEFAULT_OUTPUT = ROOT / "runs/gearbox-fleet"
SENSOR = "MIC-01"
REVOLUTIONS = 3

# Each profile defines motor tones, tooth-mesh resonances and a different speed and load color.
# A fault fraction denotes the position within an encoder revolution, independent of duration.
PROFILES = {
    "CVR-02": {"motor": [38, 76, 154], "mesh": [132, 276, 448], "teeth": 18, "noise": .007,
               "mode": "conveyor", "fault": None, "scope": ["G03", "G04", "G05"]},
    "PMP-03": {"motor": [72, 144, 218], "mesh": [260, 390, 540], "teeth": 16, "noise": .010,
               "mode": "pump", "fault": .29, "scope": ["G02", "G03"], "ring": [885, 1510, 2380]},
    "MIX-04": {"motor": [31, 63, 96], "mesh": [158, 242, 473], "teeth": 30, "noise": .008,
               "mode": "mixer", "fault": None, "scope": ["G01", "G02", "G04"]},
    "ROL-05": {"motor": [48, 97, 146], "mesh": [116, 334, 620], "teeth": 26, "noise": .009,
               "mode": "roller", "fault": .72, "scope": ["G08", "G09", "G10"], "ring": [760, 1270, 2190]},
    "PKG-06": {"motor": [113, 227, 302], "mesh": [178, 337, 598], "teeth": 22, "noise": .006,
               "mode": "indexer", "fault": None, "scope": ["G06", "G07", "G08"]},
}


def machines() -> list[dict]:
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def sensor_map() -> dict:
    """Return the illustrative microphone coverage map for local seeding."""
    return {"GBX-01": {SENSOR: ["G16", "G17", "G18"]},
            **{key: {SENSOR: value["scope"]} for key, value in PROFILES.items()}}


def signal_for(profile: dict, period: float, seed: int) -> tuple[np.ndarray, list[float]]:
    rng = np.random.default_rng(seed)
    duration = period * REVOLUTIONS
    time = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    tau = 2 * np.pi
    motor_levels = [0.048, 0.025, 0.013]
    tone = sum(level * np.sin(tau * freq * time + rng.uniform(0, tau))
               for level, freq in zip(motor_levels, profile["motor"]))

    speed = profile["teeth"] / period
    mesh_wave = np.cos(tau * speed * time)
    mesh_envelope = .5 + .5 * mesh_wave * mesh_wave
    mesh = mesh_envelope * sum(level * np.sin(tau * freq * time)
                               for level, freq in zip([.023, .014, .009], profile["mesh"]))
    noise = rng.normal(0, profile["noise"], time.size)
    mode = profile["mode"]
    if mode == "conveyor":
        load = .82 + .18 * np.sin(tau * .48 * time)
    elif mode == "pump":
        load = .73 + .27 * np.abs(np.sin(tau * 3.5 * time))
    elif mode == "mixer":
        load = .61 + .28 * np.sin(tau * .40 * time) + .11 * np.cos(tau * .81 * time)
    elif mode == "roller":
        load = .77 + .23 * np.sin(tau * .85 * time)
        tone += .024 * np.sin(tau * 25 * time)
    else:
        load = .48 + .52 * np.abs(np.sin(tau * 1.7 * time)) ** 3
    audio = tone * load + mesh + noise
    audio *= np.clip(np.minimum(time, duration - time) / .07, 0, 1)

    faults = []
    if profile["fault"] is not None:
        impulse_time = np.arange(round(.15 * SAMPLE_RATE)) / SAMPLE_RATE
        ring = sum(level * np.sin(tau * freq * impulse_time)
                   for level, freq in zip([.30, .18, .11], profile["ring"]))
        decay = 36 if mode == "pump" else 29
        ring *= np.exp(-decay * impulse_time)
        ring += rng.normal(0, .13, ring.size) * np.exp(-215 * impulse_time)
        for turn in range(REVOLUTIONS):
            start = round((turn + profile["fault"]) * period * SAMPLE_RATE)
            audio[start:start + ring.size] += ring * (1 - .065 * turn)
            faults.append(start / SAMPLE_RATE)
    return audio, faults


def build(output: Path) -> list[dict]:
    output.mkdir(parents=True, exist_ok=True)
    reference = []
    for index, machine in enumerate(machines()):
        name, period = machine["id"], machine["period"]
        if name not in PROFILES:
            continue
        profile = PROFILES[name]
        folder = output / name
        folder.mkdir(exist_ok=True)
        audio, faults = signal_for(profile, period, 41 + index)
        wav = folder / f"{name}_{profile['mode']}.wav"
        write_wav(wav, audio)
        encoder = folder / "phase_reference.csv"
        with encoder.open("w", encoding="utf-8", newline="") as handle:
            rows = csv.writer(handle)
            rows.writerow(["time_s", "encoder_index"])
            rows.writerows((f"{turn * period:.6f}", 1) for turn in range(REVOLUTIONS + 1))
        ids = {gear["id"] for gear in machine["gears"]}
        if not set(profile["scope"]) <= ids:
            raise ValueError(f"Sensor scope includes an unknown gear on {name}")
        reference.append({
            "machine_id": name, "source": "simulation", "sensor_id": SENSOR, "gears": len(ids),
            "audio": str(wav.relative_to(output)), "encoder": str(encoder.relative_to(output)),
            "period_s": period, "fault_times_s": faults,
            "expected_sector": int(profile["fault"] * 8) + 1 if faults else None,
        })
    (output / "manifest.json").write_text(json.dumps(reference, indent=2) + "\n", encoding="utf-8")
    return reference


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--sensor-map", action="store_true")
    args = parser.parse_args()
    print(json.dumps(sensor_map() if args.sensor_map else build(args.out), indent=2))


if __name__ == "__main__":
    main()
