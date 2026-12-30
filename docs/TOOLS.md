# DecodeLabs | أدوات التشغيل

Python 3.12 وuv وNode 24 وnpm وcurl وملفات runs

frontend/src/main.tsx يرسل التسجيل عبر HTTP multipart إلى POST /api/v1/recordings في backend/main.py. تجمع processing.py النتائج وتخزنها storage.py في SQLite.

## ملفات التثبيت والقفل

### [audio_model/requirements-lock.txt](../audio_model/requirements-lock.txt)

| الحزمة | الإصدار أو القيد | الاستخدام |
|---|---|---|
| `ai-edge-litert` | 2.4.1 | النمذجة والاستدلال وحفظ النماذج |
| `backports-strenum` | 1.3.1 | توافق إصدارات Python |
| `cloudpickle` | 3.1.3 | تسلسل كائنات Python |
| `flatbuffers` | 25.12.19 | تمثيل البيانات الثنائية للنماذج |
| `joblib` | 1.6.0 | النمذجة والاستدلال وحفظ النماذج |
| `ml-dtypes` | 0.7.0 | أنواع البيانات والتوافق مع الجداول |
| `narwhals` | 2.30.0 | أنواع البيانات والتوافق مع الجداول |
| `numpy` | 2.5.5 | حسابات وتحليل البيانات |
| `protobuf` | 7.36.2 | تمثيل البيانات الثنائية للنماذج |
| `scikit-learn` | 1.9.1 | النمذجة والاستدلال وحفظ النماذج |
| `scipy` | 1.18.1 | حسابات وتحليل البيانات |
| `threadpoolctl` | 3.8.0 | ضبط خيوط الحساب العددي |
| `tqdm` | 4.70.1 | عرض تقدم المعالجة |
| `typing-extensions` | 4.16.0 | أنواع Python والبيانات الوصفية للحقول |

### [backend/requirements-lock.txt](../backend/requirements-lock.txt)

| الحزمة | الإصدار أو القيد | الاستخدام |
|---|---|---|
| `ai-edge-litert` | 2.4.1 | النمذجة والاستدلال وحفظ النماذج |
| `annotated-doc` | 0.0.7 | أنواع Python والبيانات الوصفية للحقول |
| `annotated-types` | 0.8.0 | أنواع Python والبيانات الوصفية للحقول |
| `anyio` | 4.16.0 | تشغيل العمليات غير المتزامنة وربطها بالخادم |
| `backports-strenum` | 1.3.1 | توافق إصدارات Python |
| `certifi` | 2026.11.20 | شهادات الثقة لاتصالات TLS |
| `click` | 8.5.1 | أوامر الطرفية والإكمال وعرض المحارف |
| `cloudpickle` | 3.1.3 | تسلسل كائنات Python |
| `fastapi` | 0.165.2 | تشغيل خدمة HTTP |
| `flatbuffers` | 25.12.19 | تمثيل البيانات الثنائية للنماذج |
| `h11` | 0.16.0 | بروتوكولات HTTP وبناء عناوين الطلبات |
| `httpcore2` | 2.18.0 | بروتوكولات HTTP وبناء عناوين الطلبات |
| `httpx2` | 2.18.0 | نقل الطلبات وحالة البيانات |
| `idna` | 3.21 | بروتوكولات HTTP وبناء عناوين الطلبات |
| `joblib` | 1.6.0 | النمذجة والاستدلال وحفظ النماذج |
| `ml-dtypes` | 0.7.0 | أنواع البيانات والتوافق مع الجداول |
| `narwhals` | 2.30.0 | أنواع البيانات والتوافق مع الجداول |
| `numpy` | 2.5.5 | حسابات وتحليل البيانات |
| `opentelemetry-api` | 1.46.1 | واجهات الرصد وقياس الطلبات |
| `protobuf` | 7.36.2 | تمثيل البيانات الثنائية للنماذج |
| `pydantic` | 2.14.4 | التحقق من المدخلات |
| `pydantic-core` | 2.50.5 | التحقق من المدخلات |
| `python-multipart` | 0.0.34 | قراءة نماذج رفع الملفات |
| `scikit-learn` | 1.9.1 | النمذجة والاستدلال وحفظ النماذج |
| `scipy` | 1.18.1 | حسابات وتحليل البيانات |
| `starlette` | 1.10.0 | تشغيل خدمة HTTP |
| `threadpoolctl` | 3.8.0 | ضبط خيوط الحساب العددي |
| `tqdm` | 4.70.1 | عرض تقدم المعالجة |
| `truststore` | 0.10.5 | شهادات الثقة لاتصالات TLS |
| `typing-extensions` | 4.16.0 | أنواع Python والبيانات الوصفية للحقول |
| `typing-inspection` | 0.4.5 | أنواع Python والبيانات الوصفية للحقول |
| `uvicorn` | 0.55.0 | تشغيل خدمة HTTP |

### [frontend/package-lock.json](../frontend/package-lock.json)

### [frontend/package.json](../frontend/package.json)

| الحزمة | الإصدار أو القيد | الاستخدام |
|---|---|---|
| `lucide-react` | ^1.88.0 | خطوط وأيقونات |
| `react` | ^19.3.1 | عرض المكوّنات |
| `react-dom` | ^19.3.1 | عرض المكوّنات |
| `@playwright/test` | ^1.65.2 | اختبار المتصفح |
| `@types/node` | ^26.6.11 | تعريفات TypeScript |
| `@types/react` | ^19.3.3 | تعريفات TypeScript |
| `@types/react-dom` | ^19.3.0 | تعريفات TypeScript |
| `typescript` | ^7.0.2 | ترجمة وبناء الواجهة |
| `vite` | ^8.4.1 | ترجمة وبناء الواجهة |

## إعداد البيئة

`GEARBOX_API_URL` · `GEARBOX_BACKEND_PORT` · `GEARBOX_FRONTEND_PORT` · `PLAYWRIGHT_CHROME`

الواجهة على 5173 وخدمة التحليل على 8000. يلزم وجود ملف V2 في runs/audio_model/v2. يمكن تغيير المنفذين عبر GEARBOX_FRONTEND_PORT وGEARBOX_BACKEND_PORT.

## الفحص من جذر المشروع

```bash
backend/.venv/bin/python -m unittest backend.test_api audio_model.test_boosted && npm --prefix frontend run build
```

العرض المستقل يستعمل Other، بدون تثبيت أو أمر بناء. مجلد الناتج `public` وملف التوجيه `vercel.json`. حركة التنقل داخل الصفحة تعتمد على الجزء بعد #.

## ملفات النماذج

تشغيل V2 يحتاج `runs/audio_model/v2/gearbox_audio.joblib` وأصول المحاكاة. مجلد runs مستبعد من Git. احتفظ بنسخة محلية موثوقة لأن تحميل أوزان joblib غير الموثوقة غير آمن.
