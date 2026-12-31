import asyncio
import csv
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from app.acquisition.ble_emg import CHAR_UUID, BLESource
from app.acquisition.manager import AcquisitionManager
from app.acquisition.protocol import LineDecoder
from app.acquisition.simulator import Simulator
from app.data.database import Database
from app.data.models import Sample
from app.data.recording import Recorder
from app.data.repositories import Repository


class CoreTests(unittest.TestCase):
    def test_fragmented_notifications(self):
        decoder = LineDecoder()
        self.assertEqual(decoder.feed(b"12"), [])
        result = decoder.feed(b"3\r\n45\ninvalid\n6")
        self.assertEqual([s.channel_1 for s in result], [123, 45])
        self.assertIsNone(result[0].channel_2)
        self.assertEqual(decoder.feed(b"7\n")[0].channel_1, 67)

    def test_protocol_modes(self):
        self.assertEqual(LineDecoder("dual").feed(b"1,2\n")[0].channel_2, 2)
        sample = LineDecoder("timestamped").feed(b".01,2,3\n")[0]
        self.assertEqual(sample.device_time, 0.01)
        decoder = LineDecoder()
        decoder.feed(b"x" * 9000)
        self.assertEqual(len(decoder.buffer), 0)

    def test_storage_and_profile_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Database(directory)
            repo = Repository(db)
            uid = repo.save_user("First")
            other = repo.save_user("Second")
            sid, path = repo.begin_session(uid, "Custom exercise", "notes", {"signal": "ENV"})
            recorder = Recorder(path)
            recorder.accept(Sample(time.perf_counter(), 12, None))
            recorder.accept(Sample(time.perf_counter(), 13, 23, 0.02))
            recorder.stop()
            repo.finish(sid, recorder.count)
            self.assertEqual(recorder.count, 2)
            self.assertIsNone(recorder.error)
            with path.open(newline="") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(rows[0]["channel_2"], "")
            self.assertGreaterEqual(float(rows[1]["elapsed_seconds"]), 0)
            self.assertEqual(len(repo.sessions(uid)), 1)
            self.assertEqual(len(repo.sessions(other)), 0)
            repo.begin_session(uid, "Interrupted", "", {})
            db.connection.close()
            db = Database(directory)
            self.assertEqual(Repository(db).sessions(uid)[0]["state"], "interrupted")
            db.connection.close()

    def test_simulator_worker_shutdown(self):
        manager = AcquisitionManager()
        manager.start(Simulator())
        time.sleep(0.08)
        manager.stop()
        self.assertGreater(len(manager.snapshot()), 2)
        self.assertIsNone(manager.thread)

    def test_delete_session_removes_only_selected_users_recording(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Database(directory)
            self.addCleanup(db.connection.close)
            repo = Repository(db)
            uid = repo.save_user("Test user")
            other = repo.save_user("Other user")
            sid, path = repo.begin_session(uid, "Test", "", {})
            path.write_text("test recording", encoding="utf-8")
            with self.assertRaises(ValueError):
                repo.delete_session(sid, uid)  # Active recordings are protected.
            repo.finish(sid, 1)
            with self.assertRaises(ValueError):
                repo.delete_session(sid, other)
            self.assertTrue(path.exists())
            with (
                patch.object(Path, "unlink", side_effect=PermissionError("File in use")),
                self.assertRaises(PermissionError),
            ):
                repo.delete_session(sid, uid)
            self.assertEqual(len(repo.sessions(uid)), 1)
            repo.delete_session(sid, uid)
            self.assertFalse(path.exists())
            self.assertEqual(repo.sessions(uid), [])
            sid, path = repo.begin_session(uid, "Missing file", "", {})
            repo.finish(sid, 0, "interrupted")
            repo.delete_session(sid, uid)
            self.assertEqual(repo.sessions(uid), [])
            db.connection.close()

    def test_delete_rejects_unexpected_file_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Database(directory)
            repo = Repository(db)
            uid = repo.save_user("Test user")
            sid, _ = repo.begin_session(uid, "Test", "", {})
            repo.finish(sid, 0)
            outside = Path(directory) / "keep.csv"
            outside.write_text("keep", encoding="utf-8")
            db.connection.execute("UPDATE sessions SET file=? WHERE id=?", ("keep.csv", sid))
            db.connection.commit()
            with self.assertRaises(ValueError):
                repo.delete_session(sid, uid)
            self.assertTrue(outside.exists())
            self.assertEqual(len(repo.sessions(uid)), 1)
            db.connection.close()

    def test_ble_uses_tested_notification_path(self):
        class Device:
            name = "HC-05"

        class Scanner:
            @staticmethod
            async def discover(timeout):
                return [Device()]

        class Client:
            def __init__(self, device):
                self.is_connected = True

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                self.is_connected = False

            async def start_notify(self, char, callback):
                self_char.append(char)
                callback(None, b"12")
                callback(None, b"3\n")

        async def exercise():
            samples, statuses = [], []
            task = asyncio.create_task(BLESource().run(samples.append, statuses.append))
            await asyncio.sleep(0.02)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(samples[0].channel_1, 123)
            self.assertIn("BLE: connected", statuses)

        self_char = []
        with (
            patch("app.acquisition.ble_emg.BleakScanner", Scanner),
            patch("app.acquisition.ble_emg.BleakClient", Client),
        ):
            asyncio.run(exercise())
        self.assertEqual(self_char, [CHAR_UUID])

    def test_stop_cancels_pending_ble_search(self):
        scanning = threading.Event()
        cancelled = threading.Event()

        class Scanner:
            @staticmethod
            async def discover(timeout):
                scanning.set()
                try:
                    await asyncio.sleep(60)
                finally:
                    cancelled.set()

        manager = AcquisitionManager()
        with patch("app.acquisition.ble_emg.BleakScanner", Scanner):
            try:
                manager.start(BLESource())
                self.assertTrue(scanning.wait(2))
                manager.request_stop()
                self.assertTrue(cancelled.wait(2))
                manager.thread.join(2)
                self.assertFalse(manager.thread.is_alive())
            finally:
                manager.stop()


if __name__ == "__main__":
    unittest.main()
