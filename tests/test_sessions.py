import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.acquisition.protocol import LineDecoder
from app.data.database import Database
from app.data.recording import Recorder
from app.data.repositories import Repository
from app.data.session_files import FACE_HEADER, FaceSummary, preview
from app.face.metrics import METRICS, Pair, Reading


class SessionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Database(directory.name)
        self.addCleanup(self.db.connection.close)
        self.repo = Repository(self.db)
        self.uid = self.repo.save_user("First")
        self.other = self.repo.save_user("Second")
        self.sid, self.path = self.repo.begin_session(
            self.uid, "My task", "", {"schema": "face-v1"}
        )

    def test_face_roundtrip_with_missing_frame_and_summary(self):
        writer = Recorder(self.path, face=True)
        a, b = ({m.key: Pair(x, y) for m in METRICS} for x, y in [(2, 4), (4, 2)])
        writer.accept(Reading(writer.origin - 0.1, a))
        writer.accept(Reading(writer.origin + 0.1, a))
        writer.accept(Reading(writer.origin + 0.2, None, "No face detected"))
        writer.accept(Reading(writer.origin + 0.3, b))
        writer.stop()
        self.assertIsNone(writer.error)
        self.repo.finish(self.sid, writer.count, summary=writer.summary.result())
        with self.path.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 3)
        self.assertEqual(tuple(rows[0]), FACE_HEADER)
        self.assertEqual(rows[1]["brow_left"], "")
        self.assertEqual(rows[1]["valid"], "0")
        self.assertEqual(rows[0]["nose_left_minus_right"], "-2")
        self.assertEqual(rows[2]["closure_left_minus_right"], "2")
        session = self.repo.sessions(self.uid)[0]
        summary = json.loads(session["metadata"])["summary"]
        self.assertEqual(summary["valid"], 2)
        self.assertEqual(summary["means"]["brow"], {"left": 3, "right": 3, "absolute_gap": 2})
        # Both peaks are four, but they never occurred on the same frame.
        self.assertEqual(summary["maxima"]["brow"], {"left": 4, "right": 4, "absolute_gap": 2})
        self.assertNotIn("My task", self.repo.exercises(self.other))
        self.assertIn("My task", self.repo.exercises(self.uid))
        with self.assertRaises(ValueError):
            self.repo.recording_path(self.sid, self.other)
        self.assertEqual(len(preview(self.path, "brow")[0]), 3)
        self.repo.delete_session(self.sid, self.uid)
        self.assertFalse(self.path.exists())

    def test_empty_and_negative_peaks_do_not_default_to_zero(self):
        summary = FaceSummary()
        summary.update(Reading(0, None, "Missing"))
        self.assertEqual(summary.result()["maxima"], {})
        for i, pair in enumerate((Pair(-3, -8), Pair(-2, -12), Pair(-12, -4))):
            summary.update(Reading(i + 1, {"brow": pair}))
        self.assertEqual(
            summary.result()["maxima"]["brow"], {"left": -2, "right": -4, "absolute_gap": 10}
        )

    def test_writer_close_error_is_reported(self):
        with patch("builtins.open") as fake:
            fake.return_value.__exit__.side_effect = OSError("Disk full")
            recorder = Recorder(Path("test.csv"))
            with self.assertLogs("app.data.recording", level="ERROR"):
                recorder.stop()
            self.assertIn("Disk full", recorder.error)

    def test_preview_keeps_gaps_when_decimating(self):
        self.path.write_text(
            "elapsed_seconds,valid,brow_left,brow_right\n"
            "0,1,1,2\n.1,0,,\n.2,1,2,2\n.3,1,3,3\n.4,1,4,4\n",
            encoding="utf-8",
        )
        times, left, right = preview(self.path, "brow", limit=3)
        self.assertEqual(times, [0, 0.2, 0.4])
        self.assertNotEqual(left[1], left[1])
        self.assertNotEqual(right[1], right[1])
        self.assertEqual(right[-1], 4)


class ProtocolTests(unittest.TestCase):
    def test_decoder_resynchronizes_after_an_oversized_fragment(self):
        decoder = LineDecoder()
        decoder.feed(b"x" * 9000)
        self.assertEqual([s.channel_1 for s in decoder.feed(b"17\n3\n")], [3])

    def test_rejects_nonfinite_and_non_numeric_without_logging_contents(self):
        with self.assertLogs("app.acquisition.protocol", level="WARNING") as logs:
            result = LineDecoder("dual").feed(b"3,nan\ninf,12\nprivate,0\n1,2\n")
        self.assertEqual(len(result), 1)
        self.assertNotIn("private", str(logs.output))
