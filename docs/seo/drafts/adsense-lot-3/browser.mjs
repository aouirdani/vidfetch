import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFile, stat, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';

const require = createRequire(resolve('package.json'));
const { chromium } = require('playwright');
const { en } = JSON.parse(await readFile('src/local-tools/messages.json', 'utf8'));
const folder = resolve(process.env.VIDFETCH_BENCH_WORK ?? process.argv[2] ?? '');
assert.notEqual(folder, process.cwd(), 'Set VIDFETCH_BENCH_WORK to the sample directory');
const base = process.env.VIDFETCH_BENCH_BASE ?? 'http://127.0.0.1:46139';
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);
const samples = ['bunny', 'steel'];
const results = { toolOrigin: base, channel: 'chrome', platform: process.platform, architecture: process.arch, local: [] };
let browser;
try {
  const args = process.env.VIDFETCH_BENCH_SINGLE_PROCESS === '1' ? ['--single-process', '--no-zygote'] : [];
  browser = await chromium.launch({ channel: 'chrome', headless: true, args });
  results.browser = await browser.version();
  const context = await browser.newContext({ acceptDownloads: true });
  await context.addInitScript(() => Object.defineProperty(window, 'showSaveFilePicker', { value: undefined, configurable: true }));
  const requests = [];
  context.on('request', request => {
    const url = new URL(request.url());
    if (['http:', 'https:'].includes(url.protocol) &&
        (url.origin !== base || request.method() !== 'GET' || request.postData() !== null)) requests.push(url.origin);
  });
  const page = await context.newPage();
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
  console.log('Chrome codec capabilities:', results.webCodecs);
  assert.ok(results.webCodecs.avc && results.webCodecs.aac, 'Use Chrome with native AVC and AAC encoders');
  const convert = page.getByRole('button', { name: en.convert, exact: true });
  async function measure(id, { preset, height, input = id + '.mp4', trimMode, checkCodec }) {
    const path = trimMode ? '/trim-video' : '/compress-video';
    const name = checkCodec ? `${id}-import-${checkCodec}` : trimMode ? `${id}-trim-${trimMode}` : `${id}-${height}-${preset}`;
    console.log('Opening', name);
    await page.goto(base + path, { waitUntil: 'networkidle' });
    await page.locator('input[type=file]').setInputFiles(join(folder, input));
    await page.getByText(input, { exact: true }).waitFor({ timeout: 5000 });
    const error = page.locator('[data-local-tool] [role=alert]');
    const link = page.locator('[data-local-download]');
    const budget = 60000;
    const state = await Promise.race([
      convert.waitFor({ timeout: budget }).then(() => 'ready'),
      error.waitFor({ timeout: budget }).then(() => 'cannotOpen'),
    ]);
    if (state === 'cannotOpen') console.log('Input refusal', name, await error.innerText());
    if (checkCodec && state === 'cannotOpen') {
      results.local.push({ id, name, inputCodec: checkCodec, error: await error.innerText() });
      console.log('Browser rejected input', name);
      return;
    }
    if (state !== 'ready') throw Error(name + ': ' + await error.innerText());
    if (trimMode) {
      await page.getByLabel(en.mode, { exact: true }).selectOption(trimMode);
      if (trimMode === 'copy') await page.getByLabel(en.start, { exact: true }).fill('1.1');
      await page.getByLabel(en.end, { exact: true }).fill('3.2');
    } else {
      await page.getByLabel(en.preset, { exact: true }).selectOption(preset);
    }
    if (height) await page.getByLabel(en.maxHeight, { exact: true }).selectOption(height);
    await convert.click({ timeout: 60000 });
    const converted = await Promise.race([
      link.waitFor({ timeout: 180000 }).then(() => true),
      error.waitFor({ timeout: 180000 }).then(() => false),
    ]);
    if (checkCodec && !converted) {
      results.local.push({ id, name, inputCodec: checkCodec, error: await error.innerText() });
      console.log('Browser could not convert input', name);
      return;
    }
    if (!converted) throw Error(name + ': ' + await error.innerText());
    const started = page.waitForEvent('download', { timeout: 60000 });
    await link.click();
    const download = await started;
    const destination = join(folder, name + (download.suggestedFilename().endsWith('.webm') ? '.webm' : '.mp4'));
    await download.saveAs(destination);
    const range = trimMode ? [trimMode === 'copy' ? 1.1 : 0, 3.2] : undefined;
    results.local.push({ id, name, inputCodec: checkCodec ?? 'h264', preset, requestedCap: height, trimMode, range,
      filename: download.suggestedFilename(), savedFile: destination, bytes: (await stat(destination)).size });
    console.log('Browser measurement', name, results.local.at(-1).bytes);
  }
  for (const id of samples) {
    await measure(id, { preset: 'balanced', height: '1080' });
    for (const preset of ['light', 'balanced', 'strong']) await measure(id, { preset, height: '720' });
    await measure(id, { trimMode: 'precise', height: '720' });
    await measure(id, { trimMode: 'copy' });
  }
  for (const id of samples) {
    for (const codec of ['h264', 'hevc', 'av1']) {
      const input = `${id}-${codec}.mp4`;
      try {
        await measure(id, { checkCodec: codec, input, preset: 'balanced', height: '720' });
      } catch (error) {
        if (error.name !== 'TimeoutError') throw error;
        results.local.push({ id, name: `${id}-import-${codec}`, inputCodec: codec, outcome: 'timeout' });
        console.log('No finished result before test timeout', id, codec);
      }
    }
  }
  assert.deepEqual(requests, [], 'External or non-read network request in the local benchmark');
  results.conversionNetwork = 'only same-origin GETs without a request body';
} finally {
  await writeFile(join(folder, 'browser-results.json'), JSON.stringify(results, null, 2) + '\n');
  await browser?.close();
}
