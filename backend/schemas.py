"""JSON contracts shared with the monitoring frontend."""

from typing import Literal

from pydantic import BaseModel


Source = Literal["simulation", "field"]
RecordingStatus = Literal[
    "repeating_fault_detected", "no_repeating_fault_detected", "phase_reference_missing",
]
ReviewStatus = Literal["new", "reviewed"]


class Event(BaseModel):
    time_s: float
    score: float
    revolution: int | None
    sector: int | None
    phase_deg: float | None
    candidate_gear_ids: list[str]


class Alert(BaseModel):
    id: str
    recording_id: str
    machine_id: str
    sensor_id: str
    source: Source
    sector: int
    phase_deg: float
    first_event_s: float
    last_event_s: float
    event_count: int
    score: float
    candidate_gear_ids: list[str]
    created_at: str
    reviewed_at: str | None
    review_status: ReviewStatus


class Recording(BaseModel):
    id: str
    machine_id: str
    sensor_id: str
    source: Source
    capture_id: str | None
    filename: str
    captured_at: str | None
    created_at: str
    duration_s: float
    model: str
    model_version: str
    threshold: float
    status: RecordingStatus
    encoder_index_available: bool
    event_count: int
    alert_count: int
    audio_url: str
    waveform_url: str


class RecordingDetail(Recording):
    events: list[Event]
    alerts: list[Alert]
    gear_scope_source: Literal["configured_sensor_mapping"] | None


class Machine(BaseModel):
    machine_id: str
    latest_recording_id: str
    latest_status: RecordingStatus
    last_recorded_at: str
    recordings: int
    alerts: int
    new_alerts: int


class Waveform(BaseModel):
    duration_s: float
    format: Literal["min_max"]
    peaks: list[tuple[float, float]]


class Page[T](BaseModel):
    items: list[T]
    limit: int
    offset: int
    has_more: bool


class Health(BaseModel):
    status: Literal["ok"]
    model: str
    model_version: str
