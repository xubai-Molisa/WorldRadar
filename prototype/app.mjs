import { formatDuration, focuBiliIntent, safeVideoUrl, validateEdition } from './edition.mjs';

const fromDb = new URLSearchParams(location.search).get('edition') === 'db';
const status = document.querySelector('#edition');
const list = document.querySelector('#videos');
const end = document.querySelector('#end');
const retry = document.querySelector('#retry');
const network = document.querySelector('#network');

function add(parent, type, text, className) {
  const node = document.createElement(type);
  if (text) node.textContent = text;
  if (className) node.className = className;
  parent.append(node);
  return node;
}

function showNetwork() {
  network.hidden = navigator.onLine;
  network.textContent = navigator.onLine ? '' : (fromDb ? '当前离线。数据库片单需要连上服务。' : '当前离线。若片单已缓存，仍可浏览；播放原视频需要联网。');
}
addEventListener('online', showNetwork);
addEventListener('offline', showNetwork);
showNetwork();

function renderVideo(v) {
  const card = document.createElement('li');
  add(card, 'p', v.category, 'meta');
  add(card, 'h2', v.title);
  add(card, 'p', `${v.creator} · ${formatDuration(v.seconds)}`, 'meta');
  add(card, 'p', v.reason);
  const actions = add(card, 'div', '', 'actions');
  const url = safeVideoUrl(v.url);
  const link = add(actions, 'a', '打开原视频');
  link.href = url;
  link.setAttribute('aria-label', `打开原视频：${v.title}`);
  const intent = focuBiliIntent(url);
  if (intent && /Android/i.test(navigator.userAgent)) {
    const openApp = add(actions, 'a', '用焦点哔哩打开');
    openApp.href = intent;
    openApp.setAttribute('aria-label', `用焦点哔哩打开：${v.title}`);
  }
  const button = add(actions, 'button', '复制原链接');
  button.type = 'button';
  button.setAttribute('aria-label', `复制原链接：${v.title}`);
  const notice = add(card, 'p', '', 'meta');
  notice.setAttribute('role', 'status');
  const manual = add(card, 'input', '', 'manual-copy');
  manual.type = 'url';
  manual.value = url;
  manual.readOnly = true;
  manual.hidden = true;
  manual.setAttribute('aria-label', `可手动复制的原链接：${v.title}`);
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(url);
      manual.hidden = true;
      notice.textContent = intent
        ? '已复制，可打开焦点哔哩。' : '已复制原链接。';
    } catch {
      manual.hidden = false;
      manual.focus();
      manual.select();
      notice.textContent = '未能自动复制。请长按选中的链接，选择复制。';
    }
  });
  return card;
}

async function load() {
  retry.hidden = true;
  end.hidden = true;
  status.textContent = fromDb ? '正在读取数据库片单…' : '正在读取手选样片…';
  try {
    const result = await fetch(fromDb ? '/api/v1/today' : './playlist.json', {signal: AbortSignal.timeout(8000)});
    if (!result.ok) throw new Error('playlist unavailable');
    const edition = await result.json();
    if (fromDb && (!['fixture','live'].includes(edition.mode) || !/^\d{4}-\d{2}-\d{2}$/.test(edition.day))) {
      throw new Error('invalid database metadata');
    }
    const total = validateEdition(edition);
    const caption = !fromDb ? '手选样片' : edition.mode === 'fixture' ? '数据库演示' : '来源片单';
    list.replaceChildren(...edition.videos.map(renderVideo));
    status.textContent = edition.videos.length
      ? `${caption} · ${edition.videos.length} 条 · ${formatDuration(total)} / 45:00`
      : `${caption} · 这一期还没有合适的视频，不必刷新等更新。`;
    end.hidden = false;
  } catch {
    status.textContent = navigator.onLine ? '片单没能加载。可以重试，不会换一批推荐。'
      : (fromDb ? '连上片单服务后再试。' : '没有可用的本地片单，联网后再试。');
    retry.hidden = false;
  }
}

retry.addEventListener('click', load);
load();
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('./sw.js').catch(() => {
    // The prototype remains usable online when the device does not allow caching.
  });
}
