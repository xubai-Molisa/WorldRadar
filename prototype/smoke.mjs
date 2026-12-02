import { chromium, devices } from 'playwright';
import assert from 'node:assert/strict';
const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || undefined, args:['--no-sandbox']});
try {
  const page = await browser.newPage(devices['Pixel 7']);
  const origins = await page.request.get(process.env.WORLDRADAR_URL || 'http://127.0.0.1:8000/');
  assert.ok(origins.ok());
  await page.goto(origins.url());
  await page.getByRole('heading',{name:'今日片单'}).waitFor();
  await page.getByText('43:40 / 45:00').waitFor();
  assert.equal(await page.getByRole('listitem').count(),6);
  assert.ok(await page.getByText('这一份看完了。').isVisible());
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  const links = () => page.getByRole('link',{name:/打开原视频/}).evaluateAll(all=>all.map(a=>a.href));
  const original = await links();
  await page.reload();
  await page.getByText('43:40 / 45:00').waitFor();
  assert.deepEqual(await links(), original);
  const bili = 'https://www.bilibili.com/video/BV1xmA2eMEFF/';
  const appLink = page.getByRole('link', {name:'用焦点哔哩打开：大语言模型的简要解释'});
  assert.equal(await appLink.getAttribute('href'),
    'intent://www.bilibili.com/video/BV1xmA2eMEFF/#Intent;scheme=https;package=com.focubili.app;end');
  assert.equal(await page.getByRole('link',{name:'打开原视频：大语言模型的简要解释'}).getAttribute('href'), bili);
  assert.equal(await page.getByRole('link',{name:/用焦点哔哩打开/}).count(),1);
  const desktop = await browser.newPage();
  await desktop.goto(origins.url());
  await desktop.getByText('43:40 / 45:00').waitFor();
  assert.equal(await desktop.getByRole('link',{name:/用焦点哔哩打开/}).count(),0);
  await desktop.close();
  // Intercept the external page to verify click/navigation without relying on a playback provider in CI.
  await page.route(original[0], r=>r.fulfill({contentType:'text/html',body:'<h1>External destination</h1>'}));
  await page.getByRole('link',{name:/打开原视频：树/}).click();
  await page.waitForURL(original[0]);
  await page.getByRole('heading',{name:'External destination'}).waitFor();
  await page.goBack();
  await page.getByText('43:40 / 45:00').waitFor();
  console.log('WR-01: Pixel 7 emulation passed layout, 6 cards, refresh stability and intercepted external navigation/back.');
} finally { await browser.close(); }
