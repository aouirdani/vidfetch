import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import weekly_measurement as metric
from common import KitError, load, save


def event(**override):
    return {"event": metric.EVENT, "status": "completed", "bucket": "mp4_576p", "media_ms": 30_000,
            "prepare_ms": 2000, "bytes": 750_000, **override}


class WeeklyMeasurement(unittest.TestCase):
    def test_requires_a_full_week_of_data(self):
        with self.assertRaises(KitError):
            metric.report(metric.empty(), 0, metric.WEEK - 1)

    def test_threshold_applies_globally_and_per_format(self):
        totals = metric.empty()
        for _ in range(29):
            metric.add(totals, event())
        self.assertEqual(metric.report(totals, 0, metric.WEEK)["status"], "insufficient_sample")
        metric.add(totals, event(bucket="mp3_192", bytes=720_000, prepare_ms=4000))
        result = metric.report(totals, 0, metric.WEEK)
        self.assertEqual(result["preparation"], {"n": 30, "mean_ms": 2067})
        self.assertEqual(result["formats"]["mp4_576p"], {"status": "insufficient_sample"})
        self.assertEqual(result["formats"]["mp3_192"], {"status": "insufficient_sample"})
        for _ in range(29):
            metric.add(totals, event(bucket="mp3_192", bytes=720_000))
        metric.add(totals, event(media_ms=60_000, bytes=2_250_000))
        metric.add(totals, event(status="expired", bytes=0))
        result = metric.report(totals, 0, metric.WEEK)
        self.assertEqual(result["success_percent"], 98.4)
        self.assertEqual(result["formats"]["mp4_576p"], {"n": 30, "MB_per_minute": 1.548, "mean_file_kbps": 206.5})
        self.assertEqual(result["formats"]["mp3_192"], {"n": 30, "MB_per_minute": 1.44, "mean_file_kbps": 192.0})

    def test_ignores_probes_old_lines_and_unapproved_fields(self):
        totals = metric.empty()
        for row in [event(event="vidfetch_engine_transfer"), event(event="sonde"), event(url="sensitive"),
                    event(bytes=True), event(media_ms=-1), event(status="completed", bytes=0)]:
            metric.add(totals, row)
        self.assertEqual(totals, metric.empty())

    def test_checkpoints_do_not_duplicate_events_or_publish_an_incomplete_week(self):
        start = 10_000
        end = start + metric.WEEK
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            state = directory / "progress.json"
            save(state, {"start": start, "through": start, "stats": metric.empty()})
            with patch.multiple(metric, DIRECTORY=directory, STATE_FILE=state), patch.object(metric, "journal") as journal:
                journal.side_effect = lambda a, b: [event()] * 30 if a == start else []
                metric.collect(end - 1)
                self.assertEqual(list(directory.glob("week-*.json")), [])
                metric.collect(end)
                result = load(directory / f"week-{start}.json")
                self.assertEqual(result["terminal_transfers"], 30)
                self.assertEqual(result["formats"]["mp4_576p"]["n"], 30)
                metric.collect(end)
                self.assertEqual([call.args for call in journal.call_args_list], [(start, end - 1), (end - 1, end)])
