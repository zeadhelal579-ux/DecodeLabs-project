"""SQLite persistence for recording metadata, audio and reviewed alerts."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from uuid import uuid4


RECORD_COLUMNS = """
    id, machine_id, sensor_id, source, capture_id, filename, captured_at, created_at,
    duration_s, model, model_version, threshold, status, encoder_index_available,
    event_count, alert_count
"""

ALERT_SELECT = """
    SELECT a.id, a.recording_id, r.machine_id, r.sensor_id, r.source, a.sector,
           a.phase_deg, a.first_event_s, a.last_event_s, a.event_count, a.score,
           a.candidate_gear_ids, a.created_at, a.reviewed_at
    FROM alerts a JOIN recordings r ON r.id = a.recording_id
"""

SCHEMA = """
CREATE TABLE IF NOT EXISTS recordings (
    id TEXT PRIMARY KEY,
    fingerprint TEXT NOT NULL UNIQUE,
    machine_id TEXT NOT NULL,
    sensor_id TEXT NOT NULL,
    source TEXT NOT NULL CHECK(source IN ('simulation', 'field')),
    capture_id TEXT,
    filename TEXT NOT NULL,
    captured_at TEXT,
    created_at TEXT NOT NULL,
    duration_s REAL NOT NULL,
    model TEXT NOT NULL,
    model_version TEXT NOT NULL,
    threshold REAL NOT NULL,
    status TEXT NOT NULL,
    encoder_index_available INTEGER NOT NULL,
    event_count INTEGER NOT NULL,
    alert_count INTEGER NOT NULL,
    events TEXT NOT NULL,
    gear_scope_source TEXT,
    UNIQUE (machine_id, sensor_id, capture_id)
);
CREATE TABLE IF NOT EXISTS media (
    recording_id TEXT NOT NULL UNIQUE REFERENCES recordings(id),
    audio BLOB NOT NULL,
    encoder BLOB,
    waveform TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alerts (
    id TEXT PRIMARY KEY,
    recording_id TEXT NOT NULL REFERENCES recordings(id),
    sector INTEGER NOT NULL CHECK(sector BETWEEN 1 AND 8),
    phase_deg REAL NOT NULL,
    first_event_s REAL NOT NULL,
    last_event_s REAL NOT NULL,
    event_count INTEGER NOT NULL,
    score REAL NOT NULL,
    candidate_gear_ids TEXT NOT NULL,
    created_at TEXT NOT NULL,
    reviewed_at TEXT,
    UNIQUE (recording_id, sector)
);
CREATE INDEX IF NOT EXISTS recordings_machine_source_idx ON recordings(machine_id, source, created_at);
CREATE INDEX IF NOT EXISTS alerts_review_idx ON alerts(reviewed_at, created_at);
"""


class CaptureConflict(Exception):
    """The same capture identifier was used with a different request."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def recording_row(row) -> dict:
    result = dict(row)
    result["encoder_index_available"] = bool(result["encoder_index_available"])
    recording_id = result["id"]
    result["audio_url"] = f"/api/v1/recordings/{recording_id}/audio"
    result["waveform_url"] = f"/api/v1/recordings/{recording_id}/waveform"
    return result


def alert_row(row) -> dict:
    result = dict(row)
    result["candidate_gear_ids"] = json.loads(result["candidate_gear_ids"])
    result["review_status"] = "reviewed" if result["reviewed_at"] else "new"
    return result


def filter_sql(pairs) -> tuple[str, list]:
    enabled = [(column, value) for column, value in pairs if value is not None]
    if not enabled:
        return "", []
    return " WHERE " + " AND ".join(f"{column} = ?" for column, _ in enabled), [
        value for _, value in enabled
    ]


class Store:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.execute("PRAGMA foreign_keys = ON")
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)

    def existing(self, fingerprint, metadata) -> str | None:
        with self.connect() as db:
            return self._existing(db, fingerprint, metadata)

    @staticmethod
    def _existing(db, fingerprint, metadata) -> str | None:
        hit = db.execute("SELECT id FROM recordings WHERE fingerprint = ?", (fingerprint,)).fetchone()
        if hit:
            return hit["id"]
        if metadata["capture_id"] is not None:
            match = db.execute(
                "SELECT 1 FROM recordings WHERE machine_id = ? AND sensor_id = ? AND capture_id = ?",
                (metadata["machine_id"], metadata["sensor_id"], metadata["capture_id"]),
            ).fetchone()
            if match:
                raise CaptureConflict
        return None

    def create(self, fingerprint, metadata, result, model_version, audio, encoder, waveform):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            duplicate = self._existing(db, fingerprint, metadata)
            if duplicate:
                return duplicate, False
            recording_id = uuid4().hex
            now = utc_now()
            events = result["events"]
            groups = {}
            for event in events:
                if event["sector"] is not None:
                    groups.setdefault(event["sector"], []).append(event)
            row = {
                **metadata, "id": recording_id, "fingerprint": fingerprint, "created_at": now,
                "duration_s": result["duration_s"], "model": result["model"], "model_version": model_version,
                "threshold": result["threshold"], "status": result["status"],
                "encoder_index_available": result["encoder_index_available"], "event_count": len(events),
                "alert_count": len(groups), "events": json.dumps(events),
                "gear_scope_source": result["gear_scope_source"],
            }
            columns = ", ".join(row)
            values = ", ".join(f":{column}" for column in row)
            db.execute(f"INSERT INTO recordings ({columns}) VALUES ({values})", row)
            db.execute(
                "INSERT INTO media (recording_id, audio, encoder, waveform) VALUES (?, ?, ?, ?)",
                (recording_id, audio, encoder, json.dumps(waveform)),
            )
            for sector, group in groups.items():
                top = max(group, key=lambda event: event["score"])
                db.execute(
                    """INSERT INTO alerts (id, recording_id, sector, phase_deg, first_event_s, last_event_s,
                                           event_count, score, candidate_gear_ids, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (uuid4().hex, recording_id, sector, top["phase_deg"],
                     min(e["time_s"] for e in group), max(e["time_s"] for e in group),
                     len(group), top["score"], json.dumps(top["candidate_gear_ids"]), now),
                )
            return recording_id, True

    def recording(self, recording_id) -> dict | None:
        with self.connect() as db:
            row = db.execute(
                f"SELECT {RECORD_COLUMNS}, events, gear_scope_source FROM recordings WHERE id = ?",
                (recording_id,),
            ).fetchone()
            if row is None:
                return None
            result = recording_row(row)
            result["events"] = json.loads(result["events"])
            result["alerts"] = [alert_row(a) for a in db.execute(
                ALERT_SELECT + " WHERE a.recording_id = ? ORDER BY a.first_event_s, a.id", (recording_id,),
            )]
            return result

    def recordings(self, machine_id, source, limit, offset) -> list[dict]:
        where, args = filter_sql((("machine_id", machine_id), ("source", source)))
        with self.connect() as db:
            rows = db.execute(
                f"SELECT {RECORD_COLUMNS} FROM recordings {where} "
                "ORDER BY COALESCE(captured_at, created_at) DESC, id DESC LIMIT ? OFFSET ?",
                (*args, limit, offset),
            )
            return [recording_row(row) for row in rows]

    def alerts(self, machine_id, source, review_status, limit, offset) -> list[dict]:
        where, args = filter_sql((("r.machine_id", machine_id), ("r.source", source)))
        if review_status is not None:
            connector = " AND " if where else " WHERE "
            where += connector + ("a.reviewed_at IS NULL" if review_status == "new" else "a.reviewed_at IS NOT NULL")
        with self.connect() as db:
            rows = db.execute(
                ALERT_SELECT + where + " ORDER BY a.created_at DESC, a.id DESC LIMIT ? OFFSET ?",
                (*args, limit, offset),
            )
            return [alert_row(row) for row in rows]

    def alert(self, alert_id, *, review=False) -> dict | None:
        with self.connect() as db:
            if review:
                db.execute("UPDATE alerts SET reviewed_at = COALESCE(reviewed_at, ?) WHERE id = ?",
                           (utc_now(), alert_id))
            row = db.execute(ALERT_SELECT + " WHERE a.id = ?", (alert_id,)).fetchone()
            return alert_row(row) if row else None

    def machines(self, source) -> list[dict]:
        where, args = filter_sql((("source", source),))
        with self.connect() as db:
            rows = db.execute(f"""
                WITH filtered AS (SELECT * FROM recordings {where}),
                ranked AS (
                    SELECT id, machine_id, status, COALESCE(captured_at, created_at) AS last_recorded_at,
                           ROW_NUMBER() OVER (PARTITION BY machine_id
                           ORDER BY COALESCE(captured_at, created_at) DESC, id DESC) AS rn,
                           COUNT(*) OVER (PARTITION BY machine_id) AS recordings
                    FROM filtered
                ),
                attention AS (
                    SELECT r.machine_id, SUM(a.reviewed_at IS NULL) AS new_alerts, COUNT(*) AS alerts
                    FROM filtered r JOIN alerts a ON r.id = a.recording_id GROUP BY r.machine_id
                )
                SELECT l.machine_id, l.id AS latest_recording_id, l.status AS latest_status,
                       l.last_recorded_at, l.recordings, COALESCE(a.alerts, 0) AS alerts,
                       COALESCE(a.new_alerts, 0) AS new_alerts
                FROM ranked l LEFT JOIN attention a ON l.machine_id = a.machine_id
                WHERE l.rn = 1 ORDER BY l.machine_id
                """, args)
            return [dict(row) for row in rows]

    def waveform(self, recording_id) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT waveform FROM media WHERE recording_id = ?", (recording_id,)).fetchone()
            return json.loads(row["waveform"]) if row else None

    def media_size(self, recording_id) -> int | None:
        with self.connect() as db:
            row = db.execute("SELECT LENGTH(audio) AS size FROM media WHERE recording_id = ?", (recording_id,)).fetchone()
            return row["size"] if row else None

    def audio_bytes(self, recording_id, start, length) -> bytes:
        with self.connect() as db:
            row = db.execute("SELECT rowid FROM media WHERE recording_id = ?", (recording_id,)).fetchone()
            with db.blobopen("media", "audio", row["rowid"], readonly=True) as stream:
                stream.seek(start)
                return stream.read(length)
