import assert from 'node:assert/strict';
import { chromium, devices } from 'playwright';

const base = process.env.WORLDRADAR_URL || 'http://127.0.0.1:8000/';
const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || undefined});
try {
  const ctx = await browser.newContext({...devices['Pixel 7'], serviceWorkers: 'block'});
  const page = await ctx.newPage();
  let fail = false;
  await page.route('**/api/v1/today', route => fail ? route.fulfill({status: 503}) : route.continue());
  await page.goto(new URL('?edition=db', base).href);
  await page.getByText('数据库演示 · 6 条 · 43:40 / 45:00').waitFor();
  assert.equal(await page.getByRole('listitem').count(), 6);
  const href = await page.getByRole('link',{name:/用焦点哔哩打开/}).getAttribute('href');
  assert.match(href, /package=com\.focubili\.app/);
  await page.reload();
  await page.getByText('数据库演示 · 6 条 · 43:40 / 45:00').waitFor();
  fail = true;
  await page.reload();
  await page.getByRole('button', {name:'重试加载'}).waitFor();
  assert.equal(await page.getByRole('listitem').count(), 0);
  fail = false;
  await page.getByRole('button', {name:'重试加载'}).click();
  await page.getByText('数据库演示 · 6 条 · 43:40 / 45:00').waitFor();
  await page.goto(base);
  await page.getByText('手选样片 · 6 条 · 43:40 / 45:00').waitFor();
  console.log('Pixel 7: real DB read, same edition on refresh, no fixture substitution on API failure, retry, static mode.');
} finally {
  await browser.close();
}
