# Practice games

All built-in games work with **Face tracking**, **EMG · BLE** and **EMG · simulator**. Select the input before each round. The games supply visual feedback and a play score. They do not prescribe exercise intensity, duration or repetitions. Use only a movement and range appropriate for you, agreed with your clinician. Stop if a movement feels forced, tiring or uncomfortable.

## Play a round

1. Select the mode and open **Games**. For a hardware-free demonstration, run `python -m app.main --source simulator --no-camera`, choose **Left EMG** and click **Start game**.
2. In face mode, turn on **Camera** and choose **Capture rest** if you have no reference. Relax with eyes comfortably open for at least 1.5 seconds. The left pane shows the same feed as the main window. **Mirror** and **Tracking markers** affect only the preview. In EMG mode a camera enabled on the main screen gives an optional mirror view. The sensors alone control play.
3. Choose a **Game** and **Control**. For example, choose **Sky Glider** and **Brow lift · average**. Try a gentle brow lift and relax. The white mark should move even before the round starts. The aircraft starts moving only after **Start game**. No recording is necessary.
4. Follow the green target and the instruction under the scene. **Pause** freezes the clock and unlocks the settings. **Resume** continues. **New round** clears the clock and score. **Exit game** or Escape returns to the main screen.
5. Switching game or control creates a new round. Switching control or recapturing face rest also restores the suggested range. The exercise name on the main screen labels recordings and does not select the control.

### Reading the display

| Display | Meaning |
| --- | --- |
| Reading | Current input in its original units. For face movements this is change from the [resting geometry](face-tracking.md#reading-the-camera-markers). EMG uses the assigned side's transformed and averaged display value. |
| Game level | Reading mapped from the chosen rest (0%) to a comfortable movement (100%). The white mark and blue bar show this level. During play it is smoothed. |
| Aim for | The current green target in **game** percent. A reading of 2.5% eye span with a range of 0 to 5 maps to a 50% game level. |
| Score and time | Successful rings or completed flowers and seconds of active play. A paused or missing input cannot add points. |

### Adjusting the range

The defaults let you try the game immediately after setup. If the line barely moves, pause and choose **Adjust range**. Relax and click **Set 0% now**. Make a comfortable, repeatable movement and click **Set 100% now**. You can also type the readings or restore **Defaults**. The second value must be higher. Lower it if needed instead of forcing a stronger movement. The two settings change game sensitivity only. **Capture rest** sets the reference for all face measurements and is locked during recording.

### If nothing moves

| What you see | Next step |
| --- | --- |
| Setup or a disabled Start game | Follow the source message beside the button. In face mode centre one face, choose Capture rest and wait for Ready. If the camera is off, enable it in the left pane. |
| Ready, with a moving white line | Press **Start game**. The preview by itself does not play a round. |
| No face detected or a pose warning | Face the camera and return to your original position. A brief single-face tracking loss freezes the clock and can recover automatically within 0.5 s of the last good frame. After a longer gap, an ambiguous scene or a disconnection, check the input and click **Resume**. Pause first to recapture rest. |
| Missing EMG channel | Check the side assignments on the main screen. With one sensor, use the side assigned to channel 1. Check the BLE connection and packet format. |
| Level stays near 0% or 100% | Check the chosen side, inspect the reading and adjust the range. If the reading itself stays flat, inspect the live source before changing sensitivity. |
| Garden stalls | Keep the white line **inside** the target. An input above the band slows progress. When the band moves down, return to rest. |

Face inputs include brow lift, corner lift, corner spread and experimental nasal widening. Each can use the average of both sides or one side. The average can hide a weaker side. Lid narrowing is measured in tracking mode but excluded from these visually guided games. EMG uses the current display transform and bar average. Use the smoothed envelope rather than an oscillating raw waveform.

**Recording is separate.** A game never starts a recording. To review a signal from a round, select the correct exercise and start recording in the main window first. The game indicates when recording is active. Pausing, restarting or exiting a game does not end the recording. Exit the game and choose **Stop recording / save session**. The session contains the usual source data. Scores, level settings and game events are transient.

## Sky Glider

![Paper plane approaching a gold ring at the same height](images/sky-glider.png)

Raise the selected input to lift the paper plane and relax to glide down. A dashed horizontal line marks the next ring's centre. The green band mirrors the ring opening. Allow time for the plane to catch up with the white line. Each pass scores one point if the plane's centre is inside the opening when the ring arrives. Six rings move past in 24 seconds of active play. Missing a ring does not end the round. Excess input gives no extra altitude.

## Quiet Garden

![Two open flowers and a third growing while the white marker is inside the target band](images/quiet-garden.png)

Keep the white marker inside the green band to grow a flower. The band then moves down. Return to rest to complete the flower. The progress bar fills in the target range and fades gradually outside it. Each round has four flowers. The timing and thresholds are game parameters. Exit at any time.

## Add a game

A new game needs a state object, a painter and one entry in the registry. Input acquisition, calibration, timing, missing-signal handling, level controls and reset are shared. The [Lantern example](../examples/lantern.py) implements a moving target and is exercised by the automated tests without appearing in the default menu.

### 1. Run the example in the menu

In [registry.py](../app/games/registry.py), add the import with the other imports and the following entry inside the `GAMES` tuple.

```python
from examples.lantern import Lantern, draw_lantern
```

```python
GameSpec(
    title="Lantern",
    instructions="Keep the light inside the gently moving band.",
    create=Lantern,
    paint=draw_lantern,
    target=Lantern.band,
),
```

Restart the simulator, open **Games** and choose **Lantern**. Its score counts whole seconds spent on target. Switch to **Face tracking**, capture rest and repeat. No new control wiring is required. Remove the entry and import to return to the default menu. For a permanent built-in, place the implementation under `app/games/` and use a relative import.

### 2. Define state and rules

Implement the [Game protocol](../app/games/engine.py). The factory must return a fresh instance each time. Use fields or read-only properties for `score: int` and `finished: bool`. The only required method is `step(dt: float, level: float) -> None`.

- `dt` is elapsed active time in seconds. Use it for movement, hold timers and scoring. Do not count rendered frames. Split large steps if a game needs precise collision detection.
- `level` is a unitless control in [0, 1]. Zero corresponds to the chosen rest and one to the comfortable level. The shared input layer clips values outside that interval. Let the player relax and avoid rewarding excessive movement.
- `Round.tick` never advances the game while paused or missing input. The first valid tick after starting or recovering establishes the clock. The dialog can pass a fixed `recover_by` deadline for a brief face-tracking interruption. This never extends on repeated missed frames. Manual pause cancels automatic recovery. A clock gap above 0.5 seconds pauses the round. Active updates apply exponential smoothing with a 0.12 s time constant.
- Keep state deterministic, with an explicit end condition. Never read hardware, run your own timer, open files or query a profile in `step`. If a game needs randomness, give its state an injectable seed for tests.

The [Glider](../app/games/glider.py) and [Garden](../app/games/garden.py) rules have no UI imports. For larger games, keep state and painting in separate files.

### 3. Paint the scene

Implement `paint(painter, game)` with Qt's `QPainter`. The [stage](../app/widgets/game_stage.py) scales and clips an **800 × 400** coordinate system without stretching it. Draw the background, then the scene. The shared meter uses the leftmost 50 units. A level maps to `y = 340 − 280 × level`. Use the same mapping for a target aligned with that meter. See [the built-in painters](../app/games/art.py).

An optional `target(game)` returns `(low, high)` with `0 ≤ low ≤ high ≤ 1` to highlight a band, or `None` for no band. Use the same function for scoring and drawing when possible. Keep painting free of state changes. Qt can repaint a paused or completed scene. Leave the round's buttons, score and input settings to the shared dialog. Use legible text or shape cues alongside colour.

### 4. Check behavior

```console
python -m unittest discover -s tests -p test_games.py -v
python -m unittest discover -s tests -p test_desktop.py -v
```

Add tests for your idle state, boundary values, scoring once per event, completion, restart and pause/resume. Include a deterministic input trace expressed in seconds. [Game tests](../tests/test_games.py) run every registered game through both adapters. [Desktop tests](../tests/test_desktop.py) exercise the dialog offscreen and show how to inject a temporary `catalog=(spec,)`. Verify that a missing face, a disabled side and stale samples pause play without awarding points.

### 5. Add an input only if needed

The [input adapter](../app/games/input.py) returns `Control` objects. Each has a label, unit, suggested rest and reach, and a callable returning `Level(value, timestamp)` or `None`. Optional fields supply a short movement cue and the metric and side to highlight on the camera. Use the **source observation's monotonic timestamp**, never the time a stale value is read. The adapter rejects non-finite, future and stale observations. Its mapping is `clamp((value − rest) / (reach − rest), 0, 1)`.

Extend `face_controls` or `emg_controls` once to make a new scalar signal available to every game. Decide what missing input means before combining sides. Document units and test side order. A game requiring two independent simultaneous controls would need a new protocol and dialog support. Do not reach into camera or BLE internals from a game.

Only register reviewed local code. OpenFEMG does not discover or execute external plugins at runtime. Use original or appropriately licensed assets and record their provenance.
