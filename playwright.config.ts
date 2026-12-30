import { execFileSync } from 'node:child_process';
import { defineConfig } from '@playwright/test';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const sensorMap = execFileSync(join(root, 'backend/.venv/bin/python'),
  ['-B', '-m', 'simulation.gearbox.fleet', '--sensor-map'], { cwd: root, encoding: 'utf8' });
const scratch = mkdtempSync(join(tmpdir(), 'decodelabs-frontend-qa-'));

export default defineConfig({
  testDir: './e2e',
  use: {
    baseURL: 'http://127.0.0.1:5174',
    launchOptions: process.env.PLAYWRIGHT_CHROME ? { executablePath: process.env.PLAYWRIGHT_CHROME } : {},
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command: 'backend/.venv/bin/python -B -m uvicorn backend.main:app --host 127.0.0.1 --port 8002',
      cwd: root,
      url: 'http://127.0.0.1:8002/health',
      env: {
        GEARBOX_DB: join(scratch, 'monitoring.sqlite3'),
        GEARBOX_MODEL: join(root, 'runs/audio_model/v1/gearbox_audio.joblib'),
        GEARBOX_SENSOR_MAP: sensorMap,
        OPENBLAS_NUM_THREADS: '2',
      },
    },
    {
      command: 'node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5174 --strictPort --bypass-lock',
      url: 'http://127.0.0.1:5174/',
      env: { GEARBOX_API_URL: 'http://127.0.0.1:8002' },
    },
  ],
});
