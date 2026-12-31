"""OpenFEMG desktop entry point."""

import argparse
import logging
import sys
import tempfile
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from app.acquisition.ble_emg import DEVICE_NAME
from app.data.database import Database, default_root
from app.data.repositories import Repository
from app.face.model import DEFAULT_MODEL
from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme
from app.ui.user_dialog import UserDialog


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="OpenFEMG desktop")
    parser.add_argument("--source", choices=["simulator", "ble", "face"], default="simulator")
    parser.add_argument(
        "--no-camera", action="store_true", help="Leave the camera off until enabled"
    )
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument(
        "--ble-name", default=DEVICE_NAME, help="Substring of the advertised BLE name"
    )
    parser.add_argument(
        "--face-model", type=Path, default=DEFAULT_MODEL, help="Verified Face Landmarker v1 bundle"
    )
    parser.add_argument(
        "--smoke", action="store_true", help="Short simulator recording with camera off"
    )
    args = parser.parse_args(argv)
    if not args.ble_name.strip():
        parser.error("--ble-name cannot be empty")
    if args.smoke:
        args.source, args.no_camera = "simulator", True
    return args


def run(args, root):
    app = QApplication(sys.argv[:1])
    apply_theme(app)
    root.mkdir(parents=True, exist_ok=True)
    # Recovery marks unfinished sessions interrupted, so exclude other live writers.
    lock = QLockFile(str(root / "openfemg.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.warning(
            None,
            "Storage unavailable",
            "Close any other instance using this data directory or choose another --data-dir.",
        )
        return 1
    handler = RotatingFileHandler(
        root / "openfemg.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    logging.basicConfig(
        level=logging.INFO,
        handlers=[handler, logging.StreamHandler()],
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    db = Database(root)
    repo = Repository(db)
    try:
        if args.smoke:
            uid = repo.save_user("Smoke test")
            user = {"id": uid, "name": "Smoke test"}
        else:
            dialog = UserDialog(repo)
            if dialog.exec() != QDialog.Accepted:
                return 0
            user = dialog.user
        window = MainWindow(
            repo, user, args.source, not args.no_camera, args.ble_name, args.face_model
        )
        window.show()
        passed = False
        if args.smoke:

            def finish_smoke():
                nonlocal passed
                window.stop_recording()
                rows = repo.sessions(user["id"])
                passed = (
                    len(rows) == 1
                    and rows[0]["state"] == "saved"
                    and rows[0]["samples"] > 0
                    and repo.recording_path(rows[0]["id"], user["id"]).is_file()
                )

            QTimer.singleShot(200, window.start_recording)
            QTimer.singleShot(1200, finish_smoke)
            QTimer.singleShot(1500, window.close)
        status = app.exec()
        if args.smoke and not passed:
            logging.getLogger(__name__).error("Simulator smoke check did not save any data")
            return 1
        return status
    finally:
        db.connection.close()
        handler.close()
        lock.unlock()


def main():
    args = parse_args()
    if args.smoke and args.data_dir is None:
        with tempfile.TemporaryDirectory() as directory:
            return run(args, Path(directory))
    return run(args, args.data_dir or default_root())


if __name__ == "__main__":
    raise SystemExit(main())
