#!/usr/bin/env python3
"""Aggregate completed weekly windows without retaining individual transfers."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

from common import KitError, STATE, WORKER, load, lock, require, save

DIRECTORY = STATE / "measurement"
STATE_FILE = DIRECTORY / "progress.json"
EVENT = "vidfetch_public_measurement_v1"
WEEK = 7 * 86400
MINIMUM = 30
BUCKETS = ("mp4_576p", "mp3_192")
TERMINAL = ("completed", "failed", "aborted", "expired")
KEYS = {"event", "bucket", "status", "bytes", "media_ms", "prepare_ms"}


def utc(stamp):
    return datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def empty():
    return {"terminal": 0, "completed": 0, "prepared": 0, "prepare_ms": 0,
            "buckets": {name: {"n": 0, "bytes": 0, "media_ms": 0} for name in BUCKETS}}


def integer_between(value, low, high):
    return type(value) is int and low <= value <= high


def add(stats, event):
    if not isinstance(event, dict) or set(event) != KEYS or event["event"] != EVENT:
        return
    bucket, status = event["bucket"], event["status"]
    media, prepare, length = event["media_ms"], event["prepare_ms"], event["bytes"]
    if (bucket not in (*BUCKETS, "other") or status not in TERMINAL
        or not integer_between(length, 0, 256 * 1024**2)
        or (status == "completed" and not length)
        or (media is not None and not integer_between(media, 1, 1800_000))
        or (prepare is not None and not integer_between(prepare, 0, 600_000))):
        return
    stats["terminal"] += 1
    if prepare is not None:
        stats["prepared"] += 1
        stats["prepare_ms"] += prepare
    if status != "completed":
        return
    stats["completed"] += 1
    if media is not None and bucket in BUCKETS:
        group = stats["buckets"][bucket]
        group["n"] += 1
        group["bytes"] += length
        group["media_ms"] += media


def journal(start, end):
    result = subprocess.run(
        ["/usr/bin/journalctl", "--unit", WORKER, "--since", f"@{start}", "--until", f"@{end}",
         "--output", "json", "--output-fields", "MESSAGE,__REALTIME_TIMESTAMP", "--no-pager"],
        text=True, capture_output=True, timeout=60, check=False,
    )
    require(result.returncode == 0, "Journal des mesures indisponible")
    for line in result.stdout.splitlines():
        try:
            row = json.loads(line)
            stamp = int(row["__REALTIME_TIMESTAMP"])
            if start * 1_000_000 <= stamp < end * 1_000_000:
                yield json.loads(row["MESSAGE"])
        except (ValueError, KeyError, TypeError):
            continue


def report(stats, start, end):
    require(end - start == WEEK, "Fenêtre hebdomadaire incomplète")
    result = {"schema": 1, "from_utc": utc(start), "until_utc": utc(end), "minimum": MINIMUM}
    if stats["terminal"] < MINIMUM:
        return {**result, "status": "insufficient_sample"}
    prepared = stats["prepared"]
    groups = {}
    for name in BUCKETS:
        group = stats["buckets"][name]
        if group["n"] >= MINIMUM:
            bytes_per_ms = group["bytes"] / group["media_ms"]
            groups[name] = {"n": group["n"], "MB_per_minute": round(bytes_per_ms * 0.06, 3),
                            "mean_file_kbps": round(bytes_per_ms * 8, 1)}
        else:
            groups[name] = {"status": "insufficient_sample"}
    return {**result, "status": "ready", "terminal_transfers": stats["terminal"],
            "completed": stats["completed"], "success_percent": round(100 * stats["completed"] / stats["terminal"], 1),
            "preparation": {"n": prepared, "mean_ms": round(stats["prepare_ms"] / prepared)}
            if prepared >= MINIMUM else {"status": "insufficient_sample"}, "formats": groups}


def write_report(data, start):
    path = DIRECTORY / f"week-{start}.json"
    if path.exists():
        require(load(path) == data, "Rapport hebdomadaire déjà figé avec un contenu différent")
    else:
        save(path, data)
    print(f"Mesure VidFetch {data['from_utc']} → {data['until_utc']} : {data['status']}", flush=True)


def collect(now):
    current = load(STATE_FILE)
    while current["through"] < now:
        start = current["start"]
        end = min(start + WEEK, now)
        for event in journal(current["through"], end):
            add(current["stats"], event)
        current["through"] = end
        if end == start + WEEK:
            write_report(report(current["stats"], start, end), start)
            current = {"start": end, "through": end, "stats": empty()}
        save(STATE_FILE, current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--arm", action="store_true")
    modes.add_argument("--collect", action="store_true")
    modes.add_argument("--status", action="store_true")
    modes.add_argument("--first-report", action="store_true")
    args = parser.parse_args()
    require(DIRECTORY.is_dir(), "Répertoire privé de collecte absent")
    with lock(DIRECTORY / "lock"):
        if args.arm and not STATE_FILE.exists():
            start = int(time.time())
            save(STATE_FILE, {"start": start, "through": start, "stats": empty()})
        if args.collect:
            # Give journald time to accept the final entries at the checkpoint boundary.
            collect(int(time.time()) - 30)
        elif args.first_report:
            first = min(DIRECTORY.glob("week-*.json"), default=None)
            require(first is not None, "Première semaine de données en cours")
            print(json.dumps(load(first), ensure_ascii=False))
        else:
            state = load(STATE_FILE)
            print(json.dumps({"window_start_utc": utc(state["start"]), "through_utc": utc(state["through"]),
                              "next_report_after_utc": utc(state["start"] + WEEK), "minimum_per_metric": MINIMUM}))


if __name__ == "__main__":
    try:
        main()
    except (KitError, OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"Mesure VidFetch : {str(error) if isinstance(error, KitError) else type(error).__name__}", file=sys.stderr)
        raise SystemExit(1) from None
