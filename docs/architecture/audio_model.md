# DecodeLabs · audio_model

audio_model لاستخراج السمات وتشغيل boosted_phase ومقارنة النماذج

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

- [__init__.py](../../audio_model/__init__.py)
- [boosted.py](../../audio_model/boosted.py) — `acoustic_scores`، `phase_events`
- [compare_models.py](../../audio_model/compare_models.py) — `load_features`، `fit_mlp`، `fit_hgb`، `compare`، `main`
- [detection.py](../../audio_model/detection.py) — `Candidates`، `read_audio`، `find_candidates`، `read_encoder`، `rotation_phase`، `score_model`، `select_events`
- [expand_data.py](../../audio_model/expand_data.py) — `ring_down`، `make_recording`، `generate`، `main`
- [features.py](../../audio_model/features.py) — `add_transient_features`
- [index_public.py](../../audio_model/index_public.py) — `entries`، `evaluate_clips`، `index`، `main`
- [infer.py](../../audio_model/infer.py) — `load_bundle`، `analyze_samples`، `analyze`، `main`
- [synthetic.py](../../audio_model/synthetic.py) — `Run`، `put_clip`، `impact`، `make_run`، `write_dataset`
- [test_boosted.py](../../audio_model/test_boosted.py) — `candidates`، `PhaseTests`، `test_two_repeating_faults_and_isolated_noise`، `test_near_zero_phase_uses_one_sector`، `test_no_reference_has_time_only`
- [train.py](../../audio_model/train.py) — `match`، `evaluate`، `calibrate`، `labels`، `train`، `main`
- [train_v2.py](../../audio_model/train_v2.py) — `Measurement`، `features`، `prepare`، `score_pairs`، `choose`، `train`، `main`
- [yamnet.py](../../audio_model/yamnet.py) — `Yamnet`، `__init__`، `context`

[مخطط النظام](../ARCHITECTURE.md)
