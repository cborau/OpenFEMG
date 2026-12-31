# Face tracking without EMG hardware

This mode uses one ordinary webcam and a local landmark model. It does not open a Bluetooth connection or run the EMG simulator. EMG modes can still show a mirror preview without running the tracker. Choose one measurement source per session.

**Use these measurements for exploratory feedback.** The app has no validated clinical thresholds. It cannot determine nerve recovery, diagnose synkinesis, confirm corneal protection or recommend treatment. A therapist familiar with facial palsy can help select appropriate movements, timing and rest. Avoid forced movements and stop for discomfort or unwanted tightening. See [Facial Palsy UK's rehabilitation guidance](https://www.facialpalsy.org.uk/support/treatments-therapies/facial-rehabilitation/).

## First session

1. From the repository root in the [activated environment](../README.md#install), install the full requirements and model. The setup command downloads Google's versioned Face Landmarker bundle and verifies its SHA-256 against the [model card](https://huggingface.co/litert-community/MediaPipe-FaceLandmarker). It checks an existing file without overwriting it.

   ```console
   python -m pip install -r requirements.txt
   python -m app.face.model
   python -m app.main --source face
   ```

   The default location is `models/face_landmarker.task` in this checkout. For an offline installation, copy the [version 1 bundle](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) from a connected computer and pass `--face-model PATH`. The same checksum applies. The app does not download the model as part of tracking.
2. Select a profile and use **Face tracking** in the Mode selector. If you started with `--no-camera`, turn on **Camera**. Frame just one person with even lighting, the entire face visible and the camera at eye level. Keep the camera and chair positions repeatable.
3. Look straight ahead with the face relaxed and eyes comfortably open. Choose **Capture rest** and remain still for at least 1.5 seconds. Wait for **Tracking**. A missing face can restart the interval. If the reference looks wrong, capture it again before recording.
4. Check left and right with a familiar, comfortable movement. The letters and columns refer to the **person's own sides**. **Mirror preview** changes the displayed image only. A driver or virtual webcam that already mirrors its output can reverse the results. Turn that feature off at the source.
5. In **Show measurement**, choose a movement to highlight its measurement lines, see the calculation and plot the signal. All five pairs are calculated together. Use one exercise name per task and the same name for repeats.
6. For live practice, open **Games** and choose a control such as **Brow lift · left**. You can also capture rest inside Games. Try the movement, check that the white line responds and press **Start game**. [Game setup](games.md) explains the range and pauses. For a saved trace, choose **Start recording** before opening a game. Exit the game to reach **Stop recording / save session**. A game never starts or stops recording.
7. Select **Stop recording / save session**, then **Sessions / export**. Choose the metric to plot. Use **Also show** to add another metric with the same time axis, for example corner lift and lid narrowing. Zoom or pan in time to examine whether changes coincide. The **Compare exercise** tab groups saved face sessions for the same profile and exact exercise name.
8. To clear a reference, turn off the camera, switch mode or change profiles. Stop the recording first. If another person enters the frame, stop and check the profile before recalibrating. The model cannot identify who is in view.

## Reading the camera markers

**Tracking markers** starts on. Switching it off hides the overlay in both windows and leaves inference, recording and game input unchanged. The preference persists on this computer. The overlay uses only the 25 points listed in [the geometry table](#computation-and-quality-controls), including the two outer eye corners and the nasal base. It disappears when a measurement is rejected. No image or overlay coordinates go into a session.

- **Blue L** is your left. **Orange R** is your right. The dashed white eye line joins the two outer eye corners and defines 100% of eye span. The lengths rotate with that line.
- **Bright dots and coloured lines** indicate the selected measurement. For brows the line meets the mean of three points. For eyelids, the three gaps are averaged. For the nose and mouth, the lines show the outward or vertical component. Other tracked points stay dim.
- **White ticks** mark the calibrated rest length projected onto the current face. The selected calculation shows the resting value, current input and signed change. Rounding happens only for display. If a brow moves from 18 to 21 eye-span units, the displayed lift is +3. If an eyelid gap changes from 8 to 6, narrowing is 100 × (1 − 6 / 8) = 25%.

**Peak L** and **Peak R** hold the largest signed change for each side over valid readings, including negative values if every reading is negative. The ten-second chart can scroll past a peak without losing it. **Reset peaks** clears the live columns. A new rest capture, profile, camera restart, mode change or recording also clears them. A reset during recording leaves the full-session maxima intact. Check the time series before interpreting a single high reading. A blink or a brief tracking error can set a peak.

## What to track and why

A useful question is **how much each side moves, what else moves at the same time and how much the sides differ**. A single symmetry score can hide loss of movement on both sides. Pair the video estimates with task context and patient-reported function.

| Question | View in OpenFEMG | Interpretation limits |
| --- | --- | --- |
| Is the face asymmetric at rest? | Read the rest line under the selected metric and the **Rest L / R** history column. Compare brow height, lid gap and corner height across consistent setups. | Posture, camera angle and habitual expression affect rest. The moving traces are zeroed independently on each side. |
| Does each eyebrow rise? | **Brow lift** gives left and right changes in height. Compare both traces and the signed gap. | Hair, glasses, head tilt and tracking drift can shift the points. |
| Do the eyelids narrow together? | **Lid narrowing** reports the change relative to each resting aperture. Inspect the resting gap as well. | A blink, looking down and voluntary closure can look alike. A value near 100% cannot confirm full closure or eye safety. |
| How does a smile change? | **Corner lift** and **Corner spread** separate upward and outward movement of each lip corner. | Jaw motion, speech and puckering also move these points. Spread can be negative. |
| Does the side of the nose move? | **Nasal widening** estimates each nasal wing's lateral displacement relative to the nasal base. | Exploratory only. This is a projected distance, not nostril area, nasal airflow or a test of valve function. Small movements may be indistinguishable from noise. |
| Does another area move during the intended task? | Plot lid narrowing alongside mouth-corner lift during a labelled smile, or the reverse during a labelled eye task. | Concurrent movement warrants review. It can reflect normal coordination, a blink or landmark error. There is no automatic diagnosis. |

The choice of regions follows work on [automatic assessment of facial palsy using brow, eyelid and commissure landmarks](https://pmc.ncbi.nlm.nih.gov/articles/PMC7362997/). That work used disease-specific data and controlled photographs. The measurements here use different landmarks, geometry and a general-purpose tracker. Its accuracy cannot be inferred from that study. The [international synkinesis recommendations](https://www.frontiersin.org/journals/neurology/articles/10.3389/fneur.2022.1019554/full) discuss unintended eye–mouth movement, structured clinical assessment and patient reports. [Nasal valve literature](https://pubmed.ncbi.nlm.nih.gov/34217447/) explains why the nasal region matters, without validating this webcam proxy.

For longitudinal clinical follow-up, consider a clinician-rated regional instrument such as Sunnybrook or eFACE alongside an appropriate patient-reported measure such as FaCE or the Synkinesis Assessment Questionnaire. The app does not reproduce or calculate those instruments. [Review of assessment tools](https://link.springer.com/article/10.1007/s13760-024-02630-w) · [Review of AI in facial palsy](https://pmc.ncbi.nlm.nih.gov/articles/PMC12376819/)

## Reading a comparison

Suppose brow lift is +2 on the left and +5 on the right. **L − R** is −3 percentage points of eye span. A later result of +2 and +2 gives zero difference because the right side moved less. Inspect each side before drawing conclusions.

- **Rest L / R** is the calibration reference in percent of the distance between outer eye corners. For the lid metric this is the resting aperture. For the lip corner it is a signed height below the eye line.
- **Mean left** and **Mean right** are arithmetic means of valid frame changes in the selected metric's units. **Mean |L − R|** averages the absolute difference at each valid instant. Opposite differences cannot cancel. For lid narrowing the gap is in percentage points of rest.
- **Peak left** and **Peak right** are independent maxima over the entire saved recording. **Peak |L − R|** is the largest absolute difference observed in a single frame. For example, pairs (2, 4) and (4, 2) have side peaks of 4 and 4 and a peak gap of 2. Earlier recordings without a saved peak summary show dashes. Their original CSVs remain available.
- **Valid / total** counts evaluated readings written to the file, including rejected observations in the denominator. The camera and inference worker may skip frames. A camera stall can produce a time gap without any row. This ratio alone is insufficient to judge coverage.
- Match posture, light, camera distance, instructions, task timing, rest periods, repetitions and model version. Extra time at rest changes means. Irregular frame rates also change their weighting. Compare traces with similar timing and quality.
- For research, first estimate repeatability across several independently calibrated trials under unchanged conditions. Consider peak excursion after robust smoothing, time to onset, eye–mouth coupling, release time and hold variability only with defined task events and validation. These are future analyses, not built-in scores.

## Computation and quality controls

[MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker?tab=Python) runs in video mode on unmirrored RGB frames. A worker retains one pending frame. When inference falls behind, the newest pending frame replaces the previous one. The detector asks for up to two faces and rejects a detected count other than one. This reduces ambiguity without guaranteeing single-person tracking.

The implementation is in [metrics.py](../app/face/metrics.py), [detector.py](../app/face/detector.py) and [tracking.py](../app/face/tracking.py). Raw normalized coordinates are converted to pixels to account for image aspect ratio. The origin is the midpoint between landmarks 33 and 263. The horizontal axis points from 33 to 263. The vertical axis points down, perpendicular to it. One unit equals 1% of the outer eye-corner span. Translation, uniform resizing and in-plane rotation are compensated. Out-of-plane rotation and depth remain potential errors.

| CSV stem | Subject left landmarks | Subject right landmarks | Rest geometry and reported movement |
| --- | --- | --- | --- |
| `brow` | 334, 296, 336 | 105, 66, 107 | Negative mean vertical coordinate. Current minus rest. |
| `closure` | 386–374, 385–380, 387–373 | 159–145, 158–153, 160–144 | Mean lower-minus-upper lid gap, floored at zero. Report `100 × (1 − current gap / resting gap)`. Wider eyes give a negative reading. |
| `nose` | 327 | 98 | Outward horizontal distance from point 2. Current minus rest. |
| `smile` | 291 | 61 | Negative vertical coordinate. Current minus rest. |
| `spread` | 291 | 61 | Outward horizontal distance from the eye midpoint. Current minus rest. |

Reference values are medians over at least 12 valid observations spanning at least 1.5 seconds. Calibration rejects a resting aperture below one span unit on either side or a median absolute deviation above one span unit in any geometry. This may exclude people with a small baseline aperture. Do not force the eyes open to pass calibration.

The tracker requires a span of at least 60 pixels, finite points within the image and a reasonably frontal pose. The head's forward vector must have a projected length at most 0.26 and a forward component at least 0.95. After calibration, changes in the projected vector above 0.12 are rejected. A result older than 0.5 seconds is unavailable. These are engineering heuristics, not medical cutoffs. The model may fit plausible points to an occluded eye or smooth away real asymmetry. Reframe or stop if the feedback disagrees with observation.

## What gets saved

Preview and games do not initiate recording. **Start recording** saves one row per new tracking result consumed by the UI. The [data guide](architecture.md#session-files) defines the columns. SQLite holds the numeric rest geometry, pose reference, model checksum and summary. The CSV contains changes, validity and timing. Neither file includes an image or a full face mesh. Numerical measurements and notes can still be sensitive. Use a pseudonym and protect the data directory and exports.
