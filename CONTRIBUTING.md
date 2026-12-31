# Contributing to OpenFEMG

Start with the [architecture guide](docs/architecture.md). For a new game, follow [Add a game](docs/games.md#add-a-game) and the [working example](examples/lantern.py). Keep changes small enough to review independently of personal hardware or data.

## Set up and check

Use Python 3.11 in a fresh environment as in [Install](README.md#install). The test suite runs with the core requirements. No camera, BLE device or model download is needed. From the project root, run the following in the activated environment.

```console
python -m pip install -r requirements-core.txt ruff==0.17.8
python -m ruff check app tests examples
python -m ruff format --check app tests examples
python -m compileall -q app tests examples
python -m unittest discover -s tests -v
python -m app.main --smoke
```

For an offscreen smoke test set `$env:QT_QPA_PLATFORM = "offscreen"` in PowerShell, or `export QT_QPA_PLATFORM=offscreen` in a POSIX shell. Remove the setting to return to interactive use. The smoke command always uses the simulator with the camera off. It creates a temporary data directory unless you give it an explicit `--data-dir`. Use a disposable folder for integration checks.

For firmware changes, compile both variants using Arduino CLI. The reference checks use AVR Boards 1.8.8. Compilation does not flash the device.

```console
arduino-cli core update-index
arduino-cli core install arduino:avr@1.8.8
arduino-cli compile --fqbn arduino:avr:uno firmware/OpenFEMG
arduino-cli compile --fqbn arduino:avr:uno --build-property compiler.cpp.extra_flags=-DOPENFEMG_CHANNELS=2 firmware/OpenFEMG
```

## Design and test expectations

- Keep sampling, display refresh and disk writes separate. Qt UI access belongs on the main thread. Avoid reading hardware or opening a connection on import.
- Give a new signal explicit units, side orientation, time basis, validity rules and a test for unavailable input. Retain the difference between a missing reading and a zero.
- For a geometry change test known left-only and right-only displacements, scale, roll, neutral calibration and invalid frames. Explain how the new values compare with stored sessions. Use synthetic landmarks.
- For a game, test both source adapters, restart, pause, signal loss and scoring. Keep the core deterministic. Use original artwork or provide a compatible license and attribution.
- For persistence changes test profile boundaries, old file formats, interrupted writes, export and deletion with disposable data. Keep fixtures synthetic.
- Format with `python -m ruff format app tests examples`. Document why a choice matters when the code alone does not make it clear. Avoid personal notes, machine-specific paths and descriptions of prior revisions.
- In the pull request describe what was tested and what remains unverified. Keep private recordings, faces, notes, local paths and hardware identifiers out of the report. See [SECURITY.md](SECURITY.md).

## Manual integration checklist

1. **Simulator** — start without the camera, change the assignment and limits, reset a peak, play both games, save and export a session, switch profiles and verify isolation.
2. **Webcam** — with permission and the [verified model](docs/face-tracking.md), check the subject's left and right with mirror on and off. Switch the highlighted metric, hide the markers and check that readings continue. Calibrate from the game window, move out of frame, return, pause and resume each game. Reset the live peaks while recording and compare the saved maxima with the CSV. Check that the selected metric and second review plot share a time axis. Confirm no frames are saved.
3. **BLE bench** — with no electrodes attached, use the [knob test](docs/hardware.md#4-prove-the-wireless-path-with-a-knob) to check one and two channels, loss of link and reconnect. Record the observed device, rate and failure behavior without publishing addresses.
4. **Failure paths** — try a missing model, no camera and a disabled sensor side. Confirm the app gives actionable status, the game stops advancing and another mode still works.

## Rebuild the hardware guide

The [parts table](docs/hardware.md#bill-of-materials) supplies the costs for the printable protocol. The generator verifies each row and both totals. Edit the [circuit drawings](docs/print/circuits.py) when changing connections, then check the pin labels against the [firmware](firmware/OpenFEMG/OpenFEMG.ino). ReportLab is needed only for documentation.

```console
python -m pip install reportlab==4.4.10
python docs/print/build_guide.py
```

Inspect the four A4 pages in `docs/OpenFEMG-build-guide.pdf` and the diagram in `docs/images/wiring.svg`. The generator also writes a copy under `output/pdf/`. Verify the supply and signal paths separately, including unconnected crossings and the two divider resistors.

## Before publishing a release

- Inspect `git status --short --untracked-files=all`, `git diff --check` and the staged diff. Verify that only intended sources, tests, documentation and reviewed assets are included. Never commit model files or session data.
- Inspect all branches, tags, commit author and committer addresses, releases, issues, pull requests, workflow logs and artifacts. A clean working tree does not hide earlier material. [GitHub's visibility guide](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility) and [commit email settings](https://docs.github.com/en/account-and-profile/concepts/email-addresses) describe what becomes visible. A new email setting applies to future commits.
- For a clean release without prior history, start a separate repository from reviewed source files only, set the intended commit email before the first commit and retain the original repository privately. An archive alone does not change repository visibility.
- Run the automated checks, review [dependency terms](docs/architecture.md#third-party-software), document the tested configuration and make any untested hardware or clinical assumptions explicit. Keep the changelog focused on user-visible behavior.
