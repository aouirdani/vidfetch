import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { copyFile, readFile, stat, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';

const require = createRequire(resolve('package.json'));
const { chromium } = require('playwright');
const { en } = JSON.parse(await readFile('src/local-tools/messages.json', 'utf8'));
assert.equal(process.platform, 'darwin');
assert.ok(process.env.VIDFETCH_BENCH_WORK, 'Set VIDFETCH_BENCH_WORK to the sample directory');
const work = resolve(process.env.VIDFETCH_BENCH_WORK);
const base = process.env.VIDFETCH_BENCH_BASE ?? 'http://127.0.0.1:46139';
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);
const browser = await chromium.launch({ channel: 'chrome', headless: true });
const results = { channel: 'chrome', platform: process.platform, arch: process.arch, browser: await browser.version(), runs: [], previews: [], rejections: [] };
try {
  const context = await browser.newContext({ acceptDownloads: true });
  await context.addInitScript(() => Object.defineProperty(window, 'showSaveFilePicker', { value: undefined, configurable: true }));
  const unexpected = [];
  context.on('request', request => {
    const url = new URL(request.url());
    if (['http:', 'https:'].includes(url.protocol) &&
        (url.origin !== base || request.method() !== 'GET' || request.postData() !== null)) unexpected.push(url.origin);
  });
  const page = await context.newPage();
  const convert = page.getByRole('button', { name: en.convert, exact: true });
  const download = page.locator('[data-local-download]');
  const alert = page.locator('[data-local-tool] [role=alert]');
  await page.goto(base + '/compress-video', { waitUntil: 'networkidle' });
  results.webCodecs = await page.evaluate(async () => ({
    avc: (await VideoEncoder.isConfigSupported({
      codec: 'avc1.420033', width: 1920, height: 1080, bitrate: 1000000, framerate: 30,
    })).supported,
    aac: (await AudioEncoder.isConfigSupported({
      codec: 'mp4a.40.2', numberOfChannels: 2, sampleRate: 48000, bitrate: 128000,
    })).supported,
    hevc: (await VideoDecoder.isConfigSupported({
      codec: 'hvc1.1.6.L93.B0', codedWidth: 1280, codedHeight: 720,
    })).supported,
  }));
  assert.ok(results.webCodecs.avc && results.webCodecs.aac && results.webCodecs.hevc);

  async function load(path, input) {
    await page.goto(base + path, { waitUntil: 'networkidle' });
    await page.locator('input[type=file]').setInputFiles(join(work, input));
  }

  async function measure(path, input, file, options) {
    await load(path, input);
    await convert.waitFor({ timeout: 60000 });
    for (const [field, value] of Object.entries(options)) {
      const control = page.getByLabel(en[field], { exact: true });
      if (field === 'start' || field === 'end') await control.fill(value);
      else await control.selectOption(value);
    }
    await convert.click({ timeout: 60000 });
    await download.or(alert).waitFor({ timeout: 120000 });
    assert.equal(await alert.isVisible(), false, file);
    const started = page.waitForEvent('download');
    await download.click();
    const result = await started;
    assert.equal(await result.failure(), null);
    assert.ok(result.suggestedFilename().endsWith(file.slice(file.lastIndexOf('.'))));
    await result.saveAs(join(work, file));
    results.runs.push({ path, input, file, options, bytes: (await stat(join(work, file))).size });
    console.log(file, results.runs.at(-1).bytes);
  }

  async function preview(input) {
    await load('/compress-video', input);
    const player = page.locator('video').first();
    await player.waitFor({ state: 'attached' });
    const check = await player.evaluate(async video => {
      function waitUntil(test, event, timeout = 5000) {
        if (test()) return Promise.resolve(true);
        return new Promise(resolve => {
          const finish = value => {
            clearTimeout(timer);
            video.removeEventListener(event, onEvent);
            video.removeEventListener('error', onError);
            resolve(value);
          };
          const onEvent = () => { if (test()) finish(true); };
          const onError = () => finish(false);
          const timer = setTimeout(onError, timeout);
          video.addEventListener(event, onEvent);
          video.addEventListener('error', onError, { once: true });
        });
      }
      const metadata = await waitUntil(() => video.readyState >= 1, 'loadedmetadata');
      if (!metadata || !Number.isFinite(video.duration)) return { metadata: false };
      const declaredSeconds = video.duration;
      const playback = await new Promise(resolve => {
        let callback;
        let furthestFrame = null;
        const finish = outcome => {
          clearTimeout(timer);
          if (callback !== undefined) video.cancelVideoFrameCallback(callback);
          video.pause();
          resolve({ outcome, furthestFrame });
        };
        const frame = (_now, info) => {
          furthestFrame = info.mediaTime;
          if (furthestFrame >= declaredSeconds - 0.5) finish('reached final half-second');
          else callback = video.requestVideoFrameCallback(frame);
        };
        const timer = setTimeout(() => finish('time budget reached'), 8000);
        video.addEventListener('ended', () => finish('playback ended'), { once: true });
        video.addEventListener('error', () => finish('playback error'), { once: true });
        video.muted = true;
        video.playbackRate = 2;
        callback = video.requestVideoFrameCallback(frame);
        video.play().catch(() => finish('playback refused'));
      });
      return { metadata, declaredSeconds, ...playback };
    });
    results.previews.push({ input, ...check });
    console.log(input, check);
  }

  for (const sample of ['bunny', 'steel']) {
    await copyFile(join(work, sample + '.mp4'), join(work, sample + '-backup.mp4'));
    await copyFile(join(work, sample + '-backup.mp4'), join(work, sample + '-restored.mp4'));
    await measure('/compress-video', sample + '.mp4', sample + '-share.mp4',
      { preset: 'balanced', maxHeight: '720' });
  }
  for (const [name, input] of [['hevc', 'steel-hevc-aac.mp4'], ['webm', 'steel-vp9.webm'],
    ['portrait', 'bunny-portrait.mp4']]) {
    await measure('/compress-video', input, name + '-phone.mp4', { preset: 'balanced', maxHeight: '0' });
  }
  for (const file of ['steel-avc.mp4', 'steel-incomplete.mp4', 'steel-restored.mp4', 'hevc-phone.mp4',
    'webm-phone.mp4', 'portrait-phone.mp4']) await preview(file);

  const cut = { start: '1.1', end: '5.1' };
  await measure('/trim-video', 'steel-avc.mp4', 'steel-exact-range.mp4',
    { ...cut, mode: 'precise', maxHeight: '0' });
  await measure('/trim-video', 'steel-avc.mp4', 'steel-keyframe-range.mp4', { ...cut, mode: 'copy' });
  for (const [prefix, input] of [['full', 'steel-avc.mp4'], ['exact', 'steel-exact-range.mp4'],
    ['keyframe', 'steel-keyframe-range.mp4']]) {
    await measure('/video-to-mp3', input, prefix + '-192.mp3', { audioFormat: 'mp3', bitrate: '192' });
  }
  await measure('/video-to-mp3', 'steel-exact-range.mp4', 'exact-aac-copy.m4a', { audioFormat: 'm4a' });

  for (const [path, input, message] of [
    ['/compress-video', 'empty.mp4', en.errors.SIZE],
    ['/video-to-mp3', 'steel-silent.mp4', en.errors.AUDIO],
  ]) {
    await load(path, input);
    await alert.waitFor({ timeout: 15000 });
    assert.equal(await alert.innerText(), message);
    assert.ok(await convert.count() === 0 || !await convert.isEnabled());
    results.rejections.push({ path, input, message });
  }
  assert.deepEqual(unexpected, []);
  results.conversionNetwork = 'only same-origin GET requests without a request body';
} finally {
  await writeFile(join(work, 'browser-results.json'), JSON.stringify(results, null, 2) + '\n');
  await browser.close();
}
