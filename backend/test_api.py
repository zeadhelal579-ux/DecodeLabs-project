"""HTTP and persistence tests with the actual V1 model and Blender audio."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from .main import ROOT, Settings, create_app

RUNS = ROOT / "runs"
MODEL = RUNS / "audio_model/v1/gearbox_audio.joblib"
REFERENCE = (RUNS / "gearbox/phase_reference.csv").read_bytes()
FAULTY = (RUNS / "gearbox/audio/gearbox_faulty.wav").read_bytes()
HEALTHY = (RUNS / "gearbox/audio/gearbox_healthy.wav").read_bytes()
API = "/api/v1"


class ApiTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory(prefix="gearbox-api-test-"))
        self.config = Settings(Path(folder) / "monitoring.sqlite3", MODEL,
                               sensor_map={"GBX-01": {"MIC-01": ["G16", "G17", "G18"]}})
        self.client = self.enterContext(TestClient(create_app(self.config)))

    def upload(self, wav=FAULTY, *, capture="turns-01", encoder=REFERENCE, source="simulation", **data):
        files = {"audio": ("gearbox.wav", wav, "audio/wav")}
        if encoder is not None:
            files["encoder"] = ("encoder.csv", encoder, "text/csv")
        fields = {"machine_id": "GBX-01", "sensor_id": "MIC-01", "source": source, **data}
        if capture is not None:
            fields["capture_id"] = capture
        return self.client.post(f"{API}/recordings", files=files, data=fields)

    def test_blender_to_reviewed_alert_and_playback(self):
        self.assertEqual(self.client.get("/health").json()["model"], "mlp")
        result = self.upload(captured_at="2026-12-06T12:00:00+02:00")
        self.assertEqual(result.status_code, 201, result.text)
        record = result.json()
        self.assertEqual(record["captured_at"], "2026-12-06T10:00:00.000000+00:00")
        self.assertEqual(record["status"], "repeating_fault_detected")
        for event, expected in zip(record["events"], (3.5, 11.5), strict=True):
            self.assertAlmostEqual(event["time_s"], expected, places=2)
            self.assertEqual(event["sector"], 4)

        alert, = record["alerts"]
        self.assertEqual(alert["event_count"], 2)
        self.assertEqual(alert["candidate_gear_ids"], ["G16", "G17", "G18"])
        self.assertEqual(alert["review_status"], "new")
        self.assertEqual(result.headers["Location"], f"{API}/recordings/{record['id']}")
        self.assertEqual(self.client.get(result.headers["Location"]).json(), record)

        wave = self.client.get(record["waveform_url"]).json()
        self.assertEqual(wave["duration_s"], 16)
        self.assertEqual(len(wave["peaks"]), 512)
        self.assertTrue(all(lo <= hi for lo, hi in wave["peaks"]))

        wav_url = record["audio_url"]
        full = self.client.get(wav_url)
        self.assertEqual((full.status_code, full.content), (200, FAULTY))
        self.assertEqual(self.client.head(wav_url).headers["content-length"], str(len(FAULTY)))
        partial = self.client.get(wav_url, headers={"Range": "bytes=48-175"})
        self.assertEqual((partial.status_code, partial.content), (206, FAULTY[48:176]))
        self.assertEqual(partial.headers["Content-Range"], f"bytes 48-175/{len(FAULTY)}")
        suffix = self.client.get(wav_url, headers={"Range": "bytes=-20"})
        self.assertEqual(suffix.content, FAULTY[-20:])
        self.assertEqual(self.client.get(wav_url, headers={"Range": "bytes=999999999-"}).status_code, 416)

        review_url = f"{API}/alerts/{alert['id']}/review"
        reviewed = self.client.post(review_url).json()
        self.assertEqual(reviewed["review_status"], "reviewed")
        self.assertEqual(self.client.post(review_url).json()["reviewed_at"], reviewed["reviewed_at"])
        self.assertFalse(self.client.get(f"{API}/alerts?review_status=new").json()["items"])
        self.assertEqual(self.client.get(f"{API}/machines").json()[0]["new_alerts"], 0)

    def test_healthy_and_missing_encoder_statuses(self):
        correct = self.upload(HEALTHY, capture="healthy-01")
        self.assertEqual(correct.status_code, 201, correct.text)
        self.assertEqual(correct.json()["alert_count"], 0)
        self.assertEqual(correct.json()["status"], "no_repeating_fault_detected")
        missing = self.upload(encoder=None, capture="no-encoder")
        self.assertEqual(missing.status_code, 201, missing.text)
        self.assertEqual(missing.json()["status"], "phase_reference_missing")
        self.assertEqual(missing.json()["alert_count"], 0)
        self.assertTrue(missing.json()["events"])
        self.assertTrue(all(event["sector"] is None for event in missing.json()["events"]))

    def test_idempotence_and_capture_id_conflicts(self):
        uploaded = self.upload()
        again = self.upload()
        self.assertEqual((uploaded.status_code, again.status_code), (201, 200))
        self.assertEqual(uploaded.json()["id"], again.json()["id"])
        self.assertEqual(self.upload(HEALTHY).status_code, 409)
        self.assertEqual(len(self.client.get(f"{API}/alerts").json()["items"]), 1)
        self.assertEqual(len(self.client.get(f"{API}/recordings").json()["items"]), 1)

    def test_two_concurrent_retries_persist_once(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = list(pool.map(lambda _: self.upload(), range(2)))
        self.assertEqual(sorted([first.status_code, second.status_code]), [200, 201])
        self.assertEqual(first.json()["id"], second.json()["id"])
        self.assertEqual(len(self.client.get(f"{API}/alerts").json()["items"]), 1)

    def test_validation_and_unknown_ids(self):
        self.assertEqual(self.upload(b"not a WAV").status_code, 422)
        self.assertEqual(self.upload(FAULTY[:-100]).status_code, 422)
        self.assertEqual(self.upload(encoder=b"time_s,encoder_index\n0,1\n-1,1").status_code, 422)
        self.assertEqual(self.upload(encoder=b"time_s,encoder_index\n0,1\n20,1").status_code, 422)
        self.assertEqual(self.upload(encoder=b"time_s,encoder_index\n0,1\n0,1").status_code, 422)
        self.assertEqual(self.upload(captured_at="2026-12-06T12:00:00").status_code, 422)
        self.assertEqual(self.upload(machine_id="../invalid").status_code, 422)
        self.assertEqual(self.client.get(f"{API}/recordings/{'0' * 32}").status_code, 404)
        self.assertFalse(self.client.get(f"{API}/recordings").json()["items"])

    def test_upload_limit_and_frontend_cors(self):
        with patch("backend.processing.MAX_WAV_BYTES", 1024):
            self.assertEqual(self.upload().status_code, 413)
        with patch("backend.main.UPLOAD_LIMIT", 1024):
            with TestClient(create_app(self.config)) as small_client:
                payload = {"audio": ("recording.wav", FAULTY, "audio/wav")}
                data = {"machine_id": "GBX-01", "sensor_id": "MIC-01"}
                response = small_client.post(f"{API}/recordings", files=payload, data=data)
                self.assertEqual(response.status_code, 413)
        preflight = self.client.options(f"{API}/recordings", headers={
            "Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "POST",
        })
        self.assertEqual(preflight.status_code, 200)
        self.assertEqual(preflight.headers["Access-Control-Allow-Origin"], "http://127.0.0.1:5173")

    def test_source_filters_pagination_and_persistence(self):
        simulated = self.upload(HEALTHY, capture="sim-01")
        field = self.upload(capture="field-01", source="field")
        self.assertEqual((simulated.status_code, field.status_code), (201, 201))
        self.assertEqual(len(self.client.get(f"{API}/alerts?source=simulation").json()["items"]), 0)
        self.assertEqual(len(self.client.get(f"{API}/machines?source=field").json()), 1)
        page = self.client.get(f"{API}/recordings?limit=1").json()
        self.assertTrue(page["has_more"])
        self.assertFalse(self.client.get(f"{API}/recordings?limit=1&offset=1").json()["has_more"])
        with TestClient(create_app(self.config)) as restarted:
            saved = restarted.get(f"{API}/recordings/{field.json()['id']}")
            self.assertEqual(saved.status_code, 200)
            self.assertEqual(saved.json(), field.json())


if __name__ == "__main__":
    unittest.main()
