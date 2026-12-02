export const MAX_SECONDS = 45 * 60;

export function formatDuration(seconds) {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

export function safeVideoUrl(value) {
  try {
    const u = new URL(value);
    if (u.protocol !== 'https:' || u.username || u.password || u.port) return null;
    if (u.hostname === 'www.ted.com' && /^\/talks\/[a-z0-9_]+\/?$/.test(u.pathname)) return u.href;
    if (u.hostname === 'www.bilibili.com' && /^\/video\/BV[a-zA-Z0-9]{10}\/?$/.test(u.pathname)) return u.href;
  } catch {}
  return null;
}

export function validateEdition(edition) {
  if (!edition || !Array.isArray(edition.videos) || edition.videos.length > 10) {
    throw new Error('invalid playlist');
  }
  const ids = new Set();
  let total = 0;
  for (const v of edition.videos) {
    if (!v || !['id','title','creator','category','reason'].every(k => typeof v[k] === 'string' && v[k].trim()) ||
        ids.has(v.id) || !safeVideoUrl(v.url) || !Number.isInteger(v.seconds) || v.seconds < 1) {
      throw new Error('invalid video');
    }
    ids.add(v.id);
    total += v.seconds;
  }
  if (total > MAX_SECONDS) throw new Error('over budget');
  return total;
}
