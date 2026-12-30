# DecodeLabs · frontend

frontend لعرض الموجة والخريطة وتشغيل المقاطع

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

- [e2e/monitoring.spec.ts](../../frontend/e2e/monitoring.spec.ts)
- [package.json](../../frontend/package.json)
- [playwright.config.ts](../../frontend/playwright.config.ts)
- [src/api.ts](../../frontend/src/api.ts) — `Source`، `Status`، `Health`، `Machine`، `Tick`، `Alert`، `Recording`، `RecordingDetail`، `Waveform`، `Page`، `request`، `filterQuery`، `csvCell`، `exportCsv`، `exportAlerts`، `exportRecordings`
- [src/fault-showcase.json](../../frontend/src/fault-showcase.json)
- [src/inspection.tsx](../../frontend/src/inspection.tsx) — `drawTeeth`، `GearDiagram`، `GearMap`، `SchematicPlayback`، `AlertCard`، `WavePanel`، `jump`
- [src/machines.json](../../frontend/src/machines.json)
- [src/machines.ts](../../frontend/src/machines.ts) — `GearPosition`، `MachineLayout`، `FaultKind`، `InjectedFault`، `injectedFaults`
- [src/main.tsx](../../frontend/src/main.tsx) — `Alert`، `View`، `DialogName`، `Data`، `getView`، `Modal`، `UploadForm`، `submit`، `HistoryTable`، `FleetPicker`، `App`، `openRecording`، `review`، `more`، `download`، `uploadSuccess`، `chooseMachine`، `collect`
- [src/vite-env.d.ts](../../frontend/src/vite-env.d.ts)
- [tsconfig.json](../../frontend/tsconfig.json)
- [vite.config.ts](../../frontend/vite.config.ts)

[مخطط النظام](../ARCHITECTURE.md)
