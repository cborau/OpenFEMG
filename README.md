# OpenFEMG desktop

A two-channel facial surface-EMG biofeedback application.

## Install and run

From this project directory in an Anaconda PowerShell prompt:

```powershell
conda activate openfemg
python -m pip install -r requirements.txt
python -m app.main --source simulator
python -m app.main --source ble
```

Use `--no-camera` to disable initial webcam capture. Select or create a profile at startup; the last selected profile is preselected. Its name and notes can be edited in the selector. Click the profile name to switch profiles.

For the tested hardware:

```powershell
python -m app.main --source ble
```

Choose **1 sensor (512)** for the current firmware. Discovery retains the original substring match for HC-05 and subscribes to FFE1 notifications (`0000ffe1-0000-1000-8000-00805f9b34fb`). The module's expected service is FFE0. Discovery and connection failures retry every three seconds after each attempt; status appears in the toolbar and details in the log. Source and protocol changes apply immediately. Connect/reconnect restarts the selected source. The format selector is disabled for the simulator. The connection indicator is yellow while scanning, green when found/connected, and red when not found or on failure. Stop search cancels discovery and automatic retries; when connected, the same button disconnects (unavailable during recording). No USB connection is needed by the app. Arduino-to-module UART remains 38400 baud; firmware and wiring are unchanged.

## Recording and review

Live preview does not record. Set the exercise (editable and remembered), hardware signal label, notes, and left/right sensor assignments, then press **Start recording**. **Stop recording / save session** drains the writer and saves the session automatically. Closing the app also finalizes recording. Session identity and acquisition settings are locked during recording. Previous sessions are restricted to the selected user and can be reviewed or exported. Review displays source channel 1 in blue and channel 2 in orange, with at most 10,000 preview points; metadata includes the original side assignments. CSV exports preserve all samples.

The hardware signal selector is descriptive metadata: selecting RAW does not change Arduino wiring or firmware. Display baseline and scale are the only implemented processing settings. They do not modify stored source samples. ENV, RAW, and RECT acquisition depend on the physical MyoWare output used. Filters, RMS, calibration normalization, games, landmarks, and video recording are future work.

## Storage

To remove test recordings, open **Previous sessions / export**, select a session, and click **Delete session** (trash icon). Confirm to permanently remove its database entry and local CSV. Active recordings cannot be deleted, and previously exported copies are kept.

Default Windows location: `%LOCALAPPDATA%\OpenFEMG` (usually `C:\Users\<user>\AppData\Local\OpenFEMG`). Override with `--data-dir PATH`.

- `openfemg.sqlite3`: users, exercises, settings, sessions, JSON channel/source/display metadata, state, counts, and recording references.
- `recordings/<session UUID>.csv`: full source samples, streamed by a dedicated writer, flushed every 100 samples and at stop.
- `openfemg.log`: rotating application/error log, up to four files of approximately 2 MB each.

CSV columns: elapsed seconds from recording start, host monotonic seconds, optional device seconds, channel 1, channel 2. Missing channels are empty, not zero. Session start/end dates are UTC ISO timestamps in SQLite. Host monotonic time preserves timing across wall-clock adjustments, but BLE packets with multiple samples share near-identical arrival times: true sampling times require firmware timestamps. Timestamped mode explicitly expects **seconds,ch1,ch2**; milliseconds must be converted by a future decoder. Device timestamps are retained as supplied, including resets after reconnect. Disconnect intervals remain gaps; no samples are invented.

The hybrid design avoids per-sample SQLite transactions and keeps RAW recordings interoperable. The recording queue is bounded at 100,000 samples; overflow or disk failure explicitly marks the session as an error. Unexpected shutdown leaves metadata marked interrupted on next launch and the flushed portion of CSV available. CSV and database commits are not an atomic transaction. A later binary or Parquet writer can replace the recorder without altering the GUI. Storage currently records both incoming channels, including a sensor whose display assignment is disabled.

## Architecture

- `app/acquisition/`: common source contract, BLE transport, interchangeable line decoder, simulator, asyncio worker manager. Notification buffering preserves the tested fragment/multiple-line behavior. Replace the decoder for a future binary protocol.
- `app/data/`: immutable sample model, SQLite schema and repositories, asynchronous CSV recorder.
- `app/processing/`: Qt-independent display processor; extend here for calibrated processors.
- `app/camera/`: OpenCV capture thread with independent frame handoff.
- `app/widgets/`: camera view and reusable EMG display panels.
- `app/ui/`: profile selector, main window, previous-session browser.
- `app/main.py`: composition, logging, command-line entry point.

Acquisition runs its own asyncio event loop in a Python thread; Qt remains on the main thread. Samples enter a bounded 25,000-sample rolling buffer and separately enter the recording queue. GUI refresh is 25 FPS, shows up to ten seconds, and renders at most 2,000 points per channel. This buffer accommodates ten seconds at approximately 2 kHz; raise it if future sampling rates exceed that. Acquisition and recording receive every sample; rendering is downsampled. Activity gauges use an initial 0–1023 Arduino ADC scale, saturate visually, and show the actual numeric value alongside them. They are not calibrated contraction percentages.

Camera defaults to device 0, mirrored. Camera permissions or a camera in use may make capture unavailable; acquisition continues independently. OpenCV backend opening/read operations can block their worker; capture is a daemon thread and stop requests release the device after the pending read returns. Video/EMG synchronization and camera selection are not implemented yet.

## Checks

```powershell
python -m unittest discover -s tests -v
python -m compileall -q app
python -m app.main --smoke --no-camera --data-dir .local-data/smoke
```

The smoke mode creates a test profile, records simulated data, and closes after 1.5 seconds; use a disposable data directory. BLE tests mock discovery/notifications and cannot certify hardware reconnect behavior. Validate real BLE and webcam capture on this installation before measurements. No complex processing or medical interpretation is implemented.

## Arduino message formats

The format selector describes text sent by your Arduino, one message per line. It does not select an exercise, processing method, or sampling frequency.

| Selection | Example message | Meaning |
| --- | --- | --- |
| 1 sensor | `512` | Channel 1 reads 512; channel 2 has no data. Use this for current firmware. |
| 2 sensors | `512,430` | Channel 1 reads 512 and channel 2 reads 430. |
| 2 sensors + time | `1.250,512,430` | Both readings were taken at Arduino time 1.250 seconds. |

Select the format that matches the firmware's output. Choosing a two-sensor format cannot make single-sensor firmware send a second value. The simulator generates two channels directly and ignores these text formats.

The app uses a dark theme, native Qt action icons, and a waveform app icon. Activity bars use a blue–cyan–green–yellow–red gradient across the selected display range, with the remaining range dimmed and a white current-value marker. Colors indicate magnitude, not clinical targets.

## Live limits, peaks, and bar smoothing

Each side has independent **Y / bar limits** boxes. They default to **0–1023**, the Arduino Uno's 10-bit ADC range, and control both the plot and bar scale. Automatic Y-axis scaling is disabled. Type a value and press Enter or leave the box to apply it. Minimum must be below maximum; invalid limits leave the previous valid range in effect. Values outside the range remain in the data but are clipped visually; the numeric labels still show their actual values.

**Bar average** averages the latest N incoming samples for the bar and its large numeric label. Default: **10 samples**; choose **1** for no smoothing. Larger windows are steadier but respond more slowly (10 samples at 100 Hz covers about 0.1 seconds). The average uses available samples in the live ten-second buffer, up to N. The line plot and saved source samples remain unsmoothed.

The red bar marker and **Peak** label hold the highest individual sample since reset, after display baseline/scale and before bar averaging. A short spike still counts even if it is omitted from the downsampled plot. **Reset peak** clears that side's maximum and excludes earlier setup spikes still visible on the plot. Peaks also reset on recording start, source reconnect/switch, profile change, sensor reassignment, or baseline/scale changes. Peaks survive scrolling out of the visible timeline. They are live feedback, not saved summary measurements.

Limits and averaging remain adjustable during recording. Their initial values are included in session metadata; subsequent display changes do not alter recorded samples. These controls start at their defaults when the app is reopened.
