# Architecture and data guide

Run modules from the project root. [app/main.py](../app/main.py) parses options, locks the data directory, configures logging and selects the profile. [MainWindow](../app/ui/main_window.py) coordinates the active mode, preview and recording. Qt objects stay on the main thread.

```text
EMG mode
    BLE → line decoder ─┐
    simulator ──────────┴→ AcquisitionManager → rolling buffer → EMGSide → game control
                                          └→ optional sample writer

Face mode
    CameraManager → latest RGB frame → FaceWorker → Tracker → FacePanel → game control
                           │               │           └→ optional reading writer
                           │               └→ measured frame and overlay points
                           └→ Preview → main and game camera views

Both modes
    Control → normalized level → Round → game rules → stage painter
    Repository ↔ SQLite metadata       Recorder → one CSV per session
```

EMG can display the camera preview without starting inference. Face mode cancels an active EMG source before enabling recording or games. It does not create placeholder EMG samples. The main window polls for Bluetooth cancellation so that switching mode does not wait for scan completion on the Qt event loop.

## Where to make changes

| Goal | Start in | Contract |
| --- | --- | --- |
| Add a sensor transport | [acquisition/base.py](../app/acquisition/base.py) and [manager.py](../app/acquisition/manager.py) | Implement asynchronous `run(emit, status)`. Emit immutable [Sample](../app/data/models.py) values, propagate cancellation and release the device on exit. |
| Change packet decoding | [acquisition/protocol.py](../app/acquisition/protocol.py) | Feed bytes and return zero or more samples. Use one fresh decoder per connection. |
| Change display processing | [processing/filters.py](../app/processing/filters.py), [feedback.py](../app/processing/feedback.py) | Keep original samples immutable. Define units and whether peaks, averages and games use the result. |
| Add a face measure | [face/metrics.py](../app/face/metrics.py) | Add the metric, landmarks, two side values and the rest transform together. Check the geometry order, validation, units, CSV version and fixtures. |
| Change calibration or quality | [face/tracking.py](../app/face/tracking.py) | Reject bad observations explicitly. Do not treat missing movement as zero. |
| Add a game | [games/registry.py](../app/games/registry.py) | Register a fresh state factory and renderer. Follow the [worked guide](games.md#add-a-game). |
| Update session formats | [data/session_files.py](../app/data/session_files.py), [recording.py](../app/data/recording.py), [repositories.py](../app/data/repositories.py) | Preserve reading and export of existing sessions. Version incompatible schemas and test real file round trips with synthetic data. |
| Change the desktop | [ui/](../app/ui/) and [widgets/](../app/widgets/) | Keep acquisition and game rules independent of Qt. Use offscreen integration tests for mode and recording transitions. |

## EMG path

The source owns an asyncio loop in a worker thread. BLE discovery runs in five-second attempts with a three-second retry delay. The name filter is a case-sensitive substring. Multiple matches are rejected. The **Stop search** / **Disconnect** button cancels discovery or notifications. An unexpected disconnect causes a fresh scan. BLE discovery and GATT errors are logged locally. [Hardware requirements](hardware.md#buy-by-radio-specification)

| App format | Example line | Meaning |
| --- | --- | --- |
| 1 sensor | `512` | Integer in channel 1, missing channel 2 |
| 2 sensors | `512,430` | Channel 1 then channel 2 |
| 2 sensors + time | `1.250,512,430` | Device time in **seconds**, then both channels |

The decoder buffers fragmented lines and handles multiple newline-terminated lines per notification. It skips malformed and non-finite fields, bounds unterminated input at 8,192 bytes and resynchronizes at the next newline. Blank lines are ignored. Notification arrival is not an acquisition clock. Multiple samples can arrive with almost identical host timestamps and a device clock can restart after reconnect.

The [simulator](../app/acquisition/simulator.py) generates two noisy pulses with a nominal 10 ms sleep. Its actual frequency depends on scheduling. The message format selector is disabled because the simulator emits samples directly. The [reference firmware](../firmware/OpenFEMG/OpenFEMG.ino) targets 50 Hz ENV and supplies no device clock.

### Display controls

- The GUI refreshes every 40 ms and uses up to ten seconds of a 25,000-sample buffer. Each plotted line has at most 2,000 points. Curves may omit a short peak.
- Channel 1 or 2 can be assigned independently to each side. **Disabled** hides that assignment. The recorder still receives both original channels. Role and location are metadata.
- Each side applies `(source − baseline) × scale` for display. **Y / bar limits** default to 0–1023. Invalid limits keep the last valid range. Values outside it are visually clipped. The scale represents display units, never calibrated muscle strength.
- **Bar average** uses the latest N available samples, with 10 by default and 1 for no averaging. The bar value is also the EMG game input. The plot and saved samples remain unsmoothed.
- The red **Peak** marker holds the highest finite, unaveraged display sample since reset. Reset excludes earlier spikes still visible on the curve. Starting a recording, reconnecting, changing profile or changing the channel or transform resets the marker. Peak is transient.
- Display limits and averaging can be adjusted while recording. Metadata captures their initial values. No digital filtering, RMS or contraction calibration is applied to saved EMG.

## Face path

[CameraManager](../app/camera/camera_manager.py) opens camera 0 using OpenCV and publishes the latest timestamped RGB frame. A driver may block in an open or read. Stop requests are honored when the call returns. The preview mirrors only the copy it displays.

The [detector](../app/face/detector.py) loads MediaPipe on demand in its own thread. The UI hands off at most one new frame per refresh. The worker replaces pending work under a condition variable. It retains one completed observation and, if there are marker coordinates, its matching RGB frame. Only the required pixel coordinates leave the detector. The complete landmark mesh is discarded. The [tracker](../app/face/tracking.py) consumes each timestamp at most once, computes a neutral reference from numeric geometry and marks stale or rejected observations unavailable. No interpolation is used. See [formulas, landmark IDs and limitations](face-tracking.md#computation-and-quality-controls).

[Preview](../app/widgets/camera_widget.py) shares a single image between the main window and the game. With markers enabled, the UI requests the exact source image by observation identity. A newer result cannot put old landmarks on a different frame. A missing match, rejected pose or hidden overlay falls back to the raw preview without markers. [The overlay](../app/widgets/face_overlay.py) projects the selected metric into the letterboxed and optionally mirrored image. Both views keep their own measurement focus. Camera settings are shared. A game never creates another capture or inference worker.

The face panel updates independent left and right maxima from each new valid reading. Its reset cutoff excludes earlier frames still in flight. A separate [recording summary](../app/data/session_files.py) processes every written face row and ignores live resets. Neither the chart, smoothing in the game nor the marker toggle changes the recorded values.

## Session files

Only one desktop process should use a data directory at a time. A Qt lock file protects the startup recovery step. Stop the app before copying a backup. Keep the whole directory together.

| Path under the data directory | Contents |
| --- | --- |
| `openfemg.sqlite3` | Users, display settings, exercise labels and session rows including notes, timestamps, state, sample count, relative file path and JSON metadata |
| `recordings/<UUID>.csv` | One EMG or face time series, UTF-8 with a header. Export copies this file without attaching names or notes. |
| `openfemg.log` | Rotating log, approximately 2 MB plus up to three prior files |
| `openfemg.lock` | Desktop data-directory lock while open |

SQLite session times use UTC. Both CSV schemas start with `elapsed_seconds` relative to the recording's monotonic origin, and `host_monotonic_seconds` from `time.perf_counter()`. A monotonic time is meaningful within the same clock domain. It is not a UTC date. The app does not synchronize independent devices.

**EMG CSV** adds `device_seconds`, `channel_1` and `channel_2`. Empty fields denote absent data. These are source channels in acquisition order. Use the assignment snapshot in **Notes and settings** to map them to sides. Profiles and side labels are not included in the exported CSV.

**Face CSV**, identified by `schema = face-v1` in SQLite, adds `valid` (1 or 0) and `reason`. Each of `brow`, `closure`, `nose`, `smile` and `spread` has three columns suffixed `_left`, `_right` and `_left_minus_right`. A rejected observation has empty numeric fields. A stalled camera leaves time gaps. Timestamps refer to capture on the host. SQLite metadata holds the reference measurements, orientation, model digest, units and summary. Calibration is fixed for the duration of a recording.

**Summary metadata.** The stored row count includes rejected observations. Only valid frames contribute to `summary.valid`, `summary.means` and `summary.maxima`. Both aggregations use the five metric keys and the fields `left`, `right` and `absolute_gap`. The two sides use signed values. The absolute gap is computed from each simultaneous pair before aggregation. Older summaries can omit `maxima`. Export preserves the original CSV schema and all rows, so peaks can also be recomputed by filtering on `valid = 1`.

### Lifecycle and failure handling

1. **Start recording** inserts a `recording` row and opens a new UUID-based CSV. Preview samples captured before the start are excluded.
2. The acquisition callback adds EMG samples to a bounded 100,000-item queue independently of rendering. Face mode enqueues the new results consumed by the UI. The writer flushes every 100 rows and on close. Games never consume from this queue.
3. **Stop** detaches the producer, drains the writer and updates SQLite. An overflow or writer failure marks the session `error`. A crash can leave a partial CSV. The next launch in that directory marks unfinished rows `interrupted`. Filesystem writes and SQLite commits are separate.
4. Review uses a bounded preview of at most 10,000 rows per trace. CSV export preserves the original rows. Profile and path checks apply to review, export and deletion. Choose an export destination outside the application data directory.
5. Deletion removes the selected session row and its local CSV after confirmation. It does not remove a profile, prior exports or backups. It is not secure disk erasure.

## Third-party software

The [MIT license](../LICENSE) covers this project's original code. Dependency wheels, the Arduino core and model remain separate. For packaging, check terms for the actual versions and binaries you distribute, including [Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html), [pyqtgraph](https://github.com/pyqtgraph/pyqtgraph), [NumPy](https://numpy.org/doc/stable/license.html), [Bleak](https://github.com/hbldh/bleak), [OpenCV wheels](https://github.com/opencv/opencv-python), [MediaPipe](https://github.com/google-ai-edge/mediapipe), the [Face Landmarker bundle](https://huggingface.co/litert-community/MediaPipe-FaceLandmarker) and [Arduino AVR Boards](https://github.com/arduino/ArduinoCore-avr). No model, sample portrait, dependency wheel or compiled firmware is included in the source tree.
