# DecodeLabs — Full acoustic monitoring showcase

The original React dashboard and machine layouts, with 26 sample recording history entries, 30 alerts, six simulated machines, original model V2 results, playable industrial recordings and the Blender simulation video.

- Select a machine, inspect its gear map and acoustic waveform, and play the recording.
- Switch alert sectors, review an alert, filter history, and export CSV reports.
- Upload a local WAV and optional encoder CSV, or rerun a precomputed showcase recording. Uploaded audio stays in the browser. New uploads use a clearly labelled lightweight browser transient/phase analysis rather than the server-side trained V2 classifier.
- Reset the sample review state from the dashboard.

The V2 classification and original backend are published in the other repository branches. Historical showcase copies are illustrative simulated observations based on the original recordings. Media files are optimized for web playback.

## Vercel

Use the `frontend-deploy` branch, repository root, Vite, build command `npm run build` and output `dist`. No backend or environment variables are required.

```bash
npm ci
npm run build
npm run preview -- --port 9325
```
