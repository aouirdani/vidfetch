import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { readFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const require = createRequire(resolve('package.json'));
const sharp = require('sharp');
assert.ok(process.env.VIDFETCH_BENCH_WORK, 'Set VIDFETCH_BENCH_WORK to the sample directory');
const work = resolve(process.env.VIDFETCH_BENCH_WORK);
const dest = fileURLToPath(new URL('./figures/', import.meta.url));
const lab = JSON.parse(await readFile(new URL('./measurements.json', import.meta.url), 'utf8'));

function png(file, filter, audio = false) {
  return execFileSync('ffmpeg', [
    '-v', 'error', '-i', join(work, file), ...(audio ? ['-filter_complex', filter] : ['-vf', filter]),
    '-frames:v', '1', '-codec:v', 'png', '-f', 'image2pipe', '-',
  ]);
}
const frame = (file, n, composition) => png(file, `select=eq(n\\,${n}),${composition}`);
const graphic = (width, height, text) => Buffer.from(
  `<svg width="${width}" height="${height}" xmlns="http://www.w3.org/2000/svg"><g font-family="sans-serif" font-size="16" fill="#162844">${text}</g></svg>`);
const label = (x, y, value, anchor = 'start') => `<text x="${x}" y="${y}" text-anchor="${anchor}">${value}</text>`;

async function save(name, width, height, elements, text) {
  await sharp({ create: { width, height, channels: 3, background: '#f0f3f8' } })
    .composite([...elements, { input: graphic(width, height, text) }])
    .webp({ lossless: true }).toFile(join(dest, name));
}

const region = 'scale=1920:1080:flags=bicubic,crop=346:218:580:364';
await save('archive-vs-share.webp', 708, 264, [
  { input: frame('bunny-restored.mp4', 42, region), left: 0, top: 34 },
  { input: frame('bunny-share.mp4', 42, region), left: 362, top: 34 },
], label(173, 23, 'Restored master · SHA-256 matches', 'middle') + label(535, 23, '720p share copy · re-encoded', 'middle'));

const full = lab.previews.find(p => p.input === 'steel-avc.mp4');
const incomplete = lab.previews.find(p => p.input === 'steel-incomplete.mp4');
const width = 425;
const start = 306;
const marker = (seconds, y, fill) => `<rect x="${start}" y="${y}" width="${width * seconds / full.declaredSeconds}" height="20" rx="3" fill="${fill}"/>`;
await save('incomplete-download.webp', 756, 248, [
  { input: frame('steel-avc.mp4', 36, 'scale=280:-2'), left: 10, top: 65 },
], label(start, 35, 'Duration reported by both files: 8.00 s') +
    label(start, 70, 'Complete file: preview reached the final half-second') +
    marker(full.furthestFrame, 82, '#316853') +
    label(start, 134, `Incomplete file: last observed frame at ${incomplete.furthestFrame.toFixed(2)} s`) +
    marker(incomplete.furthestFrame, 146, '#35618e') +
    label(start, 207, '0 s') + label(start + width, 207, '8 s', 'end') +
    `<path d="M${start} 184h${width}" stroke="#59708a" stroke-width="1"/>`);

await save('phone-landscape-portrait.webp', 612, 290, [
  { input: frame('hevc-phone.mp4', 48, 'scale=412:172'), left: 8, top: 61 },
  { input: frame('portrait-phone.mp4', 12, 'scale=132:234'), left: 460, top: 36 },
], label(213, 23, '1280 × 534 · landscape', 'middle') +
    label(526, 23, '720 × 1280 · portrait', 'middle'));

const waveform = file => png(file, 'aformat=channel_layouts=mono,showwavespic=s=720x72:scale=sqrt:draw=full:filter=peak:colors=0x2c5387', true);
const duration = file => lab.files[file].seconds.toFixed(3);
await save('full-vs-excerpt-audio.webp', 744, 262, [
  { input: waveform('full-192.mp3'), left: 12, top: 35 },
  { input: waveform('exact-192.mp3'), left: 12, top: 164 },
], label(12, 24, 'Full source · MP3 192') +
    label(12, 127, '0 s') + label(732, 127, duration('full-192.mp3') + ' s', 'end') +
    label(12, 154, 'Precise excerpt · MP3 192') +
    label(12, 254, '0 s') + label(732, 254, duration('exact-192.mp3') + ' s', 'end'));
