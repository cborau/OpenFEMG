import argparse
import logging
import sys
from logging.handlers import RotatingFileHandler
from PySide6.QtWidgets import QApplication,QDialog
from app.data.database import Database
from app.data.repositories import Repository
from app.ui.user_dialog import UserDialog
from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme

def main():
    parser = argparse.ArgumentParser(description="OpenFEMG desktop")
    parser.add_argument("--source",choices=["simulator","ble"],default="simulator")
    parser.add_argument("--no-camera",action="store_true")
    parser.add_argument("--data-dir")
    parser.add_argument("--smoke",action="store_true",help="Temporary profile and short GUI smoke run")
    args = parser.parse_args()
    db = Database(args.data_dir)
    handler = RotatingFileHandler(db.root / "openfemg.log",maxBytes=2_000_000,backupCount=3,encoding="utf-8")
    logging.basicConfig(level=logging.INFO,handlers=[handler,logging.StreamHandler()],format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app = QApplication(sys.argv[:1])
    apply_theme(app)
    repo = Repository(db)
    if args.smoke:
        uid = repo.save_user("Smoke test")
        user = {"id":uid,"name":"Smoke test"}
    else:
        dialog = UserDialog(repo)
        if dialog.exec() != QDialog.Accepted:
            db.connection.close()
            return 0
        user = dialog.user
    window = MainWindow(repo,user,args.source,not args.no_camera)
    window.show()
    if args.smoke:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(200,window.start_recording)
        QTimer.singleShot(1200,window.stop_recording)
        QTimer.singleShot(1500,window.close)
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
