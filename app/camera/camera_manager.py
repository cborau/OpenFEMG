import threading
import time
import logging

class CameraManager:
    def __init__(self):
        self.frame = None
        self.error = ""
        self.stop_event = threading.Event()
        self.thread = None
    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.error = "Opening camera…"
        self.thread = threading.Thread(target=self._capture, daemon=True)
        self.thread.start()
    def _capture(self):
        import cv2
        cap = cv2.VideoCapture(0)
        try:
            if not cap.isOpened():
                self.error = "Camera unavailable"
                return
            self.error = ""
            while not self.stop_event.is_set():
                ok, frame = cap.read()
                if not ok:
                    self.error = "Camera read failed"
                    break
                self.frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                time.sleep(.01)
        except Exception:
            logging.exception("Camera capture failed")
            self.error = "Camera error (see log)"
        finally:
            cap.release()
            self.frame = None
    def stop(self):
        self.stop_event.set()
        self.frame = None
