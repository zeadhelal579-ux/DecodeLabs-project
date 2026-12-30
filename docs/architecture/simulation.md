# DecodeLabs · simulation

simulation لتوليد سيناريوهات الآلات وتسجيلات Blender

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

- [gearbox/acoustics.py](../../simulation/gearbox/acoustics.py) — `write_wav`، `create_recordings`
- [gearbox/build.py](../../simulation/gearbox/build.py) — `material`، `box`، `disc`، `label`، `camera`، `light`، `angle_distance`، `gear_mesh`، `stroke`، `add_crack`، `path`، `set_linear`، `build_train`، `add_timeline_panel`، `save_metadata`، `build`، `main`
- [gearbox/fleet.py](../../simulation/gearbox/fleet.py) — `machines`، `sensor_map`، `signal_for`، `build`، `main`
- [gearbox/render_preview.py](../../simulation/gearbox/render_preview.py) — `render`، `main`
- [gearbox/showcase.py](../../simulation/gearbox/showcase.py) — `configuration`، `showcase_sensor_map`، `add_fault`، `build_showcase`، `main`

[مخطط النظام](../ARCHITECTURE.md)
