import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFile, stat, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';

const require = createRequire(resolve('package.json'));
const { chromium } = require('playwright');
const { en } = JSON.parse(await readFile('src/local-tools/messages.json', 'utf8'));
const base = process.env.VIDFETCH_BENCH_BASE ?? 'http://127.0.0.1:46139';
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);
assert.ok(process.env.VIDFETCH_BENCH_WORK, 'Set VIDFETCH_BENCH_WORK to the sample directory');
assert.equal(process.platform, 'darwin', 'Run this measurement with Google Chrome on macOS');
const folder = resolve(process.env.VIDFETCH_BENCH_WORK);
const results = { channel: 'chrome', platform: process.platform, arch: process.arch, browser: '', runs: [] };
const browser = await chromium.launch({ channel: 'chrome', headless: true });
try {
  results.browser = await browser.version();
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
  const downloadLink = page.locator('[data-local-download]');
  const alert = page.locator('[data-local-tool] [role=alert]');
  await page.goto(base + '/compress-video', { waitUntil: 'networkidle' });
  results.webCodecs = await page.evaluate(async () => ({
    avc: (await VideoEncoder.isConfigSupported({
      codec: 'avc1.420033', width: 1920, height: 1080, bitrate: 1000000, framerate: 30,
    })).supported,
    aac: (await AudioEncoder.isConfigSupported({
      codec: 'mp4a.40.2', numberOfChannels: 2, sampleRate: 48000, bitrate: 128000,
    })).supported,
  }));
  assert.ok(results.webCodecs.avc && results.webCodecs.aac);

  async function measure(path, input, name, options, expectedExtension) {
    await page.goto(base + path, { waitUntil: 'networkidle' });
    await page.locator('input[type=file]').setInputFiles(join(folder, input));
    await page.getByText(input, { exact: true }).waitFor({ timeout: 5000 });
    await convert.waitFor({ timeout: 60000 });
    for (const [field, value] of Object.entries(options)) {
      const control = page.getByLabel(en[field], { exact: true });
      if (field === 'start' || field === 'end') await control.fill(value);
      else await control.selectOption(value);
    }
    if (!expectedExtension) {
      await alert.waitFor({ timeout: 20000 });
      assert.match(await alert.innerText(), /AAC/i);
      assert.equal(await convert.isEnabled(), false);
      results.runs.push({ path, name, input, options, result: 'AAC input required' });
      return;
    }
    await convert.click({ timeout: 60000 });
    await downloadLink.or(alert).waitFor({ timeout: 120000 });
    assert.equal(await alert.isVisible(), false, name);
    const started = page.waitForEvent('download');
    await downloadLink.click();
    const download = await started;
    assert.equal(await download.failure(), null);
    assert.ok(download.suggestedFilename().endsWith('.' + expectedExtension), name);
    const file = name + '.' + expectedExtension;
    await download.saveAs(join(folder, file));
    results.runs.push({ path, name, input, options, file, bytes: (await stat(join(folder, file))).size });
    console.log(name, results.runs.at(-1).bytes);
  }

  for (const sample of ['bunny', 'steel']) {
    for (const maxHeight of ['720', '1080']) {
      for (const preset of ['strong', 'light']) {
        await measure('/compress-video', sample + '.mp4', `${sample}-${maxHeight}-${preset}`, { maxHeight, preset }, 'mp4');
      }
    }
    for (const bitrate of ['128', '192', '320']) {
      await measure('/video-to-mp3', sample + '.mp4', `${sample}-mp3-${bitrate}`, { audioFormat: 'mp3', bitrate }, 'mp3');
    }
    await measure('/video-to-mp3', sample + '.mp4', sample + '-aac-copy', { audioFormat: 'm4a' }, 'm4a');
  }

  for (const [input, extension] of [['steel-avc.mp4', 'mp4'], ['steel-vp9.webm', 'webm']]) {
    const stem = input.split('.')[0];
    const trim = { start: '1.1', end: '5.1' };
    await measure('/trim-video', input, stem + '-copy', { ...trim, mode: 'copy' }, extension);
    await measure('/trim-video', input, stem + '-precise', { ...trim, mode: 'precise', maxHeight: '720' }, 'mp4');
  }
  await measure('/video-to-mp3', 'steel-vp9.webm', 'opus-to-m4a', { audioFormat: 'm4a' }, null);
  assert.deepEqual(unexpected, [], 'Conversion used an external origin or sent a request body');
  results.conversionNetwork = 'only same-origin GET requests without a request body';
} finally {
  await writeFile(join(folder, 'browser-results.json'), JSON.stringify(results, null, 2) + '\n');
  await browser.close();
}
