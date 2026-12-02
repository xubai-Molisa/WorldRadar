import { formatDuration, safeVideoUrl, validateEdition } from './edition.mjs';

const status = document.querySelector('#edition');
const list = document.querySelector('#videos');
function add(parent, type, text, className) {
  const node = document.createElement(type);
  if (text) node.textContent = text;
  if (className) node.className = className;
  parent.append(node);
  return node;
}

try {
  const result = await fetch('./playlist.json');
  if (!result.ok) throw new Error('playlist unavailable');
  const edition = await result.json();
  const total = validateEdition(edition);
  status.textContent = edition.videos.length
    ? `手选样片 · ${edition.videos.length} 条 · ${formatDuration(total)} / 45:00`
    : '这一期还没有合适的视频，不必刷新等更新。';
  for (const v of edition.videos) {
    const card = add(list, 'li');
    add(card, 'p', v.category, 'meta');
    add(card, 'h2', v.title);
    add(card, 'p', `${v.creator} · ${formatDuration(v.seconds)}`, 'meta');
    add(card, 'p', v.reason);
    const actions = add(card, 'div', '', 'actions');
    const url = safeVideoUrl(v.url);
    const link = add(actions, 'a', '打开原视频');
    link.href = url;
    link.setAttribute('aria-label', `打开原视频：${v.title}`);
    if (new URL(url).hostname === 'www.bilibili.com') {
      const button = add(actions, 'button', '复制链接');
      const notice = add(card, 'p', '', 'meta');
      notice.setAttribute('role', 'status');
      button.addEventListener('click', async () => {
        try {
          await navigator.clipboard.writeText(url);
          notice.textContent = '已复制，可以打开焦点哔哩。';
        } catch {
          notice.textContent = '无法自动复制，可长按原视频链接复制。';
        }
      });
    }
  }
  document.querySelector('#end').hidden = false;
} catch {
  status.textContent = '片单暂时打不开，请检查网络后再试。';
}
