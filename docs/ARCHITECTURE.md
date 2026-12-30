# DecodeLabs | معمارية التنفيذ

```mermaid
flowchart LR
  A["React"] -->|HTTP| B["FastAPI"] --> C["SQLite"]
```

frontend/src/main.tsx يرسل التسجيل عبر HTTP multipart إلى POST /api/v1/recordings في backend/main.py. تجمع processing.py النتائج وتخزنها storage.py في SQLite.

ترتبط الآلة بالحساس والتسجيل. يحتوي التسجيل على أحداث زمنية وقطاعات، ويُراجع التنبيه بعد سماع المقطع. النموذج V2 يطابق النبضات بمرحلة الدوران.

## فصل البيئات

تقرأ الأداة حقول النتائج فقط من runs/audio_model/v2/showcase_check.json. يعرض نتائج مسجلة لست آلات تجريبية. تحليل تسجيل جديد يحتاج خدمة Python والنموذج المحلي. لا تُضاف بيانات دخول العرض إلى مخزن الهوية الفعلي.

## مراجع التنفيذ

- [frontend](architecture/frontend.md) — frontend لعرض الموجة والخريطة وتشغيل المقاطع
- [backend](architecture/backend.md) — backend لاستقبال الملفات وفحصها وحفظ النتائج
- [audio_model](architecture/audio_model.md) — audio_model لاستخراج السمات وتشغيل boosted_phase ومقارنة النماذج
- [simulation](architecture/simulation.md) — simulation لتوليد سيناريوهات الآلات وتسجيلات Blender
- [front-deploy](architecture/front-deploy.md) — عرض مستقل للعميل
