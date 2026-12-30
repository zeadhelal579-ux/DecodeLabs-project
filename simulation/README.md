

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

## مرجع الجزء

simulation لتوليد سيناريوهات الآلات وتسجيلات Blender

[خريطة الملفات والاختبارات](../docs/architecture/simulation.md) · [دليل المشروع](../main.md)
