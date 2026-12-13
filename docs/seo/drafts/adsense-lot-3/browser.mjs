import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFile, stat, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
const require = createRequire('/deps/package.json');
const { chromium } = require('playwright');
const { en } = JSON.parse(await readFile('/work/messages.json', 'utf8'));
const folder = '/work';
const base = process.env.VIDFETCH_BENCH_BASE ?? 'http://127.0.0.1:46139';
const videos = { bunny: true, steel: true };
const results = { toolOrigin: base, platform: process.platform, architecture: process.arch, local: [] };
let browser;
try {
  browser = await chromium.launch({ headless: true });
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
  const convert = page.getByRole('button', { name: en.convert, exact: true });
  async function measure(id, { preset, height, input = id + '.mp4', trim, checkCodec }) {
    const path = trim ? '/trim-video' : '/compress-video';
    const name = checkCodec ? `${id}-import-${checkCodec}` : trim ? `${id}-trim` : `${id}-${height}-${preset}`;
    console.log('Opening', name);
    await page.goto(base + path, { waitUntil: 'networkidle' });
    await page.locator('input[type=file]').setInputFiles(join(folder, input));
    await page.getByText(input, { exact: true }).waitFor({ timeout: 5000 });
    const error = page.locator('[data-local-tool] [role=alert]');
    const link = page.locator('[data-local-download]');
    const budget = checkCodec ? 20000 : 60000;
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
    if (trim) {
      await page.getByLabel(en.mode, { exact: true }).selectOption('precise');
      await page.getByLabel(en.end, { exact: true }).fill(String(trim));
    } else {
      await page.getByLabel(en.preset, { exact: true }).selectOption(preset);
    }
    await page.getByLabel(en.maxHeight, { exact: true }).selectOption(height);
    await convert.click({ timeout: 60000 });
    const converted = await Promise.race([
      link.waitFor({ timeout: checkCodec ? 20000 : 180000 }).then(() => true),
      error.waitFor({ timeout: checkCodec ? 20000 : 180000 }).then(() => false),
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
    results.local.push({ id, name, inputCodec: checkCodec ?? 'h264', preset, requestedCap: height, trim, filename: download.suggestedFilename(), savedFile: destination, bytes: (await stat(destination)).size });
    console.log('Browser measurement', name, results.local.at(-1).bytes);
  }
  for (const id of Object.keys(videos)) {
    await measure(id, { preset: 'balanced', height: '1080' });
    for (const preset of ['light', 'balanced', 'strong']) await measure(id, { preset, height: '720' });
    await measure(id, { trim: 3.2, height: '720' });
  }
  for (const id of Object.keys(videos)) {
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
