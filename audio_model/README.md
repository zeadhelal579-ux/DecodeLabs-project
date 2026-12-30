# موديل صوت مراقبة التروس

الموديل يحدد وقت التكة من WAV، وبيحسب زاويتها وقطاعها لما تدّيله مرجع بداية كل لفة من حساس الدوران. مع المرجع، بيطلع تنبيه لما التكة تظهر عند طور قريب في لفتين مختلفتين. مصدر ربط معرّف ترس بحساس معيّن هو إعداد التشغيل. تسجيل الصوت المشترك وحده ممكن يدي القطاع والوقت مع أكتر من ترس مرشح.

## الموديلات

| الطريقة | المدخل والدور |
| --- | --- |
| **MLP** | الاختيار الأساسي. شبكة صغيرة بطبقتين مخفيتين (32 و16)، بتبدأ من مقطع صوت حوالي 180 ms حوالين كل تكة محتملة. بتتعلم من توزيع الطاقة على نطاقات FFT ومن شكل هبوط الصوت بعد التكة. |
| **YAMNet + Logistic Regression** | مقارنة. أوزان YAMNet الرسمية ثابتة، ودرجات فئات الصوت الـ521 من مقطع 975 ms بتدخل مصنف Logistic Regression اتدرّب على مرشحي التكات في داتا المشروع. [مصدر أوزان YAMNet](https://github.com/google-ai-edge/mediapipe-samples-web/blob/main/src/tasks/audio-classifier.ts) |
| **DSP بـSciPy** | خط أساس يقارن بروز كل قمة صوتية بعد الفلترة، ومعاه نفس قاعدة تكرار الطور. |

## تشغيل من جذر DecodeLabs

```bash
uv venv --python 3.12 audio_model/.venv
uv pip sync --python audio_model/.venv/bin/python audio_model/requirements-lock.txt

audio_model/.venv/bin/python -m audio_model.train --out runs/audio_model/v1
audio_model/.venv/bin/python -m audio_model.infer runs/gearbox/audio/gearbox_faulty.wav \\
    --encoder runs/gearbox/phase_reference.csv --out runs/audio_model/v1/blender_faulty.json
```

نسخة أوزان YAMNet موجودة محليًا تحت `audio_model/weights/yamnet.tflite`. لو بتنقل المشروع، انسخها من فولدر `YAMNet-Float32-TFLite-v1` في مكتبة المودلز. هتتراجع بصمة SHA-256 عند فتحها. تقدر تقارن بـ`--approach dsp` أو `--approach yamnet_context`. لو خريطة الحساسات بتحصر التسجيل في مجموعة معروفة، أضف `--candidate-gear` لكل ترس فيها.

## نتائج أول تدريب

درّبنا على 112 تسجيلًا مولّدًا، واستخدمنا 32 لضبط عتبات التنبيه، و40 للاختبار المحجوز. تشغيلات الاختبار لها بذور مستقلة وتغييرات إضافية في الضوضاء وشكل التكة. الموديل شاف تروس بسرعات مختلفة، ضوضاء متغيرة، صوت صدمات عابرة وصوت آليات طبيعية بتكرر تكة بصوت مختلف. نتائج الاختبار أدناه بتقيس المحاكاة.

| الطريقة | تَكات اتلقطت من 60 | تَكات فاتت | إنذارات غلط | F1 |
| --- | ---: | ---: | ---: | ---: |
| MLP | 55 | 5 | 0 | 0.957 |
| YAMNet + Logistic Regression | 43 | 17 | 46 | 0.577 |
| DSP | 17 | 43 | 34 | 0.306 |

على تصدير Blender المحجوز، الموديل طلع القطاع الرابع عند 3.50025 و11.50025 ثانية، والتسجيل السليم طلع من غير أحداث. الاختبار الميداني هيحتاج تسجيلات ماكينة فعلية متزامنة مع حساس الدوران.

[تقرير التدريب](../runs/audio_model/v1/training_report.json) · [نتيجة Blender المعيوبة](../runs/audio_model/v1/blender_faulty.json) · [نتيجة Blender السليمة](../runs/audio_model/v1/blender_healthy.json)

## بيانات التوسّع

| المصدر | الحجم | الاستخدام |
| --- | --- | --- |
| محاكاة V2 | 1200 WAV، حوالي 8 ساعات، 800 تدريب و200 validation و200 اختبار | كل تسجيل فيه مرجع اللفة، ووقت وقطاع كل تكة معلّمة. النموذج يشوف شرخًا وتآكلًا وكسرًا جزئيًا في شكل إشارات محاكاة، مع درجات شدة وضوضاء وصدى وسرعات مختلفة. |
| DCASE 2025 Gearbox | 1300 WAV في أرشيف واحد متحقق من بصمته | 1000 مقطع تدريب سليم و200 اختبار و100 إضافي. الوسم على مستوى التسجيل، وملفات المرجع الزاوي وتوقيت التكات غير متاحة. |

الداتا العامة اتنزّلت من [Hitachi وNTT على Zenodo](https://zenodo.org/records/15097779)، بترخيص CC BY-NC-SA 4.0. استخدمناها هنا كمقياس استكشافي منفصل. تجربة ترتيب المقاطع بالنسخة الأولى أعطت ROC-AUC يساوي 0.511 في الـsource و0.457 في الـtarget. التقييم ده على مستوى التسجيلات، بينما تقييم المحاكاة بيطابق لحظة التكة والقطاع.

[ملخص المحاكاة V2](../runs/audio_data/synthetic_v2/summary.json) · [فهرس المحاكاة](../runs/audio_data/synthetic_v2/manifest.json) · [الأرشيف العام](../runs/audio_data/public/dcase2025_gearbox/gearbox.zip) · [فهرس DCASE](../runs/audio_data/public/dcase2025_gearbox/manifest.csv) · [ملخص تقييم DCASE](../runs/audio_data/public/dcase2025_gearbox/summary.json)

لتوليد الداتا وإعادة مقارنة الموديلات:

```bash
audio_model/.venv/bin/python -m audio_model.expand_data --out runs/audio_data/synthetic_v2
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 audio_model/.venv/bin/python -m audio_model.compare_models
audio_model/.venv/bin/python -m audio_model.index_public runs/audio_data/public/dcase2025_gearbox/gearbox.zip \\
    --benchmark runs/audio_model/v1/gearbox_audio.joblib
```

### مقارنة الموديلات على الاختبار الأصعب

الجدول على نفس الـ200 تسجيل المحجوزين من V2 وفيهم 290 تكة معلّمة. استخدمنا عتبة V1 الأصلية للموديل المحفوظ. النسخ الجديدة استخدمت validation الخاص بـV2 لضبط العتبة قبل قياسها على الاختبار.

| الطريقة | التكات المكتشفة | التكات الفائتة | تنبيهات أحداث خاطئة | F1 |
| --- | ---: | ---: | ---: | ---: |
| MLP الأصلي | 160 | 130 | 4484 | 0.065 |
| MLP مدرّب على V2 بنفس الخصائص | 166 | 124 | 507 | 0.345 |
| MLP على V2 مع مقارنة طاقة النطاقات قبل وأثناء وبعد التكة | 165 | 125 | 153 | 0.543 |
| HistGradientBoosting على V2 بالخصائص الأصلية | 193 | 97 | 140 | 0.620 |

المقارنة بتخلي HistGradientBoosting أفضل مرشح للتجربة التالية. لسه فيه 140 تنبيه حدث خاطئ في الاختبار. نحتاج بيانات من حساسات الماكينة المستهدفة لقياس الأداء الميداني وتحسين التجميع بحيث اللقطات المتكررة داخل نفس القطاع تنتج تنبيه صيانة واحد. كشف القمم قبل المصنّف لقى قمة مرشحة قريبة من 88 من 99 تكة ضعيفة، و188 من 191 تكة متوسطة أو قوية. النتائج دي تخص المقارنة الأولية. تفاصيل V2 الحالية بالأسفل.

[تقرير مقارنة الموديلات](../runs/audio_data/model_comparison.json) · [تغطية كشف القمم](../runs/audio_data/candidate_coverage.json)


## النسخة V2 المتاحة في الباك إند

تم تدريب HistGradientBoosting على 800 تسجيل واختيار الخصائص والعتبة على 200 تسجيل validation. الاختيار كان خصائص تباين الطاقة في نافذة قصيرة قبل التكة وبعدها، وتجميع التكات المتوافقة في طور الدوران مع تمثيل كل لفة مرة واحدة. التقارير والواجهة تحتفظ بزمن كل تكة، والباك إند يعرض تنبيهًا مجمعًا للقطاع.

اختبار مستقل على 160 تسجيل محاكاة ببذرة جديدة، 235 تكة معلّمة:

| النسخة | المكتشفة | الفائتة | تنبيهات أحداث خاطئة | F1 |
| --- | ---: | ---: | ---: | ---: |
| V1 MLP | 124 | 111 | 3100 | 0.072 |
| Boosting بالتجميع القديم | 158 | 77 | 180 | 0.551 |
| V2 بخصائص الزمن وتجميع الطور | 164 | 71 | 32 | 0.761 |

ضبط القطاع اتطابق في 98.8% من التكات اللي V2 اكتشفها. اختبار القبول على تسجيلات العرض الست اكتشف كل القطاعات المزروعة الـ12. القياس على تسجيلات ميدانية متزامنة مع حساس دوران مطلوب قبل الاعتماد الصناعي.

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 audio_model/.venv/bin/python -m audio_model.train_v2
audio_model/.venv/bin/python -m audio_model.infer runs/gearbox/audio/gearbox_faulty.wav \
  --encoder runs/gearbox/phase_reference.csv --bundle runs/audio_model/v2/gearbox_audio.joblib
```

[تقرير الاختبار المستقل](../runs/audio_model/v2/training_report.json) · [الأوزان](../runs/audio_model/v2/gearbox_audio.joblib) · [نتائج واجهة العرض](../runs/audio_model/v2/showcase_http.json)


## مرجع الجزء

audio_model لاستخراج السمات وتشغيل boosted_phase ومقارنة النماذج

[خريطة الملفات والاختبارات](../docs/architecture/audio_model.md) · [دليل المشروع](../main.md)
