import { readFileSync } from 'node:fs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { validateEdition, safeVideoUrl, formatDuration, focuBiliIntent } from './edition.mjs';
const edition = JSON.parse(readFileSync(new URL('./playlist.json', import.meta.url)));
const first = edition.videos[0];
test('hand-picked edition has 6–10 links and multiple categories', () => {
  assert.ok(edition.videos.length >= 6);
  assert.ok(new Set(edition.videos.map(v => v.category)).size > 1);
  assert.ok(validateEdition(edition) <= 2700);
});
test('45 minutes inclusive; an extra second is rejected', () => {
  assert.equal(validateEdition({ videos:[{...first,seconds:2700}] }),2700);
  assert.throws(() => validateEdition({ videos:[{...first,seconds:2701}] }),/over budget/);
  assert.equal(formatDuration(2700),'45:00');
});
test('reject bad durations, duplicate IDs and non-source links', () => {
  for (const seconds of [undefined,0,-1,2.5,'42']) assert.throws(() => validateEdition({videos:[{...first,seconds}]}));
  assert.throws(() => validateEdition({videos:[first,first]}));
  for (const link of ['javascript:alert(1)','http://www.ted.com/talks/name','https://www.ted.com.evil.test/talks/name','https://fake@www.ted.com/talks/name']) assert.equal(safeVideoUrl(link),null);
});
test('allows an empty edition and canonical Bilibili watch links', () => {
  assert.equal(validateEdition({videos:[]}),0);
  assert.equal(safeVideoUrl('https://www.bilibili.com/video/BV1xmA2eMEFF/'),'https://www.bilibili.com/video/BV1xmA2eMEFF/');
});
test('only validated Bilibili paths are allowed to target stable FocuBili', () => {
  const video = 'https://www.bilibili.com/video/BV1xmA2eMEFF';
  const expected = 'intent://www.bilibili.com/video/BV1xmA2eMEFF/#Intent;scheme=https;package=com.focubili.app;end';
  assert.equal(focuBiliIntent(video), expected);
  assert.equal(focuBiliIntent(video + '/?next=foo#Intent;package=other;end'), expected);
  for (const invalid of [first.url, video + '/foo', 'https://example.com/video/BV1xmA2eMEFF', null]) {
    assert.equal(focuBiliIntent(invalid), null);
  }
});

test('only the original Blender video watch path is supported', () => {
  const valid = 'https://video.blender.org/videos/watch/1d07c26c-38e1-47ac-a086-1748813cd363';
  assert.equal(safeVideoUrl(valid), valid);
  assert.equal(safeVideoUrl('https://video.blender.org/about'), null);
  assert.equal(safeVideoUrl(valid.replace('video.blender.org', 'video.blender.org.example.com')), null);
});
