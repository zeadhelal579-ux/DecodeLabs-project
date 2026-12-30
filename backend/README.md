# الباك إند لمراقبة ماكينة التروس

خدمة FastAPI وSQLite لفحص تسجيلات WAV بموديل الصوت V2. كل رفع ناجح يحفظ التسجيل ومرجع اللفة والنتيجة ونسخة الموديل في قاعدة البيانات. التكات المتكررة في نفس القطاع داخل التسجيل تتجمع في تنبيه صيانة واحد، والتكات الفردية تفضل متاحة للواجهة. هوية التروس المرشحة بتيجي من خريطة الحساسات في الإعدادات.

## التشغيل المحلي

من جذر DecodeLabs:

```bash
uv venv --python 3.12 backend/.venv
uv pip sync --python backend/.venv/bin/python backend/requirements-lock.txt

GEARBOX_SENSOR_MAP="$(backend/.venv/bin/python -m simulation.gearbox.showcase --sensor-map)" \\
  backend/.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

في طرفية تانية شغّل الأمر ده لرفع تسجيلات الماكينات الست بالأعطال التجريبية. إعادة الأمر بترجع نفس النتايج المخزنة.

```bash
backend/.venv/bin/python -m backend.seed_demo --fault-showcase
```

توثيق الواجهات على [Swagger UI](http://127.0.0.1:8000/docs) وتعريفها على [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). التشغيل الحالي مخصص للعرض المحلي على `127.0.0.1`. عرض الخدمة على شبكة شركة يحتاج إعداد دخول وتحكم في الوصول قبل النشر.

## واجهات الفرونت

| الواجهة | الاستخدام |
| --- | --- |
| `GET /health` | حالة الخدمة واسم وإصدار الموديل. |
| `GET /api/v1/machines` | الماكينات المسجّلة، أحدث تسجيل لكل ماكينة وعدد التنبيهات الجديدة. |
| `POST /api/v1/recordings` | رفع WAV مع مرجع لفة اختياري وفحصه فورًا. |
| `GET /api/v1/recordings` | سجل تسجيلات قابل للفلترة والتصفح. |
| `GET /api/v1/recordings/{id}` | تفاصيل التسجيل، التكات وتوقيتها والتنبيهات المجمعة. |
| `GET /api/v1/recordings/{id}/audio` | WAV أصلي للتشغيل في المتصفح، مع دعم Byte Range للانتقال داخل التسجيل. |
| `GET /api/v1/recordings/{id}/waveform` | نقاط `min_max` لعرض الموجة الصوتية. |
| `GET /api/v1/alerts` | التنبيهات مع فلترة الماكينة والمصدر وحالة المراجعة. |
| `GET /api/v1/alerts/{id}` | تفاصيل تنبيه. |
| `POST /api/v1/alerts/{id}/review` | تعليم التنبيه كـ`reviewed` وتسجيل توقيت أول مراجعة. |

رفع التسجيل يستخدم `multipart/form-data`. البيانات المطلوبة `machine_id` و`sensor_id` وملف `audio`. اختياري `source` بقيمة `simulation` أو `field`، و`capture_id`، و`captured_at` شامل المنطقة الزمنية، وملف `encoder`. WAV لازم يكون PCM mono أو stereo، بمدة من 0.25 إلى 120 ثانية وحجم أقصى 32 MiB. مرجع اللفة CSV فيه عمودين `time_s` و`encoder_index`، والرقم 1 يشير لبداية لفة مقاسة. ده نفس تنسيق الملفات والنماذج اللي بيستخدمه FastAPI للرفع. [توثيق FastAPI للملفات والـForms](https://fastapi.tiangolo.com/tutorial/request-forms-and-files/)

رد `201` يعني تسجيل اتعمل لأول مرة. إعادة نفس التسجيل ومعرّف الالتقاط والمرجع ترجع `200` ونفس المعرّف. إعادة استخدام `capture_id` لنفس الماكينة والحساس مع بيانات مختلفة ترجع `409`. التسجيل اللي من غير مرجع لفة يرجع `phase_reference_missing` مع التكات المحتملة، من غير تنبيه قطاع مؤكد.

القوائم تدعم `limit` و`offset` وترد بمفاتيح `items` و`has_more`. فلتر `source` متاح على التسجيلات والتنبيهات والماكينات. فلتر `review_status` للتنبيهات يقبل `new` و`reviewed`.

## الإعدادات والاختبارات

- `GEARBOX_DB` يحدد مسار SQLite. الافتراضي `runs/backend/monitoring.sqlite3`.
- `GEARBOX_MODEL` يحدد ملف الموديل. الافتراضي أوزان V2 من `runs/audio_model/v2/gearbox_audio.joblib` عند توافرها، وإلا تُستخدم V1. الخدمة تحمّل الأوزان مرة واحدة عند الإقلاع وتربط النتيجة ببصمتها.
- `GEARBOX_SENSOR_MAP` يربط معرف الماكينة والحساس بمعرّفات التروس المرشحة. أمر العرض المحلي يحمّل خريطة الحساسات التجريبية للماكينات الست.
- `GEARBOX_CORS_ORIGINS` يقبل قائمة origins مفصولة بفاصلة. الافتراضي يقبل Vite المحلي على بورت 5173.

```bash
backend/.venv/bin/python -m unittest backend.test_api -v
```


## مرجع الجزء

backend لاستقبال الملفات وفحصها وحفظ النتائج

[خريطة الملفات والاختبارات](../docs/architecture/backend.md) · [دليل المشروع](../main.md)
