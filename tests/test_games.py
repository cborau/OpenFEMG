import math
import unittest

from app.face.metrics import Pair, Reading
from app.games.engine import Round
from app.games.garden import Garden
from app.games.glider import Glider
from app.games.input import Control, Level, emg_controls, face_controls, normalize
from app.games.registry import GAMES
from examples.lantern import Lantern


class ControlsTests(unittest.TestCase):
    def test_brief_face_interruption_freezes_time_then_restarts_clock(self):
        play = Round(Glider())
        play.start()
        play.tick(1.0, 0)
        play.tick(1.1, 1)
        before = play.elapsed, play.game.phase, play.game.height
        play.tick(1.2, None, recover_by=1.6)
        self.assertTrue(play.waiting)
        self.assertFalse(play.running)
        play.tick(1.4, None, recover_by=1.6)
        play.tick(1.5, 0)
        self.assertTrue(play.running)
        self.assertEqual((play.elapsed, play.game.phase, play.game.height), before)
        play.tick(1.55, 0)
        self.assertAlmostEqual(play.elapsed, 0.15)

    def test_dropouts_do_not_extend_or_override_an_explicit_pause(self):
        for reason in ("timeout", "ambiguous", "manual"):
            play = Round(Garden())
            play.start()
            play.tick(1, 0.4)
            play.tick(1.05, None, recover_by=1.5)
            if reason == "manual":
                play.pause()
            elif reason == "ambiguous":
                play.tick(1.1, None)
            else:
                play.tick(1.2, None, recover_by=2)
            play.tick(1.6 if reason == "timeout" else 1.3, 0.4)
            self.assertFalse(play.running)
            self.assertFalse(play.waiting)
            self.assertEqual(play.game.progress, 0)
            self.assertEqual(play.elapsed, 0)

    def test_target_matches_glider_scoring_and_control_sides(self):
        glider = Glider()
        for i, center in enumerate(glider.targets):
            glider.index = i
            lower, upper = glider.band()
            self.assertAlmostEqual(lower, center - glider.tolerance)
            self.assertAlmostEqual(upper, center + glider.tolerance)
        glider.index = len(glider.targets)
        self.assertIsNone(glider.band())
        controls = face_controls(lambda: None)
        self.assertEqual([x.side for x in controls[:3]], [None, "left", "right"])
        self.assertEqual({x.metric for x in controls}, {"brow", "nose", "smile", "spread"})

    def test_lantern_uses_elapsed_time_and_reaches_completion(self):
        game = Lantern()
        for _ in range(330):
            low, high = game.band()
            game.step(0.05, (low + high) / 2)
        self.assertTrue(game.finished)
        self.assertEqual(game.score, 16)

    def test_range_and_clamping(self):
        self.assertEqual([normalize(v, 10, 20) for v in (0, 10, 15, 20, 30)], [0, 0, 0.5, 1, 1])
        for bad in (9, 10, math.inf, math.nan):
            with self.assertRaises(ValueError):
                normalize(12, 10, bad)

    def test_stale_invalid_and_missing_inputs(self):
        for sample in (None, Level(2, 1.49), Level(math.nan, 2), Level(2, 3)):
            self.assertIsNone(Control("test", "", 0, 1, lambda item=sample: item).current(2))
        self.assertIsNone(face_controls(lambda: Reading(0, None, "No face"))[0].current(0))

    def test_both_sources_drive_every_game(self):
        readings = {"brow": Pair(2, 4)}
        face = face_controls(lambda: Reading(10, readings))
        self.assertEqual([c.current(10) for c in face[:3]], [3, 2, 4])
        self.assertFalse(any("Lid" in c.label for c in face))
        emg = emg_controls(lambda side: Level(300, 10) if side == 0 else None, [(0, 1000)] * 2)
        self.assertIsNone(emg[1].current(10))
        for spec in GAMES:
            for control in (emg[0], face[0]):
                game = spec.create()
                self.assertIsNot(game, spec.create())
                play = Round(game)
                play.start()
                for t in (10, 10.05, 10.1):
                    play.tick(t, normalize(control.current(t), control.rest, control.reach))
                self.assertAlmostEqual(play.level, 0.6)
                self.assertAlmostEqual(play.elapsed, 0.1)
                play.tick(11, None)
                self.assertFalse(play.running)
                play.start()
                play.tick(12, 0.6)
                play.tick(13, 0.6)
                self.assertFalse(play.running)
                self.assertAlmostEqual(play.elapsed, 0.1)

    def test_flight_obeys_signal_and_ends(self):
        game = Glider()
        game.step(0.05, 1)
        self.assertGreater(game.height, 0.08)
        for _ in range(600):
            if game.finished:
                break
            game.step(0.05, game.targets[game.index])
        self.assertTrue(game.finished)
        self.assertEqual(game.score, 6)
        game.step(0.1, 0)
        self.assertEqual(game.score, 6)

    def test_garden_requires_release_and_never_rewards_overactivation(self):
        game = Garden()
        for _ in range(100):
            game.step(0.05, 1)
        self.assertEqual(game.progress, 0)
        for _ in range(4):
            for _ in range(30):
                game.step(0.05, 0.5)
            self.assertTrue(game.releasing)
            for _ in range(20):
                game.step(0.05, 0)
        self.assertTrue(game.finished)
        self.assertEqual(game.score, 4)
