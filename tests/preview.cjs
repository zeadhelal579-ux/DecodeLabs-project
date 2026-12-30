// Run the original-design standalone dashboard checks.
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const project = path.resolve(__dirname, '..', 'front-deploy');
if (process.env.CHECK_LOCAL !== '1') {
  const result = spawnSync('npm', ['test', '--', '--reporter=line'], {
    cwd: project,
    stdio: 'inherit',
    env: { ...process.env, PLAYWRIGHT_CHROME: process.env.PLAYWRIGHT_CHROME || process.env.PREVIEW_CHROME || '' },
  });
  process.exitCode = result.status ?? 1;
} else {
  const { chromium } = require(path.join(project, 'node_modules', 'playwright'));
  (async () => {
    const browser = await chromium.launch({ executablePath: process.env.PREVIEW_CHROME });
    try {
      const page = await browser.newPage();
      await page.goto('http://127.0.0.1:' + (process.env.LOCAL_PORT || 5173));
      await page.getByRole('button', { name: 'zead', exact: true }).click();
      await page.waitForURL('http://127.0.0.1:' + (process.env.GEARBOX_DEMO_PORT || 9321) + '/');
      await page.getByRole('heading', { name: 'مراقبة ماكينة التروس' }).waitFor();
      console.log('PASS original local dashboard opens the full standalone showcase');
    } finally {
      await browser.close();
    }
  })().catch(error => { console.error(error); process.exitCode = 1; });
}
