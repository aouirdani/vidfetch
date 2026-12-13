#!/usr/bin/env python3
"""Measure saved browser files, restore checks and deliberately incomplete samples."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def probe(path, *options):
    return json.loads(subprocess.check_output(
        ['ffprobe', '-v', 'fatal', *options, '-of', 'json', str(path)]
    ))


def inspect(path):
    with path.open('rb') as file:
        sha256 = hashlib.file_digest(file, 'sha256').hexdigest()
    stats = {'file': path.name, 'bytes': path.stat().st_size, 'sha256': sha256}
    if not stats['bytes']:
        return stats
    info = probe(path, '-show_format', '-show_streams')
    duration = float(info['format']['duration'])
    decode = subprocess.run(
        ['ffmpeg', '-v', 'error', '-xerror', '-i', str(path), '-f', 'null', '-'],
        capture_output=True, check=False,
    )
    return {
        **stats, 'seconds': duration, 'meanFileKbps': stats['bytes'] * 8 / duration / 1000,
        'decodeComplete': decode.returncode == 0,
        'streams': [
            {key: track[key] for key in ('codec_type', 'codec_name', 'width', 'height',
                                        'channels', 'sample_rate', 'avg_frame_rate') if key in track}
            for track in info['streams']
        ],
    }


def audio_packets(path):
    info = probe(path, '-select_streams', 'a:0', '-show_packets', '-show_data_hash', 'sha256')
    return info['packets']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--release', required=True)
    parser.add_argument('--date', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = args.work
    lab = json.loads((work / 'browser-results.json').read_text())
    assert len(lab['runs']) == 11 and len(lab['rejections']) == 2
    assert lab['conversionNetwork'].startswith('only same-origin GET')
    inputs = [
        'bunny.mp4', 'bunny-backup.mp4', 'bunny-restored.mp4',
        'steel.mp4', 'steel-backup.mp4', 'steel-restored.mp4',
        'steel-avc.mp4', 'steel-incomplete.mp4', 'empty.mp4', 'steel-silent.mp4',
        'steel-hevc-aac.mp4', 'steel-vp9.webm', 'bunny-portrait.mp4',
    ]
    outputs = [run['file'] for run in lab['runs']]
    files = {name: inspect(work / name) for name in inputs + outputs}
    assert all(files[filename]['decodeComplete'] for filename in outputs)
    assert files['steel-avc.mp4']['decodeComplete'] and not files['steel-incomplete.mp4']['decodeComplete']
    assert files['steel-incomplete.mp4']['seconds'] == files['steel-avc.mp4']['seconds']
    assert files['steel-incomplete.mp4']['bytes'] == files['steel-avc.mp4']['bytes'] * 2 // 5
    for sample in ['bunny', 'steel']:
        source = files[f'{sample}.mp4']['sha256']
        assert files[f'{sample}-backup.mp4']['sha256'] == files[f'{sample}-restored.mp4']['sha256'] == source
        assert files[f'{sample}-share.mp4']['sha256'] != source
    original = audio_packets(work / 'steel-exact-range.mp4')
    copied = audio_packets(work / 'exact-aac-copy.m4a')
    before = [packet['data_hash'] for packet in original]
    after = [packet['data_hash'] for packet in copied]
    discarded_count = len(before) - len(after)
    assert after and discarded_count >= 0 and after == before[discarded_count:]
    assert all(float(packet['pts_time']) + float(packet['duration_time']) <= 0
               for packet in original[:discarded_count])
    lab.update(release=args.release, measurementDate=args.date, files=files,
               aacCopy={'sourcePackets': len(original), 'copiedPackets': len(copied),
                        'omittedBeforeZero': discarded_count, 'copiedHashesMatch': True},
               ffmpeg=subprocess.check_output(['ffmpeg', '-version'], text=True).splitlines()[0])
    args.output.write_text(json.dumps(lab, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
