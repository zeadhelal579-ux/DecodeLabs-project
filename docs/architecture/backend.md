# DecodeLabs · backend

backend لاستقبال الملفات وفحصها وحفظ النتائج

## حدود المسؤولية

frontend/src/main.tsx يرسل التسجيل عبر HTTP multipart إلى POST /api/v1/recordings في backend/main.py. تجمع processing.py النتائج وتخزنها storage.py في SQLite.

ترتبط الآلة بالحساس والتسجيل. يحتوي التسجيل على أحداث زمنية وقطاعات، ويُراجع التنبيه بعد سماع المقطع. النموذج V2 يطابق النبضات بمرحلة الدوران.

## التعامل مع الإخفاق

عند اختلاف الحساس أو مرجع التوقيت راجع خريطة الآلات وطول التسجيل. افحص GET /health وإصدار النموذج قبل إعادة الالتقاط.

## التشغيل والاختبار

Python 3.12 وuv وNode 24 وnpm وcurl وملفات runs. الواجهة على 5173 وخدمة التحليل على 8000. يلزم وجود ملف V2 في runs/audio_model/v2. يمكن تغيير المنفذين عبر GEARBOX_FRONTEND_PORT وGEARBOX_BACKEND_PORT.

بعد التثبيت شغّل من الجذر داخل بيئة المشروع

```bash
backend/.venv/bin/python -m unittest backend.test_api audio_model.test_boosted && npm --prefix frontend run build
```

## ملفات التنفيذ والرموز

- [__init__.py](../../backend/__init__.py)
- [main.py](../../backend/main.py) — `Settings`، `from_env`، `Sensors`، `upload_bytes`، `fingerprint`، `page`، `byte_range`، `create_app`، `lifespan`، `health`، `machines`، `ingest`، `conflict`، `recordings`، `recording`، `waveform`، `play_audio`، `alerts`، `alert`، `review`، `/health`
- [processing.py](../../backend/processing.py) — `decode_wav`، `encoder_markers`، `waveform`، `inspect`
- [schemas.py](../../backend/schemas.py) — `Event`، `Alert`، `Recording`، `RecordingDetail`، `Machine`، `Waveform`، `Page`، `Health`
- [seed_demo.py](../../backend/seed_demo.py) — `upload`، `seed`، `main`
- [storage.py](../../backend/storage.py) — `recordings`، `TEXT`، `media`، `alerts`، `CaptureConflict`، `utc_now`، `recording_row`، `alert_row`، `filter_sql`، `Store`، `__init__`، `connect`، `initialize`، `existing`، `_existing`، `create`، `recording`، `recordings`، `alerts`، `alert`، `machines`، `waveform`، `media_size`، `audio_bytes`
- [test_api.py](../../backend/test_api.py) — `ApiTests`، `setUp`، `upload`، `test_blender_to_reviewed_alert_and_playback`، `test_healthy_and_missing_encoder_statuses`، `test_idempotence_and_capture_id_conflicts`، `test_two_concurrent_retries_persist_once`، `test_validation_and_unknown_ids`، `test_upload_limit_and_frontend_cors`، `test_source_filters_pagination_and_persistence`

[مخطط النظام](../ARCHITECTURE.md)
