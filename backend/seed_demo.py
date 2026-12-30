"""Register the Blender WAV samples and optional fleet recordings over HTTP."""

import argparse
from contextlib import ExitStack
import json
from pathlib import Path

import httpx2

from simulation.gearbox.fleet import DEFAULT_OUTPUT, PILOT, build
from simulation.gearbox.showcase import build_showcase


def upload(client, audio: Path, encoder: Path, *, machine: str, sensor: str, capture: str) -> dict:
    with ExitStack() as files:
        response = client.post(
            "/api/v1/recordings",
            files={
                "audio": (audio.name, files.enter_context(audio.open("rb")), "audio/wav"),
                "encoder": (encoder.name, files.enter_context(encoder.open("rb")), "text/csv"),
            },
            data={"machine_id": machine, "sensor_id": sensor, "source": "simulation", "capture_id": capture},
        )
    response.raise_for_status()
    result = response.json()
    return {
        "machine": machine, "sample": audio.name, "http_status": response.status_code,
        "id": result["id"], "status": result["status"], "events": result["event_count"],
        "sectors": [alert["sector"] for alert in result["alerts"]],
        "alerts": result["alert_count"],
    }


def seed(url: str, *, fleet: bool = False, fault_showcase: bool = False) -> list[dict]:
    rows = []
    with httpx2.Client(base_url=url.rstrip("/"), timeout=30, trust_env=False) as client:
        client.get("/health").raise_for_status()
        if not fault_showcase:
            for sample in ("healthy", "faulty"):
                rows.append(upload(client, PILOT / "audio" / f"gearbox_{sample}.wav", PILOT / "phase_reference.csv",
                                   machine="GBX-01", sensor="MIC-01", capture=f"BLENDER-{sample}-v1"))
        if fault_showcase:
            for row in build_showcase():
                rows.append(upload(client, Path(row["audio"]), Path(row["encoder"]),
                                   machine=row["machine_id"], sensor=row["sensor_id"], capture=row["capture_id"]))
        if fleet:
            for row in build(DEFAULT_OUTPUT):
                rows.append(upload(client, DEFAULT_OUTPUT / row["audio"], DEFAULT_OUTPUT / row["encoder"],
                                   machine=row["machine_id"], sensor=row["sensor_id"], capture="FLEET-DEMO-v1"))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--fleet", action="store_true", help="Include the additional five demonstration machines.")
    parser.add_argument("--fault-showcase", action="store_true", help="Seed all six multi-fault showcase captures.")
    args = parser.parse_args()
    print(json.dumps(seed(args.url, fleet=args.fleet, fault_showcase=args.fault_showcase), indent=2))


if __name__ == "__main__":
    main()
