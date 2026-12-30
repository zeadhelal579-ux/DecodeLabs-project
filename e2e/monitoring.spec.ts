import { test, expect } from '@playwright/test';

test('complete dashboard, stored result and history', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'مراقبة ماكينة التروس' })).toBeVisible();
  await page.getByRole('button', { name: /GBX-01/ }).click();
  await expect(page.getByText('157.5', { exact: false }).first()).toBeVisible();
  await page.getByRole('button', { name: 'معاينة المحاكاة' }).click();
  await expect(page.locator('video')).toBeVisible();
  await page.getByRole('button', { name: 'إغلاق' }).click();
  await page.getByRole('button', { name: 'علّم كتمت مراجعته' }).click();
  await expect(page.getByRole('button', { name: 'تمت المراجعة' })).toBeDisabled();
  await page.getByRole('button', { name: 'رفع تسجيل' }).click();
  await page.getByRole('button', { name: 'جرّب تسجيل الماكينة الجاهز' }).click();
  await expect(page.getByText('تم فحص التسجيل وحفظ النتيجة.')).toBeVisible();
  await page.getByRole('link', { name: 'التسجيلات والتقارير' }).click();
  await expect(page.getByRole('heading', { name: 'سجل الفحوصات' })).toBeVisible();
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'تصدير CSV' }).click();
  expect((await download).suggestedFilename()).toBe('DecodeLabs-recordings.csv');
});
