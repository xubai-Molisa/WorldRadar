import { chromium, devices } from 'playwright';
import assert from 'node:assert/strict';
const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || undefined});
const base = process.env.WORLDRADAR_URL || 'http://127.0.0.1:8000/';
const total = '43:40 / 45:00';
try {
  const mobile = await browser.newContext(devices['Pixel 7']);
  const page = await mobile.newPage();
  await page.goto(base);
  await page.getByText(total).waitFor();
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  await mobile.setOffline(true);
  await page.reload();
  await page.getByText(total).waitFor();
  assert.equal(await page.getByRole('listitem').count(),6);
  await page.getByText(/播放原视频需要联网/).waitFor();
  await mobile.setOffline(false);
  await page.getByText(/播放原视频需要联网/).waitFor({state:'hidden'});
  await mobile.close();

  const denied = await browser.newContext({...devices['Pixel 7'],serviceWorkers:'block'});
  await denied.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', {value: {writeText: async () => {
      throw new DOMException('Clipboard blocked by test', 'NotAllowedError');
    }}});
  });
  const recovery = await denied.newPage();
  let failure = true;
  await recovery.route('**/playlist.json', (route) => failure
    ? route.fulfill({status:503,body:'fixture unavailable'}) : route.continue());
  await recovery.goto(base);
  await recovery.getByText(/不会换一批推荐/).waitFor();
  failure = false;
  await recovery.getByRole('button',{name:'重试加载'}).click();
  await recovery.getByText(total).waitFor();
  assert.equal(await recovery.getByRole('listitem').count(),6);
  await recovery.getByRole('button',{name:/复制原链接：大语言模型/}).click();
  await recovery.getByText(/未能自动复制/).waitFor();
  const manual = recovery.getByRole('textbox',{name:/可手动复制的原链接：大语言模型/});
  assert.equal(await manual.inputValue(),await recovery.getByRole('link',{name:/打开原视频：大语言模型/}).getAttribute('href'));
  console.log('WR-01: offline reload, online recovery, retry after HTTP 503, and denied clipboard fallback passed.');
} finally { await browser.close(); }
