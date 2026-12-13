import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join, resolve } from 'node:path';

const require = createRequire(resolve('package.json'));
const sharp = require('sharp');
assert.ok(process.env.VIDFETCH_BENCH_WORK, 'Set VIDFETCH_BENCH_WORK to the sample directory');
const work = resolve(process.env.VIDFETCH_BENCH_WORK);
const destination = fileURLToPath(new URL('./figures/', import.meta.url));
const lab = JSON.parse(await readFile(new URL('./measurements.json', import.meta.url), 'utf8'));

function crop(file, frame, filters) {
  return execFileSync('ffmpeg', [
    '-v', 'error', '-i', join(work, file), '-vf',
    `select=eq(n\\,${frame}),${filters}`, '-frames:v', '1', '-codec:v', 'png', '-f', 'image2pipe', '-',
  ]);
}

function graphic(width, height, markup) {
  return Buffer.from(`<svg width="${width}" height="${height}" xmlns="http://www.w3.org/2000/svg"><g font-family="sans-serif" fill="#162844">${markup}</g></svg>`);
}

async function pair(first, second, width, height, names, name) {
  const fullWidth = 2 * width + 16;
  const fullHeight = height + 40;
  const labels = graphic(fullWidth, fullHeight, names.map((value, i) =>
    `<text x="${i * (width + 16) + width / 2}" y="25" text-anchor="middle" font-size="17">${value}</text>`).join(''));
  await sharp({ create: { width: fullWidth, height: fullHeight, channels: 3, background: '#f0f3f8' } })
    .composite([{ input: first, left: 0, top: 36 }, { input: second, left: width + 16, top: 36 }, { input: labels }])
    .webp({ lossless: true }).toFile(join(destination, name));
}

const region = 'scale=1920:1080:flags=bicubic,crop=360:252:576:456';
await pair(crop('bunny-720-light.mp4', 12, region), crop('bunny-1080-strong.mp4', 12, region),
  360, 252, ['720p Light (scaled)', '1080p Strong'], 'bitrate-resolution.webp');

const cropRegion = 'crop=260:170:460:170';
const webm = crop('steel-vp9.webm', 96, cropRegion);
const mp4 = crop('steel-vp9.mp4', 96, cropRegion);
assert.deepEqual(webm, mp4, 'These VP9 files should decode to identical pixel crops');
await pair(webm, mp4, 260, 170, ['VP9 in WebM', 'Same VP9 in MP4'], 'same-frame-two-containers.webp');

const labels = [['MP3 128', 'steel-mp3-128'], ['MP3 192', 'steel-mp3-192'], ['MP3 320', 'steel-mp3-320'], ['M4A · AAC copy', 'steel-aac-copy']];
const markup = labels.map(([label, name], i) => {
  const size = lab.runs.find(run => run.name === name).measured.bytes / 1000;
  const y = 16 + i * 54;
  const bar = size * 1.01;
  return `<text x="12" y="${y + 22}" font-size="16">${label}</text>
    <rect x="150" y="${y}" width="${bar}" height="31" rx="3" fill="${i === 3 ? '#39735c' : '#2c5387'}"/>
    <text x="${160 + bar}" y="${y + 22}" font-size="16">${size.toFixed(1)} kB</text>`;
}).join('');
await sharp({ create: { width: 580, height: 236, channels: 3, background: '#f0f3f8' } })
  .composite([{ input: graphic(580, 236, markup) }])
  .webp({ lossless: true }).toFile(join(destination, 'audio-file-sizes.webp'));
