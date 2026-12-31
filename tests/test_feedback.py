import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from app.processing.feedback import PeakHold, recent_average
from app.widgets.emg_plot import EMGPanel


class FeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_peak_reset_does_not_reuse_setup_spike(self):
        peak = PeakHold()
        peak.reset(since=0)
        self.assertEqual(peak.update([1, 2], [900, 10]), 900)
        peak.reset(since=2)
        self.assertEqual(peak.update([1, 2, 3], [900, 10, 30]), 30)
        self.assertEqual(peak.update([4], [20]), 30)

    def test_average_is_latest_samples_and_handles_absent_channel(self):
        self.assertEqual(recent_average([900, 10, 20], 2), 15)
        self.assertEqual(recent_average([900, 10, 20], 1), 20)
        self.assertEqual(recent_average([10, 20], 100), 15)
        self.assertEqual(recent_average([900, 10, 20], 3, [-3, -0.02, 0]), 15)
        self.assertIsNone(recent_average([10, float("nan")], 2))
        self.assertIsNone(recent_average([], 10))

    def test_fixed_independent_limits_and_full_resolution_peak(self):
        left, right = EMGPanel("Left", "#38bdf8"), EMGPanel("Right", "#fb923c")
        left.peak.reset(since=0)
        left.y_max.setValue(500)
        left.average_count.setValue(2)
        values = [10.0] * 4001
        values[1] = 1500.0  # A point omitted from the curve must still count toward the peak.
        values[-1] = 30.0
        timestamps = list(range(1, 4002))
        left.update_data([t / 1000 - 5 for t in timestamps], values, timestamps)
        self.assertEqual(left.peak.value, 1500)
        self.assertEqual(left.bar.value, 20)
        self.assertEqual(left.plot.viewRange()[1], [0, 500])
        self.assertEqual(right.plot.viewRange()[1], [0, 1023])
        self.assertLessEqual(len(left.curve.getData()[0]), 2000)
        left.y_min.setValue(600)  # Retain the last valid scale on invalid input.
        self.assertEqual(left.plot.viewRange()[1], [0, 500])
        with patch("app.processing.feedback.time.perf_counter", return_value=4002):
            left.reset_button.click()
        left.update_data([-1, 0], [1500, 40], [1, 4003])
        self.assertEqual(left.peak.value, 40)
        left.close()
        right.close()


if __name__ == "__main__":
    unittest.main()
