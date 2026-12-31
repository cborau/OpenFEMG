# OpenFEMG

A local desktop app for facial movement and two-channel surface EMG biofeedback. Use a webcam alone, connect a battery-powered sensor unit over Bluetooth Low Energy, or try the simulator. The same two games work in every mode.

**Experimental software and hardware.** OpenFEMG has no validated clinical scoring or diagnostic function. Use a qualified clinician's guidance for exercises. Read the [electrical safety and assembly guide](docs/hardware.md) before building the unit. Never use a wired connection to a PC, charger or test equipment while electrodes are attached to a person.

| Start here | What you can do |
| --- | --- |
| [Face tracking](docs/face-tracking.md) | Capture rest, follow each side of the face, compare sessions and inspect simultaneous movements. No EMG device needed. |
| [Hardware tutorial and costs](docs/hardware.md) | Build and bench-test one or two channels with the [Uno sketch](firmware/OpenFEMG/OpenFEMG.ino). See the [printable guide](docs/OpenFEMG-build-guide.pdf) and [full wiring diagram](docs/images/wiring.svg). |
| [Practice games](docs/games.md) | Fly a paper plane or grow a garden with a facial movement or an EMG channel. |
| [Add a game](docs/games.md#add-a-game) | Register a new game with the shared input, timing and pause controls. Start from the [Lantern example](examples/lantern.py). |
| [Architecture and data](docs/architecture.md) | Follow the worker threads, CSV schemas, display settings and extension points. |

## Install

Use Python 3.11 in a fresh environment. The full install includes both EMG and webcam tracking. Run the following in PowerShell from the project root.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.face.model
.\.venv\Scripts\python.exe -m app.main --source face
```

On Linux or macOS use `python3.11 -m venv .venv` and `.venv/bin/python` in place of the Windows executable. For Conda, create a fresh environment with `conda create -n openfemg python=3.11`, run `conda activate openfemg` and use `python` for the three module commands. A new environment avoids mixing two packages that provide `cv2`.

The model setup is a separate, one-time download with checksum verification. For EMG, mirror preview and simulator only, install `requirements-core.txt` instead and skip model setup. The app can run offline after installation. Camera and Bluetooth support depend on hardware, OS permissions and available package wheels. Windows is the primary development platform.

## Run

In an activated environment use one of the following commands. You can also change the **Mode** inside the app between recordings.

```console
python -m app.main --source simulator --no-camera
python -m app.main --source face
python -m app.main --source ble
```

- **Simulator** generates two example channels. For a first look without any devices, create a pseudonymous profile, choose **Games → Sky Glider**, select **Left EMG** and press **Start game**. The simulator drives the plane automatically.
- **Face tracking** uses an unmirrored frame for measurement and an optionally mirrored preview. Click **Capture rest** with a relaxed face and comfortably open eyes. Choose **Show measurement** to highlight the points and see the calculation for each side. **Tracking markers** turns the overlay on or off. **Peak L** and **Peak R** hold the highest signed changes since reset. Recorded sessions keep their own peaks.
- **BLE** listens for a name containing `HC-05` and subscribes to FFE1 notifications. An ordinary Bluetooth Classic HC-05 is incompatible. Select **1 sensor (512)** for the default sketch or **2 sensors (512,430)** after enabling both inputs. Use `--ble-name NAME` for a different advertising name. [Wiring and radio checks](docs/hardware.md#buy-by-radio-specification)

**Camera** toggles the webcam. `--no-camera` keeps it off at startup. **Mirror preview** changes the display only. In EMG modes, selecting RAW, RECT or ENV describes the physical output. It does not change wiring or sample rate.

## Record and review

1. Select the profile and exercise. Add a custom exercise by typing a name. For EMG, assign channels to left and right and check the hardware output. For face tracking, wait for a valid calibrated reading.
2. Select **Start recording**. You can practice with a game while recording. Exit the game to reach **Stop recording / save session**. Closing the main window also finalizes a recording.
3. Choose **Sessions / export** to review traces, inspect settings, export the source CSV or delete a session. In face mode use **Compare exercise** to see repeated tasks for the same profile. Deleting a session does not remove previously exported copies.

Preview and play alone do not record. **No video, photographs or complete face meshes are saved.** Profiles, notes, numerical measurements and logs stay in the local data directory. They are unencrypted. Protect this directory and your exports. Profiles organize data but do not restrict access.

Windows defaults to `%LOCALAPPDATA%\OpenFEMG`. Other systems default to `~/OpenFEMG`. Use `--data-dir PATH` for a separate location. See [session files](docs/architecture.md#session-files) and the [privacy guide](SECURITY.md).

## Games

Open **Games** and choose the control. In face mode, you can **Capture rest** here too. The camera stays on the left and the game appears on the right. Try a gentle movement and watch the white line. Click **Start game** when it responds. If the line barely moves, use **Adjust range** to set a comfortable movement to 100%. [Setup and troubleshooting](docs/games.md#play-a-round)

| Sky Glider | Quiet Garden |
| --- | --- |
| ![Paper glider and ring](docs/images/sky-glider.png) | ![Flowers and a target band](docs/images/quiet-garden.png) |
| Lift to pass through rings, relax to descend. | Stay inside the band, then return to rest. |

Scores describe the round only. Choose a comfortable range. Play stops advancing when the input disappears.

## Development

```console
python -m unittest discover -s tests -v
python -m app.main --smoke
```

Smoke mode uses a temporary profile, simulated input and no camera. No physical device or model is required for the automated test suite. See [Contributing](CONTRIBUTING.md) for formatting, integration tests, firmware checks and release review.

## License

OpenFEMG source, example firmware and original game artwork are available under the [MIT License](LICENSE). External dependencies and the separately downloaded model have [their own terms](docs/architecture.md#third-party-software).
