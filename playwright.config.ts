import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  use: {
    baseURL: 'http://127.0.0.1:9321',
    launchOptions: process.env.PLAYWRIGHT_CHROME ? { executablePath: process.env.PLAYWRIGHT_CHROME } : {},
  },
  webServer: {
    command: 'npm run build && npm run preview -- --port 9321',
    url: 'http://127.0.0.1:9321/',
    reuseExistingServer: true,
  },
});
