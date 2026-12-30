# DecodeLabs Gearbox Acoustic Monitoring

DecodeLabs is a local demonstration of acoustic fault monitoring for industrial gear-driven equipment. It analyzes a WAV recording, looks for sound impulses that recur at the same rotational phase, and displays the affected sector with a waveform, audio playback, and a maintenance alert. The demo includes six simulated machines with different gear layouts, rotation periods, acoustic signatures, and fault patterns.

## Quick start

From the project directory, run the command in [RUN.txt](RUN.txt).

```bash
bash start.sh
```

Open the [dashboard](http://127.0.0.1:5173/) and choose a machine, such as **Planetary Mixer (`MIX-04`)**. The [interactive API documentation](http://127.0.0.1:8000/docs) is also available. The dashboard currently uses an Arabic right-to-left interface.

The launcher starts the local API with model V2, populates the six showcase machines, and serves the built frontend. It reuses compatible services that are already running. Re-running it returns the same showcase captures and preserves their review states. If it starts services, keep the terminal open and use Ctrl+C to stop them.

### Prerequisites

| Component | Requirement |
| --- | --- |
| Platform | Linux with Bash and curl. |
| Backend | Python 3.12 and [uv](https://docs.astral.sh/uv/). The launcher creates the environment and installs the pinned packages when needed. |
| Frontend | Node.js and npm. The project was tested on Node.js 24. The launcher installs locked dependencies when needed. |
| Demo assets | Keep `runs/audio_model/v2/gearbox_audio.joblib` and the original audio and encoder files under `runs/gearbox/` with the workspace. |
| Simulation builds | Blender 5.3 and FFmpeg are needed when rebuilding Blender renders. The website uses the supplied demo assets. |

The API and web app bind to `127.0.0.1` for the local demo. A deployment on a factory network would need access controls and infrastructure configured for that environment.

## Public showcase

The [front-deploy](front-deploy/README.md) directory contains the original dashboard with simulated inspection history, actual saved V2 detections, playable audio, the Blender video and browser-only inspection. It is independently deployable on Vercel.

## How the system works

```mermaid
flowchart LR
    A["Microphone WAV"] --> B["Audio preprocessing and peak candidates"]
    C["Encoder index CSV"] --> D["Rotation phase and sector"]
    B --> E["V2 HistGradientBoosting"]
    E --> D
    D --> F["FastAPI and SQLite"]
    F --> G["React machine dashboard"]
    G --> H["Playback, review and CSV reports"]
```

1. **Capture.** Each recording contains machine sound. An optional encoder CSV lists timestamps and marks the start of each revolution. The showcase generates both files from the same simulation clock.
2. **Acoustic classification.** The system reads PCM audio, converts it to mono at 16 kHz internally, filters it, and finds short transient candidates. A `HistGradientBoosting` classifier scores spectral and time-domain features around each peak, including the change in frequency-band energy before and after the event.
3. **Phase confirmation.** The detector maps peaks onto shaft phase from the encoder. It looks for a matching phase on at least two different revolutions, keeps one peak per turn within that group, and assigns the group to one of eight sectors.
4. **Persistence and review.** FastAPI stores the audio, encoder, waveform envelope, events, alerts, and model version in SQLite. Repeating events in one sector are presented as one alert per recording. Individual event times are still available for playback.
5. **Presentation.** The dashboard shows the machine layout, alert sector and angle, the audio waveform, and the review status. The dashboard can export filtered recording and alert lists as CSV.

For a steady eight-second revolution, a peak at 3.50 seconds corresponds to about 157.5° and sector 4. For variable speed, the phase calculation uses the spacing between encoder pulses. Without an encoder reference, the API can report possible peak times with status `phase_reference_missing`.

The model estimates the **phase sector**. Candidate gear IDs come from the configured sensor scope. In showcase recordings, orange gears indicate sensor candidates and red gears identify faults that were deliberately injected into the simulation.

## Showcase machines

Each machine has a distinct audio recording and an encoder reference. Clicking a machine changes the layout, playback, and alerts. For recordings with several alerts, select a sector in the alert panel to inspect that event group.

| Machine | Layout | Gear count | Injected faults | Sectors detected by V2 |
| --- | --- | ---: | ---: | --- |
| `GBX-01` Main Drive | Grid transmission | 30 | 1 | 4 |
| `CVR-02` Conveyor Reducer | Linear drive | 8 | 2 | 2, 6 |
| `PMP-03` Dual Gear Pump | Two pumping chambers | 6 | 1 | 3 |
| `MIX-04` Planetary Mixer | Planetary center and drive gears | 9 | 3 | 1, 4, 7 |
| `ROL-05` Roller Unit | Parallel gear rows | 12 | 2 | 3, 6 |
| `PKG-06` Packaging Indexer | U-shaped train | 16 | 3 | 2, 5, 8 |

The primary gearbox includes a [Blender scene](runs/gearbox/gearbox_acoustic_simulation.blend) and an [audio-synced video](runs/gearbox/gearbox_demo.mp4). The other five previews use animated diagrams synchronized with their own simulated recordings. Fault shapes represent a crack, a chipped tooth, or wear. See the [showcase manifest](runs/gearbox-showcase/manifest.json), [recorded API results](runs/audio_model/v2/showcase_http.json), and [dashboard preview](runs/frontend/fleet-v2-showcase.png).

## Project structure

| Path | Purpose |
| --- | --- |
| [`start.sh`](start.sh) and [`RUN.txt`](RUN.txt) | One-command local startup and the copyable terminal command. |
| [`frontend/`](frontend/README.md) | React, TypeScript, and Vite dashboard. Machine geometry and showcase fault definitions live in `frontend/src/`. |
| [`backend/`](backend/README.md) | FastAPI routes, upload validation, SQLite storage, alert review, audio streaming, and demo seeding. |
| [`audio_model/`](audio_model/README.md) | Feature extraction, inference, V1 experiments, V2 training, and model tests. |
| [`simulation/gearbox/`](simulation/gearbox/build.py) | Blender scene generation, synthetic waveforms, per-machine encoder references, and preview rendering. |
| `runs/backend/` | Live database and review history. |
| `runs/audio_model/` | Saved models and evaluation reports. V1 is retained as a reproducible comparison. |
| `runs/audio_data/` | Synthetic training inputs and a separate third-party research benchmark. |
| `runs/gearbox/` and `runs/gearbox-showcase/` | Canonical Blender assets and active multi-fault demo captures. |

## API and data formats

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Returns the active model and its version fingerprint. |
| `GET /api/v1/machines` | Lists machine status, latest recording, and alert counts. |
| `POST /api/v1/recordings` | Accepts multipart WAV, machine and sensor IDs, plus optional encoder and capture metadata. |
| `GET /api/v1/recordings` and `GET /api/v1/recordings/{id}` | Recording history and inspection detail. |
| `GET /api/v1/recordings/{id}/audio` and `/waveform` | Seekable audio and min/max waveform points for the UI. |
| `GET /api/v1/alerts` and `GET /api/v1/alerts/{id}` | Filtered alert history and detail. |
| `POST /api/v1/alerts/{id}/review` | Marks an alert reviewed and records its first review timestamp. |

The API accepts mono or stereo PCM WAV at 8–192 kHz. Input is bounded to 32 MiB and 0.25–120 seconds. Encoder CSV needs increasing `time_s` values and an `encoder_index` column where `1` marks a measured revolution start. See the [Blender encoder example](runs/gearbox/phase_reference.csv). A simulation capture and a field capture have distinct source labels in the UI.

From the project root, submit an example with a reproducible capture ID:

```bash
curl -fS http://127.0.0.1:8000/api/v1/recordings \
  -F machine_id=GBX-01 -F sensor_id=MIC-01 -F source=simulation \
  -F capture_id=README-EXAMPLE-01 \
  -F audio=@runs/gearbox/audio/gearbox_faulty.wav \
  -F encoder=@runs/gearbox/phase_reference.csv
```

The first request returns `201`. An identical retry returns `200` and the same recording ID. Reusing a capture ID for different data on the same machine and sensor returns `409`.

## Training and evaluation

The initial MLP detector, a SciPy peak baseline, and a YAMNet-based companion model supported early comparisons. V2 uses acoustic contrast features and encoder-phase grouping. The V2 classifier was trained on 800 synthetic recordings, tuned on 200 validation recordings, and evaluated on 160 newly generated recordings.

| Approach on the same 160 synthetic recordings | Detected ticks | Missed ticks | False event detections | F1 |
| --- | ---: | ---: | ---: | ---: |
| V1 MLP | 124 | 111 | 3100 | 0.072 |
| Boosting with the previous grouping rule | 158 | 77 | 180 | 0.551 |
| **V2 boosting with the updated phase grouping** | **164** | **71** | **32** | **0.761** |

V2 also detected all 12 injected sectors in the curated showcase clips. The [held-out test report](runs/audio_model/v2/training_report.json) and [model weights](runs/audio_model/v2/gearbox_audio.joblib) are saved locally. Factory performance still needs evaluation with synchronized recordings from the actual equipment, especially for quiet faults and changing operating conditions.

The [expanded synthetic corpus](runs/audio_data/synthetic_v2/manifest.json) provides time, phase, and sector labels. The [DCASE 2025 gearbox archive](https://zenodo.org/records/15097779) is a separate research benchmark under CC BY-NC-SA 4.0. It provides clip-level labels and is indexed locally for exploratory evaluation. V2 training uses the synthetic corpus.

The launcher's backend environment already contains the libraries needed to reproduce V2. Run the following from the project root:

```bash
backend/.venv/bin/python -m audio_model.train_v2 --out runs/audio_model/v2-retrained
backend/.venv/bin/python -m audio_model.infer runs/gearbox/audio/gearbox_faulty.wav \
  --encoder runs/gearbox/phase_reference.csv \
  --bundle runs/audio_model/v2-retrained/gearbox_audio.joblib
```

To regenerate the training corpus or the current showcase files:

```bash
backend/.venv/bin/python -m audio_model.expand_data
backend/.venv/bin/python -m simulation.gearbox.showcase
```

To rebuild the original Blender scene and preview in a separate output folder:

```bash
blender --background --factory-startup --threads 12 --python-exit-code 1 \
  --python simulation/gearbox/build.py -- --out runs/gearbox-next
blender --background runs/gearbox-next/gearbox_acoustic_simulation.blend \
  --python-exit-code 1 --python simulation/gearbox/render_preview.py
```

## Verification and troubleshooting

Run API, model, and browser checks from the project root:

```bash
backend/.venv/bin/python -m unittest backend.test_api audio_model.test_boosted -v
npm --prefix frontend run build
cd frontend
npx playwright install chromium
npm test
```

The browser test starts an isolated API and database. Set `PLAYWRIGHT_CHROME` to an existing Chromium-compatible executable if needed. The backend and frontend guides contain component-level commands.

- **Ports already in use:** Use another pair with `GEARBOX_BACKEND_PORT=8010 GEARBOX_FRONTEND_PORT=5180 bash start.sh`. Use the URL printed by the script.
- **Missing packages:** Confirm that Python 3.12 is available to uv and Node.js and npm are on PATH, then re-run the launcher.
- **Startup failure:** Inspect the backend and frontend logs under `runs/local-site/`.
- **No sector in an upload result:** Check that the encoder has valid index pulses for the recording and that an event repeats across more than one turn.


## دليل التسليم المحلي

[التشغيل وتجربة zead](main.md) · [الدليل المصوّر](docs/Project-Overview.pdf) · [نتائج التحقق](CHECK-REPORT.md)

## Branch checkout

Add the [frontend](../../tree/frontend) source under `frontend/` and the [frontend-deploy](../../tree/frontend-deploy) source under `front-deploy/` to this branch's root. For simulation-only original assets see [simulation](../../tree/simulation).

The launcher restores the pilot WAVs automatically when absent, from `assets/pilot-audio/`. The training data can be regenerated and the optional public benchmark obtained from its documented source. Model V1 and V2 weights and evaluation reports are included.
