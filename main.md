# DecodeLabs | مراقبة صوت التروس

يساعد فريق الصيانة على تمييز النبضات المتكررة عند زاوية بعينها وسط ضوضاء التشغيل. الفني يختار التسجيل، والمراجع يطابق القطاعات المرصودة مع مرجع الدوران ويتابع التنبيه.

[الدليل المصوّر](docs/Project-Overview.pdf) · [مصدر قابل للتعديل](docs/Project-Overview.html) · [تقرير الفحص](CHECK-REPORT.md)

## تجربة العميل

من جذر المشروع باستخدام Node.js وnpm شغّل:

```bash
cd front-deploy
npm ci
npm run build
npm run preview -- --port 9321
```

افتح http://127.0.0.1:9321/ لاستعراض لوحة DecodeLabs الأصلية. تشمل ست ماكينات و26 تسجيلًا تجريبيًا و30 تنبيهًا، مع المحاكاة والصوت والمراجعة والتقارير ورفع تسجيل تجريبي. النتائج المحفوظة مأخوذة من V2، وتحليل الملفات الجديدة في العرض يعمل محليًا داخل المتصفح.

[إعدادات Vercel والعرض](front-deploy/README.md)

## التشغيل من الجذر

افتح http://127.0.0.1:5173/ واضغط **zead** بجوار تصدير CSV لفتح العرض المعزول.

المتطلبات على Linux تشمل Bash وPython 3.12 وuv وNode 24 وnpm وcurl وملفات runs. الواجهة على 5173 وخدمة التحليل على 8000. يلزم وجود ملف V2 في runs/audio_model/v2. يمكن تغيير المنفذين عبر GEARBOX_FRONTEND_PORT وGEARBOX_BACKEND_PORT. العرض المستقل على 9321 عبر GEARBOX_DEMO_PORT.

```bash
bash start.sh
```

العنوان عند تجهيز بيئة التطبيق http://127.0.0.1:5173 . أوقف التشغيل من نفس الطرفية باستخدام Ctrl+C.

## ملفات المشروع

[النطاق](docs/BLUEPRINT.md) · [التدفق](docs/FLOW.md) · [الاعتماديات](docs/TOOLS.md) · [المعمارية](docs/ARCHITECTURE.md) · [أمر التشغيل](RUN.txt)

- [frontend](docs/architecture/frontend.md) — frontend لعرض الموجة والخريطة وتشغيل المقاطع
- [backend](docs/architecture/backend.md) — backend لاستقبال الملفات وفحصها وحفظ النتائج
- [audio_model](docs/architecture/audio_model.md) — audio_model لاستخراج السمات وتشغيل boosted_phase ومقارنة النماذج
- [simulation](docs/architecture/simulation.md) — simulation لتوليد سيناريوهات الآلات وتسجيلات Blender
- [front-deploy](docs/architecture/front-deploy.md) — عرض مستقل للعميل
