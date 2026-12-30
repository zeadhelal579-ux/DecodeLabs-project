import { expect, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const pilot = (name: string) => fileURLToPath(new URL('../../runs/gearbox/' + name, import.meta.url));

test('maps a real alert, seeks audio, exports reports, reviews, and uploads a WAV', async ({ page, request }) => {
  for (const sample of ['healthy', 'faulty']) {
    const response = await request.post('/api/v1/recordings', {
      multipart: {
        machine_id: 'GBX-01', sensor_id: 'MIC-01', source: 'simulation', capture_id: 'BLENDER-' + sample + '-v1',
        audio: { name: 'gearbox_' + sample + '.wav', mimeType: 'audio/wav', buffer: await readFile(pilot('audio/gearbox_' + sample + '.wav')) },
        encoder: { name: 'encoder.csv', mimeType: 'text/csv', buffer: await readFile(pilot('phase_reference.csv')) },
      },
    });
    expect(response.status()).toBe(201);
  }

  const problems: string[] = [];
  page.on('pageerror', (error) => problems.push(error.message));
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'مراقبة ماكينة التروس' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'تكة صوتية متكررة' })).toBeVisible();
  await expect(page.locator('.gear-grid button')).toHaveCount(30);
  await expect(page.locator('.gear-grid .candidate')).toHaveCount(3);
  await page.getByRole('button', { name: 'ترس G17، ضمن التروس المرشحة' }).click();
  await expect(page.locator('.map-selection')).toContainText('G17');

  const marker = page.getByRole('button', { name: 'انتقل إلى التكة عند 11.50 ثانية' });
  await expect(marker).toBeVisible();
  await expect.poll(() => page.locator('audio').evaluate((node) => (node as HTMLAudioElement).readyState)).toBeGreaterThan(0);
  await marker.click();
  await expect.poll(() => page.locator('audio').evaluate((node) => (node as HTMLAudioElement).currentTime)).toBeCloseTo(11.5, 1);
  await page.getByRole('button', { name: 'معاينة المحاكاة' }).click();
  await expect(page.locator('dialog video')).toBeVisible();
  await page.getByRole('button', { name: 'إغلاق' }).click();

  await page.getByRole('link', { name: 'سجل التنبيهات' }).click();
  await expect(page.getByRole('button', { name: 'افتح التنبيه' })).toBeVisible();
  const alertDownload = page.waitForEvent('download');
  await page.getByRole('button', { name: 'تصدير CSV' }).click();
  const alertFile = await alertDownload;
  expect(alertFile.suggestedFilename()).toBe('DecodeLabs-alerts.csv');
  expect(await readFile((await alertFile.path())!, 'utf8')).toContain('157.511');
  await page.getByRole('button', { name: 'افتح التنبيه' }).click();
  await page.getByRole('button', { name: 'علّم كتمت مراجعته' }).click();
  await expect(page.locator('.alert-card .tag')).toHaveText('تمت المراجعة');

  await page.getByRole('link', { name: 'التسجيلات والتقارير' }).click();
  await expect(page.getByRole('button', { name: 'افتح التسجيل' })).toHaveCount(2);
  await page.getByLabel('مصدر البيانات').selectOption('field');
  await expect(page.getByText('مفيش نتائج للفلتر الحالي.')).toBeVisible();
  await page.getByLabel('مصدر البيانات').selectOption('');
  await expect(page.getByRole('button', { name: 'افتح التسجيل' })).toHaveCount(2);
  const recordDownload = page.waitForEvent('download');
  await page.getByRole('button', { name: 'تصدير CSV' }).click();
  expect((await recordDownload).suggestedFilename()).toBe('DecodeLabs-recordings.csv');

  await page.getByRole('button', { name: 'رفع تسجيل' }).click();
  await page.getByLabel('معرّف الالتقاط (اختياري)').fill('UI-QA');
  await page.locator('input[name=audio]').setInputFiles(pilot('audio/gearbox_healthy.wav'));
  await page.locator('input[name=encoder]').setInputFiles(pilot('phase_reference.csv'));
  await page.getByRole('button', { name: 'ابدأ الفحص' }).click();
  await expect(page.getByText('تم فحص التسجيل وحفظ النتيجة.')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'لا توجد تنبيهات في العرض الحالي' })).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole('heading', { name: 'مراقبة ماكينة التروس' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  const root = fileURLToPath(new URL('../../', import.meta.url));
  execFileSync(root + 'backend/.venv/bin/python',
    ['-B', '-m', 'backend.seed_demo', '--fleet', '--url', 'http://127.0.0.1:8002'],
    { cwd: root });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/');
  await expect(page.locator('.machine-tile')).toHaveCount(6);
  const audioUrls = new Set<string | null>();
  const fleet = [
    { id: 'GBX-01', gears: 30, sector: null }, // The upload above is now its latest recording.
    { id: 'CVR-02', gears: 8, sector: null },
    { id: 'PMP-03', gears: 6, sector: 3 },
    { id: 'MIX-04', gears: 9, sector: null },
    { id: 'ROL-05', gears: 12, sector: 6 },
    { id: 'PKG-06', gears: 16, sector: null },
  ];
  for (const entry of fleet) {
    await page.locator('.machine-tile').filter({ hasText: entry.id }).click();
    await expect(page.locator('.gear-grid button')).toHaveCount(entry.gears);
    const player = page.locator('.wave-card audio');
    await expect(player).toBeVisible();
    audioUrls.add(await player.getAttribute('src'));
    if (entry.sector) {
      await expect(page.locator('.phase-strip .hot')).toHaveText(String(entry.sector));
    } else {
      await expect(page.getByRole('heading', { name: 'لا توجد تنبيهات في العرض الحالي' })).toBeVisible();
    }
  }
  expect(audioUrls.size).toBe(6);
  await page.locator('.machine-tile').filter({ hasText: 'PMP-03' }).click();
  await expect(page.locator('.wave-card audio')).toBeVisible();
  await page.getByRole('button', { name: 'معاينة المحاكاة' }).click();
  await expect(page.locator('dialog .gear-grid .gear')).toHaveCount(6);
  await expect(page.locator('dialog audio')).toHaveAttribute('src', await page.locator('.wave-card audio').getAttribute('src') ?? '');
  const before = await page.locator('dialog .gear-tooth').first().getAttribute('style');
  await page.locator('dialog audio').evaluate((node) => { (node as HTMLAudioElement).currentTime = 2.1; });
  await expect.poll(() => page.locator('dialog .gear-tooth').first().getAttribute('style')).not.toEqual(before);
  expect(problems).toEqual([]);
});
