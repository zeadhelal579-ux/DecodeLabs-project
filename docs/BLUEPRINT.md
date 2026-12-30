# مراقبة صوت التروس

يساعد فريق الصيانة على تمييز النبضات المتكررة عند زاوية بعينها وسط ضوضاء التشغيل.

الفني يختار التسجيل، والمراجع يطابق القطاعات المرصودة مع مرجع الدوران ويتابع التنبيه.

## الأجزاء ونقاط الدخول

- [frontend](../frontend/README.md) — frontend لعرض الموجة والخريطة وتشغيل المقاطع
- [backend](../backend/README.md) — backend لاستقبال الملفات وفحصها وحفظ النتائج
- [audio_model](../audio_model/README.md) — audio_model لاستخراج السمات وتشغيل boosted_phase ومقارنة النماذج
- [simulation](../simulation/README.md) — simulation لتوليد سيناريوهات الآلات وتسجيلات Blender
- [front-deploy](../front-deploy/README.md) — عرض مستقل للعميل

frontend/src/main.tsx يرسل التسجيل عبر HTTP multipart إلى POST /api/v1/recordings في backend/main.py. تجمع processing.py النتائج وتخزنها storage.py في SQLite.

## الكيانات والعلاقات

ترتبط الآلة بالحساس والتسجيل. يحتوي التسجيل على أحداث زمنية وقطاعات، ويُراجع التنبيه بعد سماع المقطع. النموذج V2 يطابق النبضات بمرحلة الدوران.

## متطلبات التنفيذ

Python 3.12 وuv وNode 24 وnpm وcurl وملفات runs

الواجهة على 5173 وخدمة التحليل على 8000. يلزم وجود ملف V2 في runs/audio_model/v2. يمكن تغيير المنفذين عبر GEARBOX_FRONTEND_PORT وGEARBOX_BACKEND_PORT.
