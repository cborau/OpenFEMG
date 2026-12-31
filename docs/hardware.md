# Build the battery-powered EMG unit

[Printable methods and bill of materials](OpenFEMG-build-guide.pdf) · [Full wiring diagram (SVG)](images/wiring.svg)

OpenFEMG can run [with only a webcam](face-tracking.md). Build this unit for one or two channels of **surface electromyography (EMG)**. Each MyoWare sensor converts small electrical signals into a smoothed voltage called the envelope (ENV). The Uno reads the voltages and sends numbers by radio. The PC runs the display and games.

**Safety comes first.** This is an experimental sensing circuit. It has no medical electrical safety certification, isolation rating or stimulation function. Build and verify it on the bench with no person connected. **Disconnect all electrode leads before connecting USB, a charger, programmer, oscilloscope, bench supply or any other wired equipment.** When electrodes are in use, the entire sensor side must run from its own disconnected battery, with BLE as the only link to the PC. Battery operation alone cannot establish patient safety. Do not put an unreviewed circuit on a person. Have qualified personnel assess the finished device, intended use and placement before considering human measurements. Follow the [MyoWare guide](https://myoware.com/wp-content/uploads/2022/03/MyoWare_v2_AdvancedGuide-Updated.pdf) and [SparkFun safety and connection guidance](https://learn.sparkfun.com/tutorials/getting-started-with-the-myoware-20-muscle-sensor-ecosystem/all).

## 1. Choose parts and estimate the cost

The prototype uses an ELEGOO UNO R3, MyoWare 2.0, a 9 V battery and a radio advertised as `HC-05`. One-channel reception was demonstrated with BLE notifications at 38,400 baud on the **wired UART**. The dual-channel design uses A0 and A3. The included firmware builds for both configurations. Validate both channels on the actual unit before relying on them.

### Buy by radio specification

A conventional HC-05 is a Bluetooth Classic serial module. **The label alone does not establish compatibility.** The app requires a BLE peripheral with UART bridging, notifications on FFE1 and a matching advertising name. Check these with the seller and then a BLE service browser. A Classic-only SPP/COM-port module will not work with this app. The original radio's manufacturer is unknown. An AT-09 or HM-10-style breakout is a candidate only after these checks. Check **both** its supply rating and logic-level rating. [Example of a Classic module](https://tienda.bricogeek.com/modulos-bluetooth/800-modulo-bluetooth-hc-05.html) · [Example BLE breakout and price](https://www.tiendatec.es/maker-zone/comunicaciones-redes/587-modulo-hm-10-bluetooth-40-ble-cc2541-8405871210015.html)

| Radio setting | Reference value |
| --- | --- |
| Advertised name | `HC-05` by default. Change the PC name filter with `--ble-name HMSoft`, for example. It is a case-sensitive substring. |
| Expected BLE service | `0000ffe0-0000-1000-8000-00805f9b34fb` |
| Required characteristic | `0000ffe1-0000-1000-8000-00805f9b34fb` with notifications |
| Data-mode UART | 38,400 bits/s, 8N1. Match `kBaud` to the actual data rate. AT command mode can use another rate. |
| Breakout used by this wiring plan | 5 V-compatible VCC with onboard regulation, 3.3 V logic. Never feed 5 V into an unregulated 3.3 V board. |

### Bill of materials

Approximate retail allowances in Spain, December 2026, in euros including estimated VAT and excluding delivery. Linked prices are reference listings, rounded for budgeting. The other rows are allowances for small quantities. Generic parts and example brands are substitutes where a purchase brand was not established. Quantities include commissioning and a finished enclosure. Reuse kit parts where available.

| Part | Brand or specification | Qty 1 ch | Qty 2 ch | €/unit | € for 1 ch | € for 2 ch |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Controller and USB cable | [ELEGOO UNO R3, ATmega328P](https://eu.elegoo.com/collections/arduino-kits) | 1 | 1 | 15.00 | 15.00 | 15.00 |
| BLE UART bridge | [5 V supply, 3.3 V logic, FFE1 notify](https://www.tiendatec.es/maker-zone/comunicaciones-redes/587-modulo-hm-10-bluetooth-40-ble-cc2541-8405871210015.html) | 1 | 1 | 9.00 | 9.00 | 9.00 |
| Muscle sensor | [MyoWare 2.0, SparkFun DEV-27924](https://www.digikey.es/es/products/detail/sparkfun-electronics/DEV-27924/26769978) | 1 | 2 | 45.00 | 45.00 | 90.00 |
| Electrode adapter | [MyoWare Cable Shield, DEV-18386](https://www.digikey.es/en/products/detail/sparkfun-electronics/18386/16342334) | 1 | 2 | 6.50 | 6.50 | 13.00 |
| Three-snap lead | [SparkFun 12970, 3.5 mm TRS](https://www.digikey.es/es/products/detail/sparkfun-electronics/12970/6833933) | 1 | 2 | 10.00 | 10.00 | 20.00 |
| Disposable pads (10) | [SparkFun 12969, snap contact](https://www.digikey.es/es/products/detail/sparkfun-electronics/12969/6163652) | 1 | 1 | 10.50 | 10.50 | 10.50 |
| Alkaline battery | 9 V, 6LR61, e.g. Varta | 1 | 1 | 4.00 | 4.00 | 4.00 |
| Battery snap lead | 5.5 × 2.1 mm DC plug, centre positive | 1 | 1 | 2.00 | 2.00 | 2.00 |
| Terminal shield | [SATKIT Proto Screw Shield for UNO](https://satkit.com/electronica-y-componentes/arduino/placas-arduino/proto-screw-shield-terminales-con-tornillo-para-arduino-uno) | 1 | 1 | 5.00 | 5.00 | 5.00 |
| Hook-up wire | Stranded, 2.54 mm female contacts | 1 | 1 | 3.00 | 3.00 | 3.00 |
| Male header strip | Straight, 2.54 mm pitch | 1 | 1 | 1.00 | 1.00 | 1.00 |
| Divider resistors | 1 kΩ and 2 kΩ, 1%, 0.25 W | 1 | 1 | 0.50 | 0.50 | 0.50 |
| Latching switch | Inline DC, 5.5 × 2.1 mm, 12 V, 1 A | 1 | 1 | 2.00 | 2.00 | 2.00 |
| Insulating enclosure | ABS | 1 | 1 | 4.00 | 4.00 | 4.00 |
| Mounting and insulation | Nylon spacers, screws, heat-shrink, ties | 1 | 1 | 3.00 | 3.00 | 3.00 |
| Breadboard | Solderless, for bench tests | 1 | 1 | 3.00 | 3.00 | 3.00 |
| Linear potentiometer | 10 kΩ, for bench tests | 1 | 1 | 1.00 | 1.00 | 1.00 |
| **Complete parts budget** | **Includes one pack of pads** | | | | **124.50** | **186.00** |

The second channel adds **€61.50** for a sensor, shield and lead. The wire allowance covers three conductors per sensor and four for the radio. The 2.54 mm dimension is the connector pitch. The divider uses one resistor of each value. The ten-pack covers the first three or six snap contacts. A new set at the example price costs about €3.15 or €6.30 per use. Pad suitability, size, spacing and anatomical placement require separate professional review. The standard pads may be too large for facial sites.

Assume an existing PC with Bluetooth LE. If absent, budget about €10–15 for a compatible adapter such as a TP-Link UB500. For camera use, an integrated webcam adds €0, or allow roughly €25–40 for a basic USB webcam such as a Logitech C270. The webcam connects to the PC only. Tools are excluded from the parts total. Allow approximately €15–30 for a multimeter, €20–40 for a fine-tip temperature-controlled soldering iron, €5–10 for electronics solder and flux, and €10–20 for cutters and a wire stripper if needed.

## 2. Understand the wiring

```text
9 V battery ── inline switch ──► UNO barrel jack
                                │
                         regulated 5 V + GND
                                ├────► BLE breakout VCC + GND
                                ├────► MyoWare 1 VIN + GND    ENV ──► A0
                                └────► MyoWare 2 VIN + GND    ENV ──► A3

UNO D2 (RX) ◄───────────────────────── BLE TXD
UNO D3 (TX) ── 1 kΩ ──●─────────────► BLE RXD
                      │
                     2 kΩ
                      │
                 common GND

BLE  ))))))  PC running OpenFEMG             No wired PC link during sensing
```

| From | To | Check |
| --- | --- | --- |
| Battery positive, through switch | Uno barrel centre | 9 V enters the board here only. |
| Battery negative | Uno barrel sleeve | Check polarity with a meter before insertion. |
| Uno **5V** | Both sensor **VIN** pads and the rated breakout VCC | Uno **VIN** is a different, unregulated node. Do not use it to supply a sensor. |
| Uno GND | Both sensor GND pads, radio GND and bottom of divider | All circuit grounds are common. Keep electrode connections on the sensor side of the Cable Shield. |
| Sensor 1 ENV | Uno A0 | Channel 1 |
| Sensor 2 ENV | Uno A3 | Channel 2, omit for one channel |
| Radio TXD | Uno D2 | Receive at the Uno, leave D0/D1 free. |
| Uno D3 | 1 kΩ to the divider junction | Connect the junction to RXD and through 2 kΩ to GND. |

Use the [Uno pinout](https://docs.arduino.cc/static/c57a658e0f7afad334f6f73e82dfd83d/A000066-full-pinout.pdf), [Arduino power guidance](https://support.arduino.cc/hc/en-us/articles/360018922259-What-power-supply-can-I-use-with-my-Arduino-board) and [MyoWare electrical specifications](https://myoware.com/products/technical-specifications/) to check the markings on the boards you actually have.

## 3. Program the Uno with all leads removed

1. Leave both sensors, electrode leads and battery disconnected. Connect only the Uno to the PC by USB.
2. Install [Arduino IDE](https://www.arduino.cc/en/software/), install **Arduino AVR Boards** in Boards Manager, select **Arduino Uno** and the board's port.
3. Open [OpenFEMG.ino](../firmware/OpenFEMG/OpenFEMG.ino). Start with `OPENFEMG_CHANNELS 1`. The AVR core includes `SoftwareSerial`.
4. Verify `kBaud`, then click **Verify** and **Upload**. The sketch transmits over D3. The USB serial monitor is intentionally quiet.
5. Unplug USB before wiring or connecting the battery. Repeat the disconnected upload procedure whenever changing firmware.

## 4. Prove the wireless path with a knob

1. With power off, route Uno 5V and GND to separate breadboard rails. Check for splits midway along each rail. Connect the potentiometer's outer legs to the two rails and its wiper to A0. Leave the sensors disconnected.
2. Wire the radio as in section 2. The divider can use two 1 kΩ resistors in series for the lower leg. At a 5 V high level the junction should be close to `5 × 2 / (1 + 2) = 3.33 V`. Check the idle junction **before** attaching RXD. Never drive the 3.3 V input directly from D3. Leave KEY/EN and STATE unconnected unless the board documentation requires otherwise.
3. With the power off, check rail separation and continuity from each end of the wires. Confirm plug polarity and switch operation. Power the board from the battery with no electrode leads attached. Confirm about 5 V between 5V and GND. Power off between connection changes.
4. On the PC, [install the desktop app](../README.md#install). Close any BLE browser holding a connection. With only this radio powered nearby, run `python -m app.main --source ble --no-camera`. Choose **1 sensor (512)** and assign channel 1 to one side. Disable the other side.
5. Turn the knob slowly. The value should move from near 0 through about 512 to near 1023, possibly in reverse. Record a short bench session with a descriptive exercise name. Inspect the exported CSV. Expect roughly 50 rows per second, with host arrival jitter. Unplug the battery and confirm the app reports the lost link.
6. For two inputs, disconnect the battery, remove external wiring for the upload, set `OPENFEMG_CHANNELS 2` and repeat section 3. First test the knob on A0 with A3 tied to circuit GND, then power down and swap the test inputs. Select **2 sensors (512,430)**. Confirm that only the intended channel varies. Remove all temporary ground jumpers and the knob **before** attaching sensor outputs. Never short an ENV output to ground.

## 5. Assemble the sensors and case

1. Disconnect every power source. Inspect the MyoWare boards. Solder a three-pin male header to the labelled **VIN, GND, ENV** through-holes on each sensor. Use the printed labels for orientation. Leave RAW and RECT disconnected. Inspect for solder bridges and cold joints. Adhesive cannot repair an electrical joint.
2. Label both ends of each harness **1** or **2**. Connect the female housings to the headers, matching the pin names. Check continuity end to end while gently moving each wire. A loose joint can resemble a muscle signal.
3. Seat the terminal shield on the Uno, aligning every header. Check corresponding terminal and pin continuity. Build separate 5 V and GND distribution points in the prototyping area. Individual pads may be isolated. Transfer the divider and radio wiring, then connect ENV1 to A0 and ENV2 to A3. Use screw terminals for stripped or properly ferruled conductors. Check that no bare strands touch.
4. Snap each Cable Shield onto its sensor's **electrode side**, matching MID, END and REF. With each cable detached from the circuit and from any person, check its pin mapping by continuity. The [manufacturer pinout](https://myoware.com/products/technical-specifications/) is **tip → MID, ring → END, sleeve → REF**. Wire colours can vary. Verify that one dedicated three-snap cable fits each shield, then unplug both before electrical tests. This jack is for the sensor lead only.
5. Secure the boards on insulating spacers. Support the leads at their exits, keep analog wires short and away from the radio, and avoid metal over the antenna. Secure the battery separately. Fit the inline switch in the battery path before the Uno jack. Cover exposed joints and provide easy access to disconnect power.
6. With no person or electrode leads attached, inspect the completed assembly, check for accidental shorts, confirm supply polarity again and repeat the radio and supply tests on battery. Floating EMG inputs can be noisy. A moving trace alone does not verify a physiological signal. Repeat the knob test with sensor outputs **removed** if in doubt.

## 6. Check the complete assembly

![Full two-channel circuit from six electrode contacts through the Cable Shields and sensors, Uno, radio and wireless PC link](images/wiring.svg)

**Figure 1.** Electrical connections of the assembled two-channel unit. Solid dots are junctions. Gaps at crossings indicate separate conductors. The drawing shows electrical connections, not the physical order of pins. J2 and J3 are the three-pin sensor headers. For a single channel, omit J3, M2, X2 and W2 with its three pads. The USB cable, breadboard, test potentiometer and temporary ground links are absent during sensing. The switch is drawn open.

## 7. Commission and troubleshoot

Record the input used, firmware channel count, measured rail voltage, observed sample count over a timed test, channel order and reconnect result. For a human-use assessment, provide the circuit and this log to the qualified reviewer. This guide ends at bench verification. It does not prescribe a facial electrode montage or a treatment dose.

| Observation | Check first |
| --- | --- |
| No discovery | Confirm BLE capability, advertised name and OS permissions. A Classic COM port is insufficient. |
| Connects but no values | Verify FFE1 notifications, UART baud, common GND, TX/RX direction, divider and newline format. Close other BLE clients. |
| One side empty | Check the physical A3 connection, channel-count constant, message format and side assignment. |
| Both channels move with the same knob | Check for a floating test input, a bridged output or duplicate display assignments. |
| Spikes when cables move | Power down, inspect solder joints, verify cable continuity, secure the lead and repeat the bench test. |
| Values pinned at 0 or 1023 | Verify the knob sweep, rails and ENV connection before changing gain. Check that a temporary ground jumper was removed. |
| Unexpected resets | Check battery under load, the snap connector and switch. Disconnect power if anything heats up. |

The firmware schedules **50 Hz envelope** samples. A line is either `512` or `512,430` followed by a newline. A0 and A3 are read sequentially. There is no device timestamp, sequence number or guaranteed delivery. The optional time format in the desktop app is for other firmware. A 50 Hz envelope design cannot capture the raw EMG waveform. Changing the hardware-output label in the app only changes metadata.
