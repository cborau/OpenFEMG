"""Non-blocking RGB capture. Frames are immutable once published."""

import logging
import threading
import time


class CameraManager:
    def __init__(self):
        self.latest = None
        self.error = ""
        self._stop = threading.Event()
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            if self._stop.is_set():
                self.error = "Waiting for camera to close"
                return False
            return True
        self._stop.clear()
        self.error = "Opening camera…"
        self.thread = threading.Thread(target=self._capture, name="Camera", daemon=True)
        self.thread.start()
        return True

    def _capture(self):
        cap = None
        try:
            import cv2

            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                self.error = "Camera unavailable. Check permissions and other camera apps."
                return
            self.error = ""
            while not self._stop.is_set():
                ok, frame = cap.read()
                timestamp = time.perf_counter()
                if not ok:
                    self.error = "Camera read failed"
                    break
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                if self._stop.is_set():
                    break
                self.latest = (timestamp, rgb)
                self._stop.wait(0.01)
        except Exception:
            logging.getLogger(__name__).exception("Camera capture failed")
            self.error = "Camera error (see log)"
        finally:
            self.latest = None
            if cap is not None:
                cap.release()

    def stop(self):
        # A camera driver may block in read(). Never join it on the GUI thread.
        self._stop.set()
        self.latest = None
