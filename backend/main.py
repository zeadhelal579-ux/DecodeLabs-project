"""DecodeLabs gearbox monitoring API."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import re
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, StringConstraints, ValidationError

from audio_model.infer import load_bundle

from . import processing
from .schemas import Alert, Health, Machine, Page, Recording, RecordingDetail, ReviewStatus, Source, Waveform
from .storage import CaptureConflict, Store


ROOT = Path(__file__).resolve().parents[1]
API = "/api/v1"
UPLOAD_LIMIT = processing.MAX_WAV_BYTES + processing.MAX_ENCODER_BYTES + 128 * 1024
ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"
Identifier = Annotated[str, StringConstraints(pattern=ID_PATTERN)]
RecordId = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
RANGE = re.compile(r"^bytes=(\d{0,16})-(\d{0,16})$")
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Settings:
    database: Path
    model_path: Path
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
    sensor_map: dict[str, dict[str, list[str]]] | None = None

    @classmethod
    def from_env(cls) -> Settings:
        defaults = ",".join(cls.cors_origins)
        model = ROOT / "runs/audio_model/v2/gearbox_audio.joblib"
        if not model.is_file():
            model = ROOT / "runs/audio_model/v1/gearbox_audio.joblib"
        return cls(
            database=Path(os.environ.get("GEARBOX_DB", ROOT / "runs/backend/monitoring.sqlite3")),
            model_path=Path(os.environ.get("GEARBOX_MODEL", model)),
            cors_origins=tuple(x.strip() for x in os.environ.get("GEARBOX_CORS_ORIGINS", defaults).split(",")
                               if x.strip()),
            sensor_map=json.loads(os.environ.get("GEARBOX_SENSOR_MAP", "{}")),
        )


class Sensors(BaseModel):
    mapping: dict[Identifier, dict[Identifier, list[Identifier]]]


def upload_bytes(upload: UploadFile, limit: int, label: str) -> bytes:
    if upload.size is not None and upload.size > limit:
        raise HTTPException(413, f"{label} exceeds the upload limit.")
    contents = upload.file.read(limit + 1)
    if len(contents) > limit:
        raise HTTPException(413, f"{label} exceeds the upload limit.")
    if not contents:
        raise HTTPException(422, f"{label} is empty.")
    return contents


def fingerprint(metadata, audio: bytes, encoder: bytes | None) -> str:
    input_values = {key: value for key, value in metadata.items() if key != "filename"}
    data = {
        **input_values, "audio_sha256": sha256(audio).hexdigest(),
        "encoder_sha256": sha256(encoder).hexdigest() if encoder is not None else None,
    }
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def page(items, limit, offset):
    return {"items": items[:limit], "limit": limit, "offset": offset, "has_more": len(items) > limit}


def byte_range(header: str, size: int) -> tuple[int, int]:
    match = RANGE.fullmatch(header.strip())
    if match:
        first, last = match.groups()
        if first:
            start = int(first)
            end = min(int(last), size - 1) if last else size - 1
            if 0 <= start <= end:
                return start, end
        elif last and int(last) > 0:
            return max(0, size - int(last)), size - 1
    raise HTTPException(416, "Range not satisfiable.", headers={"Content-Range": f"bytes */{size}",
                                                               "Accept-Ranges": "bytes"})


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings.from_env()
    store = Store(config.database)

    @asynccontextmanager
    async def lifespan(application):
        store.initialize()
        model_bytes = config.model_path.read_bytes()
        bundle = load_bundle(BytesIO(model_bytes))
        model_hash = sha256(model_bytes).hexdigest()
        application.state.bundle = bundle
        application.state.model_version = f"{config.model_path.parent.name}:{model_hash[:12]}"
        try:
            application.state.sensors = Sensors(mapping=config.sensor_map or {}).mapping
        except ValidationError as exc:
            raise RuntimeError("GEARBOX_SENSOR_MAP must map machine IDs to sensor IDs and lists of gears.") from exc
        yield

    app = FastAPI(
        title="DecodeLabs Gearbox Monitoring", version="1.0.0", lifespan=lifespan,
        description="Upload gearbox recordings, inspect recurrent acoustic events and review maintenance alerts.",
        max_body_size=UPLOAD_LIMIT,
    )
    app.add_middleware(CORSMiddleware, allow_origins=list(config.cors_origins),
                       allow_methods=["GET", "HEAD", "POST"], allow_headers=["Content-Type", "Range"],
                       expose_headers=["Accept-Ranges", "Content-Range", "Location"])

    @app.get("/health", response_model=Health, tags=["service"])
    def health(request: Request):
        return {"status": "ok", "model": request.app.state.bundle["preferred_by_validation"],
                "model_version": request.app.state.model_version}

    @app.get(f"{API}/machines", response_model=list[Machine], tags=["machines"])
    def machines(source: Source | None = None):
        return store.machines(source)

    @app.post(f"{API}/recordings", response_model=RecordingDetail, status_code=201,
              responses={200: {"model": RecordingDetail, "description": "Existing capture returned"},
                         409: {"description": "Capture identifier is already in use"},
                         413: {"description": "Recording or encoder file too large"}}, tags=["recordings"])
    def ingest(
        request: Request,
        response: Response,
        machine_id: Annotated[Identifier, Form()],
        sensor_id: Annotated[Identifier, Form()],
        audio: Annotated[UploadFile, File(description="PCM WAV recording")],
        source: Annotated[Source, Form()] = "simulation",
        capture_id: Annotated[Identifier | None, Form()] = None,
        captured_at: Annotated[datetime | None, Form(description="Timezone-aware capture start")] = None,
        encoder: Annotated[UploadFile | None, File(description="Encoder index CSV")] = None,
    ):
        if captured_at is not None and captured_at.utcoffset() is None:
            raise HTTPException(422, "captured_at must include a timezone.")
        original = (audio.filename or "recording.wav").replace("\\", "/").rsplit("/", 1)[-1].strip()
        metadata = {
            "machine_id": machine_id, "sensor_id": sensor_id, "source": source, "capture_id": capture_id,
            "filename": original[:128] or "recording.wav",
            "captured_at": captured_at.astimezone(timezone.utc).isoformat(timespec="microseconds")
            if captured_at is not None else None,
        }
        payload = upload_bytes(audio, processing.MAX_WAV_BYTES, "WAV")
        reference = upload_bytes(encoder, processing.MAX_ENCODER_BYTES, "Encoder CSV") if encoder else None
        digest = fingerprint(metadata, payload, reference)

        def conflict():
            return HTTPException(409, "This capture_id already refers to different data for the machine and sensor.")

        try:
            recording_id = store.existing(digest, metadata)
        except CaptureConflict:
            raise conflict() from None

        created = False
        if recording_id is None:
            state = request.app.state
            scope = tuple(state.sensors.get(machine_id, {}).get(sensor_id, []))
            try:
                result, peaks = processing.inspect(payload, reference, filename=metadata["filename"],
                                                   bundle=state.bundle, gear_scope=scope)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            try:
                recording_id, created = store.create(digest, metadata, result, state.model_version,
                                                      payload, reference, peaks)
            except CaptureConflict:
                raise conflict() from None
            if created:
                logger.info("Analyzed recording %s for %s/%s (%s)", recording_id, machine_id, sensor_id, result["status"])

        response.status_code = 201 if created else 200
        response.headers["Location"] = f"{API}/recordings/{recording_id}"
        return store.recording(recording_id)

    @app.get(f"{API}/recordings", response_model=Page[Recording], tags=["recordings"])
    def recordings(machine_id: Identifier | None = None, source: Source | None = None,
                   limit: Limit = 20, offset: Offset = 0):
        return page(store.recordings(machine_id, source, limit + 1, offset), limit, offset)

    @app.get(f"{API}/recordings/{{recording_id}}", response_model=RecordingDetail, tags=["recordings"])
    def recording(recording_id: RecordId):
        detail = store.recording(recording_id)
        if detail is None:
            raise HTTPException(404, "Recording not found.")
        return detail

    @app.get(f"{API}/recordings/{{recording_id}}/waveform", response_model=Waveform, tags=["recordings"])
    def waveform(recording_id: RecordId):
        peaks = store.waveform(recording_id)
        if peaks is None:
            raise HTTPException(404, "Recording not found.")
        return peaks

    @app.get(f"{API}/recordings/{{recording_id}}/audio", response_class=Response,
             responses={200: {"content": {"audio/wav": {}}},
                        206: {"description": "Partial WAV", "content": {"audio/wav": {}}}},
             tags=["recordings"])
    @app.head(f"{API}/recordings/{{recording_id}}/audio", include_in_schema=False)
    def play_audio(recording_id: RecordId, request: Request):
        size = store.media_size(recording_id)
        if size is None:
            raise HTTPException(404, "Recording not found.")
        selection = request.headers.get("range")
        start, end = byte_range(selection, size) if selection is not None else (0, size - 1)
        length = end - start + 1
        headers = {"Accept-Ranges": "bytes", "Content-Length": str(length),
                   "Content-Disposition": f'inline; filename="{recording_id}.wav"'}
        if selection is not None:
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        content = store.audio_bytes(recording_id, start, length) if request.method == "GET" else b""
        return Response(content, media_type="audio/wav", headers=headers,
                        status_code=206 if selection is not None else 200)

    @app.get(f"{API}/alerts", response_model=Page[Alert], tags=["alerts"])
    def alerts(machine_id: Identifier | None = None, source: Source | None = None,
               review_status: ReviewStatus | None = None, limit: Limit = 20, offset: Offset = 0):
        return page(store.alerts(machine_id, source, review_status, limit + 1, offset), limit, offset)

    @app.get(f"{API}/alerts/{{alert_id}}", response_model=Alert, tags=["alerts"])
    def alert(alert_id: RecordId):
        item = store.alert(alert_id)
        if item is None:
            raise HTTPException(404, "Alert not found.")
        return item

    @app.post(f"{API}/alerts/{{alert_id}}/review", response_model=Alert, tags=["alerts"])
    def review(alert_id: RecordId):
        item = store.alert(alert_id, review=True)
        if item is None:
            raise HTTPException(404, "Alert not found.")
        return item

    return app


app = create_app()
