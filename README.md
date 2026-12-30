# DecodeLabs | Industrial Gearbox Acoustic Monitoring

An industrial predictive-maintenance demonstration that analyzes machine recordings, detects recurring acoustic impulses synchronized with shaft rotation, and presents fault sectors for maintenance review.

## Features

- Six simulated industrial machines with distinct gear layouts, sound and injected fault scenarios.
- PCM WAV ingestion, optional encoder CSV and phase-sector grouping.
- Interactive gear map, waveform, audio playback and synchronized Blender simulation.
- Alert review, recording history, machine/source filters and CSV reports.
- V2 acoustic feature extraction and HistGradientBoosting classification.

## Technology

| Layer | Stack |
| --- | --- |
| Frontend | React, TypeScript, Vite, Lucide |
| Backend | Python, FastAPI, SQLite |
| AI | NumPy, SciPy, scikit-learn, HistGradientBoosting, YAMNet experiments |
| Simulation | Blender, synthetic acoustic signatures, encoder references |
| Deployment showcase | Vite, browser-local data and acoustic demonstration |

Original V2 evaluation on held-out synthetic data reported F1 of 0.761. The curated six-machine showcase detected all 12 injected fault sectors. Real-world factory validation remains necessary.

## Repository branches

| Branch | Contents |
| --- | --- |
| [main](../../tree/main) | Project overview |
| [frontend](../../tree/frontend) | Original dashboard source with optimized web media |
| [backend](../../tree/backend) | Full API, source dependencies, V2 weights, simulation inputs, documentation and tests |
| [ai](../../tree/ai) | Acoustic ML models, training and inference, saved V1/V2 weights and evaluation |
| [simulation](../../tree/simulation) | Blender and synthetic simulation source, original scene and audio archives |
| [frontend-deploy](../../tree/frontend-deploy) | Full dashboard ready for Vercel |

## Public showcase

Explore six machines, 26 sample inspection records and 30 alerts. Switch fault sectors, listen to real simulated machine recordings, view the Blender simulation, review alerts, filter history and export CSV. A recording upload uses local browser signal analysis, while the saved detection results come from the actual V2 model. The production model is implemented in the backend/AI branches.

Vercel settings: production branch `frontend-deploy`, root `.`, Vite framework, build `npm run build`, output `dist`. No environment variables are required.

## Local source

Combine the backend branch's root layout with the frontend branch under `frontend/` and frontend-deploy under `front-deploy/`. The backend launcher restores the original pilot WAVs from its archive when needed. The simulation branch includes the original full-resolution media and Blender scene as split archives. Generated training audio and the separately licensed public benchmark can be reproduced or obtained using the documented scripts and source links. Local SQLite data is excluded.

## العربية

مشروع مراقبة صوتية للتروس يربط النبضات المتكررة بزاوية دوران الماكينة ويعرض تنبيهات الصيانة على لوحة عربية تفاعلية. نسخة العرض تتضمن نتائج النموذج الأصلية وأصوات الماكينات والمحاكاة وتقارير الفحص.
