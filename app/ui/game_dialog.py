"""Shared input setup, live feedback and playback for every practice game."""

import time
from functools import partial

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.games.engine import Round
from app.games.input import Control, normalize
from app.games.registry import GAMES
from app.processing.feedback import MAX_AGE
from app.widgets.game_preview import GamePreview
from app.widgets.game_stage import Stage


def text_label(text="", color="#cbd5e1"):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setStyleSheet(f"color:{color}")
    return label


class GameDialog(QDialog):
    def __init__(
        self,
        controls: list[Control],
        source: str,
        parent=None,
        recording=None,
        *,
        catalog=GAMES,
        camera: GamePreview | None = None,
        unavailable=None,
        simulated=False,
    ):
        super().__init__(parent)
        self.setWindowTitle(f"Practice games — {source}")
        screen = self.screen().availableGeometry()
        width = 1280 if camera else 940
        self.resize(min(width, screen.width() - 40), min(760, screen.height() - 80))
        self.controls = controls
        self.catalog = catalog
        self.recording = recording
        self.camera = camera
        self.unavailable = unavailable
        self.simulated = simulated
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        choices = QHBoxLayout()
        self.games = QComboBox()
        self.games.addItems([s.title for s in catalog])
        self.signal = QComboBox()
        self.signal.addItems([c.label for c in controls])
        # A single physical channel might be assigned to either side.
        now = time.perf_counter()
        first = next((i for i, c in enumerate(controls) if c.current(now) is not None), 0)
        self.signal.setCurrentIndex(first)
        choices.addWidget(QLabel("Game"))
        choices.addWidget(self.games, 1)
        choices.addWidget(QLabel("Control"))
        choices.addWidget(self.signal, 1)
        choices.addWidget(QLabel(source))
        layout.addLayout(choices)

        views = QHBoxLayout()
        views.setSpacing(12)
        if camera:
            views.addWidget(camera, 4)
            camera.recalibrated.connect(self.change_signal)
        scene = QVBoxLayout()
        self.instructions = text_label()
        self.instructions.setMinimumHeight(34)
        scene.addWidget(self.instructions)
        self.stage = Stage()
        scene.addWidget(self.stage, 1)
        self.live = QLabel()
        self.live.setStyleSheet("font-weight:600;color:#e2e8f0")
        scene.addWidget(self.live)
        self.meter = QProgressBar()
        self.meter.setRange(0, 100)
        self.meter.setAccessibleName("Game control from rest to comfortable movement")
        self.meter.setTextVisible(False)
        self.meter.setFixedHeight(8)
        self.meter.setStyleSheet(
            "QProgressBar{border:0;background:#334155;border-radius:4px}"
            "QProgressBar::chunk{background:#38bdf8;border-radius:4px}"
        )
        scene.addWidget(self.meter)
        views.addLayout(scene, 6)
        layout.addLayout(views, 1)

        actions = QHBoxLayout()
        self.toggle = QPushButton("Start game")
        self.toggle.setMinimumSize(125, 44)
        self.toggle.setStyleSheet(
            "QPushButton:enabled{background:#1d4ed8;color:white;border:1px solid #60a5fa;"
            "font-size:15px;font-weight:600} QPushButton:hover:enabled{background:#2563eb}"
        )
        self.toggle.clicked.connect(self.toggle_play)
        actions.addWidget(self.toggle)
        self.feedback = text_label()
        self.feedback.setMinimumHeight(46)
        self.feedback.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        actions.addWidget(self.feedback, 1)
        self.reset = QPushButton("New round")
        self.reset.setToolTip("Reset the score and clock, keeping the current input range.")
        self.reset.clicked.connect(self.new_round)
        actions.addWidget(self.reset)
        close = QPushButton("Exit game")
        close.clicked.connect(self.reject)
        actions.addWidget(close)
        layout.addLayout(actions)

        summary = QHBoxLayout()
        self.adjust = QPushButton("Adjust range")
        self.adjust.setCheckable(True)
        summary.addWidget(self.adjust)
        self.range_label = text_label()
        summary.addWidget(self.range_label, 1)
        self.record_label = text_label("", "#fda4af")
        self.record_label.setWordWrap(False)
        summary.addWidget(self.record_label)
        self.result = QLabel()
        self.result.setStyleSheet("font-weight:600;color:#f8fafc")
        summary.addWidget(self.result)
        layout.addLayout(summary)
        self.setup = self._range_setup()
        self.setup.hide()
        self.adjust.toggled.connect(self.setup.setVisible)
        layout.addWidget(self.setup)
        layout.addWidget(
            text_label(
                "Choose a comfortable range. Stop if movement feels forced or uncomfortable. Scores are for play only.",
                "#9fb1c8",
            )
        )
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        self.games.currentIndexChanged.connect(self.new_round)
        self.signal.currentIndexChanged.connect(self.change_signal)
        self.change_signal()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(33)
        self.finished.connect(self.timer.stop)

    def _range_setup(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(
            text_label(
                "Relax and set 0%. Make an easy movement and set 100%, or type both values. "
                "Lower the 100% value if the line barely moves. These settings affect play only."
            )
        )
        fields = QHBoxLayout()
        self.rest, self.reach = QDoubleSpinBox(), QDoubleSpinBox()
        self.capture = []
        for name, box, title in (
            ("Rest", self.rest, "Set 0% now"),
            ("Comfortable", self.reach, "Set 100% now"),
        ):
            fields.addWidget(QLabel(name))
            box.setAccessibleName(name)
            box.setRange(-1e9, 1e9)
            box.setDecimals(2)
            box.setKeyboardTracking(False)
            fields.addWidget(box, 1)
            button = QPushButton(title)
            button.setToolTip(f"Copy the current reading into {name.lower()}.")
            button.clicked.connect(partial(self.capture_value, box))
            fields.addWidget(button)
            self.capture.append(button)
        defaults = QPushButton("Defaults")
        defaults.setToolTip("Restore the suggested levels for this input.")
        defaults.clicked.connect(self.restore_levels)
        fields.addWidget(defaults)
        layout.addLayout(fields)
        return panel

    @property
    def control(self):
        return self.controls[self.signal.currentIndex()]

    def restore_levels(self):
        self.rest.setValue(self.control.rest)
        self.reach.setValue(self.control.reach)

    def change_signal(self):
        self.restore_levels()
        self.new_round()

    def new_round(self):
        spec = self.catalog[self.games.currentIndex()]
        self.instructions.setText(spec.instructions)
        self.stage.spec = spec
        self.play = self.stage.play = Round(spec.create())
        self.last_good = None
        self.pause_reason = ""
        self.refresh()

    def capture_value(self, box):
        value = self.control.current(time.perf_counter())
        if value is not None and not (self.play.running or self.play.waiting):
            box.setValue(value)
        self.refresh()

    def toggle_play(self):
        if self.play.running or self.play.waiting:
            self.play.pause()
        elif (
            self.control.current(time.perf_counter()) is not None
            and self.reach.value() > self.rest.value()
        ):
            self.adjust.setChecked(False)
            self.play.start()
        self.pause_reason = ""
        self.refresh()

    def _recovery_limit(self):
        """Only the source adapter can permit recovery after a brief interruption."""
        if self.last_good is not None and self.control.allow_recovery():
            return self.last_good + MAX_AGE
        return None

    def _message(self, issue, target):
        play = self.play
        if play.game.finished:
            return "Round complete. Choose New round to play again.", "#86efac"
        if issue:
            state = "Waiting" if play.waiting else "Paused" if play.started else "Setup"
            return f"{state}  ·  {issue}", "#fcd34d"
        cue = (
            "The simulator moves the white line automatically."
            if self.simulated
            else self.control.cue
        )
        if play.running:
            if target and not self.simulated:
                low, high = target
                if play.level > high:
                    cue = "Above the band. Relax toward the green area."
                elif low <= play.level:
                    cue = (
                        "In the band. Stay here until the target changes."
                        if low
                        else "At rest. Wait for the next target."
                    )
            return f"Playing  ·  {cue}", "#86efac"
        if play.started:
            why = f"{self.pause_reason} " if self.pause_reason else ""
            return f"Paused  ·  {why}Click Resume to continue.", "#fcd34d"
        return f"Ready  ·  {cue} Check the white line, then click Start game.", "#7dd3fc"

    def refresh(self):
        now = time.perf_counter()
        sample = self.control.sample(now)
        value = sample.value if sample else None
        level = None
        issue = ""
        if value is None:
            issue = (
                self.unavailable(self.signal.currentIndex())
                if self.unavailable
                else "No fresh input. Check tracking or the chosen channel."
            )
        elif self.reach.value() <= self.rest.value():
            issue = "Open Adjust range. Set the 100% value above the 0% value."
        else:
            level = normalize(value, self.rest.value(), self.reach.value())
        play = self.play
        was_active = play.running or play.waiting
        was_waiting = play.waiting
        play.tick(now, level, recover_by=self._recovery_limit() if sample is None else None)
        if sample:
            self.last_good = sample.timestamp
        active = play.running or play.waiting
        if was_active and not active and not play.game.finished:
            self.pause_reason = (
                "Signal restored." if issue or was_waiting else "Timing interrupted."
            )
        if self.camera:
            self.camera.refresh(self.control, active)
        for widget in (self.signal, self.games, self.adjust, self.setup):
            widget.setEnabled(not active)
        for button in self.capture:
            button.setEnabled(not active and value is not None)
        self.toggle.setEnabled(active or (not play.game.finished and level is not None))
        self.toggle.setText(
            "Pause"
            if active
            else "Resume"
            if play.started and not play.game.finished
            else "Start game"
        )
        self.reset.setEnabled(play.started)
        target = self.stage.spec.target(play.game) if not play.game.finished else None
        message, color = self._message(issue, target)
        self.feedback.setText(message)
        if self.feedback.property("color") != color:
            self.feedback.setStyleSheet(f"font-size:14px;font-weight:600;color:{color}")
            self.feedback.setProperty("color", color)
        self.result.setText(f"Score {play.game.score}    ·    {play.elapsed:.1f} s")
        self.record_label.setText(
            "Recording continues on exit" if self.recording and self.recording() else ""
        )
        self.stage.level = play.level if play.running else level
        self.stage.update()
        self.meter.setValue(round(self.stage.level * 100) if self.stage.level is not None else 0)
        unit = self.control.unit
        raw = f"{value:.2f} {unit}" if value is not None else "—"
        percent = f"{self.stage.level:.0%}" if self.stage.level is not None else "—"
        goal = f"    ·    Aim for {target[0]:.0%} to {target[1]:.0%}" if target else ""
        self.live.setText(
            f"Reading {raw}    ·    Game level {percent}{goal}"
            if value is not None
            else "Waiting for input. The white line will show your game level."
        )
        self.range_label.setText(
            f"Rest = 0% ({self.rest.value():g})    ·    Comfortable movement = 100% ({self.reach.value():g} {unit})"
        )
