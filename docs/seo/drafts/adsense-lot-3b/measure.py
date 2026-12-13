#!/usr/bin/env python3
"""Measure the actual downloads and check which outputs preserve encoded packets."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def probe(path, *options):
    return json.loads(subprocess.check_output(
        ['ffprobe', '-v', 'error', *options, '-of', 'json', str(path)]
    ))


def inspect(path):
    info = probe(path, '-show_format', '-show_streams')
    duration = float(info['format']['duration'])
    size = path.stat().st_size
    with path.open('rb') as file:
        sha256 = hashlib.file_digest(file, 'sha256').hexdigest()
    return {
        'file': path.name,
        'bytes': size,
        'seconds': duration,
        'meanFileKbps': size * 8 / duration / 1000,
        'sha256': sha256,
        'streams': [
            {key: track[key] for key in ('codec_type', 'codec_name', 'width', 'height',
                                        'channels', 'sample_rate', 'avg_frame_rate') if key in track}
            for track in info['streams']
        ],
    }


def packets(path, track):
    info = probe(path, '-select_streams', track, '-show_packets', '-show_data_hash', 'sha256')
    return [packet['data_hash'] for packet in info['packets'] if 'data_hash' in packet]


def verify_copy(reference, candidate, track, *, equal=False):
    before, after = packets(reference, track), packets(candidate, track)
    assert before and after, (reference.name, candidate.name, track)
    matches = before == after if equal else any(
        before[offset:offset + len(after)] == after
        for offset in range(len(before) - len(after) + 1)
    )
    assert matches, (reference.name, candidate.name, track, 'encoded packets differed')
    return len(after)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--release', required=True)
    parser.add_argument('--date', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = args.work
    lab = json.loads((work / 'browser-results.json').read_text())
    assert len(lab['runs']) == 21 and lab['conversionNetwork'].startswith('only same-origin GET')
    inputs = ['bunny.mp4', 'steel.mp4', 'steel-avc.mp4', 'steel-vp9.webm', 'steel-vp9.mp4']
    for run in lab['runs']:
        if 'file' not in run:
            assert run['result'] == 'AAC input required'
            continue
        file = work / run['file']
        run['measured'] = inspect(file)
        subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-i', str(file), '-f', 'null', '-'], check=True)
    lab['inputs'] = [inspect(work / name) for name in inputs]
    lab['packetVerification'] = {
        file: {track: verify_copy(work / source, work / file, track, equal=equal) for track in tracks}
        for source, file, tracks, equal in [
            ('bunny.mp4', 'bunny-aac-copy.m4a', ['a:0'], True),
            ('steel.mp4', 'steel-aac-copy.m4a', ['a:0'], True),
            ('steel-vp9.webm', 'steel-vp9.mp4', ['v:0', 'a:0'], True),
            ('steel-avc.mp4', 'steel-avc-copy.mp4', ['v:0', 'a:0'], False),
            ('steel-vp9.webm', 'steel-vp9-copy.webm', ['v:0', 'a:0'], False),
        ]
    }
    lab['release'] = args.release
    lab['measurementDate'] = args.date
    lab['ffmpeg'] = subprocess.check_output(['ffmpeg', '-version'], text=True).splitlines()[0]
    args.output.write_text(json.dumps(lab, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
