"""Build the A4 hardware protocol and its SVG from the shared parts table.

Run from the project root with Python 3.11+ and ReportLab 4.4.10.
"""

import re
from decimal import Decimal
from pathlib import Path
from shutil import copyfile
from xml.sax.saxutils import escape

from circuits import bench_circuit, complete_circuit, write_svg
from reportlab.graphics import renderPDF
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

DOCS = Path(__file__).resolve().parents[1]
AUTHOR = "Carlos Borau"
OUT = DOCS.parent / "output" / "pdf" / "OpenFEMG-build-guide.pdf"
WIDTH, HEIGHT = A4
LEFT = 49
RIGHT = WIDTH - LEFT
SPAN = RIGHT - LEFT
GUTTER = 18
COLUMN = (SPAN - GUTTER) / 2
SECOND = RIGHT - COLUMN
BODY = "Times-Roman"
BOLD = "Times-Bold"
ITALIC = "Times-Italic"


def parts():
    """Verify row extensions and both totals before typesetting the table."""
    block = (DOCS / "hardware.md").read_text(encoding="utf-8").split("### Bill of materials")[1]
    table = next(line for line in block.split("\n\n") if line.startswith("| Part |"))
    rows = [[s.strip(" *") for s in line.strip("|").split("|")] for line in table.splitlines()[2:]]
    totals = [Decimal(0), Decimal(0)]
    body = []
    for part, spec, first, second, cost, one, two in rows[:-1]:
        link = re.fullmatch(r"\[(.+?)\]\((https://.+?)\)", spec)
        if link:
            spec = link[1]
        for i, value in enumerate((one, two)):
            if Decimal(value) != Decimal(cost) * int((first, second)[i]):
                raise ValueError(f"Incorrect row cost for {part}")
            totals[i] += Decimal(value)
        body.append((part, spec, first, second, cost, one, two, link[2] if link else ""))
    if totals != [Decimal(number) for number in rows[-1][-2:]]:
        raise ValueError("Check bill of materials totals")
    return body, totals


class Paper:
    """Small typesetting helpers. Positions are measured down from the top of A4."""

    def __init__(self):
        self.c = Canvas(str(OUT), pagesize=A4, pageCompression=1, invariant=1)
        self.c.setTitle("OpenFEMG | Assembly and bench verification of a surface EMG interface")
        self.c.setAuthor(AUTHOR)
        self.c.setCreator("OpenFEMG hardware documentation")
        self.c.setSubject("One- and two-channel circuits for recording MyoWare 2.0 envelopes")
        self.c.setViewerPreference("DisplayDocTitle", "true")

    def label(self, x, y, text, font=BODY, size=10, align="left"):
        self.c.setFont(font, size)
        draw = {
            "left": self.c.drawString,
            "center": self.c.drawCentredString,
            "right": self.c.drawRightString,
        }[align]
        draw(x, HEIGHT - y, text)

    def rule(self, y, x=LEFT, end=RIGHT, thickness=0.5):
        self.c.setLineWidth(thickness)
        self.c.line(x, HEIGHT - y, end, HEIGHT - y)

    def paragraph(self, y, markup, x=LEFT, width=SPAN, *, size=10.6, leading=13.7, left=False):
        markup = markup.replace("Ω", '<font name="Vera" size="9">Ω</font>')
        markup = markup.replace("−", '<font name="Vera" size="9">−</font>')
        style = ParagraphStyle(
            "Body",
            fontName=BODY,
            fontSize=size,
            leading=leading,
            splitLongWords=False,
            alignment=TA_LEFT if left else TA_JUSTIFY,
        )
        block = Paragraph(markup, style)
        _, height = block.wrap(width, HEIGHT)
        if y + height > HEIGHT - 45:
            raise ValueError(f"Text exceeds the page at {y + height:.0f} pt: {markup[:40]}")
        block.drawOn(self.c, x, HEIGHT - y - height)
        return y + height

    def begin(self, number, title):
        self.c.bookmarkPage(f"p{number}")
        self.c.addOutlineEntry(title, f"p{number}")
        self.label(LEFT, 37, "OpenFEMG", ITALIC, 10)
        self.label(RIGHT, 37, "Hardware methods, December 2026", ITALIC, 10, "right")
        self.rule(44)
        self.label(WIDTH / 2, HEIGHT - 29, str(number), BODY, 10, "center")

    def end(self, y):
        print(f"Page {self.c.getPageNumber()} ends at {y:.1f} pt")
        if y > HEIGHT - 45:
            raise ValueError("Page overflow")
        self.c.showPage()

    def heading(self, y, title):
        self.label(LEFT, y + 13, title, BOLD, 14)
        return y + 23

    def caption(self, y, label, body):
        return self.paragraph(y, f"<b>{label}.</b> {body}", size=9.6, leading=12)

    def columns(self, y, left, right, *, size=10.6, leading=13.7, gap=7):
        end = y
        for x, items in ((LEFT, left), (SECOND, right)):
            t = y
            for markup in items:
                t = self.paragraph(t, markup, x, COLUMN, size=size, leading=leading) + gap
            end = max(end, t - gap)
        return end

    def figure(self, y, drawing):
        x = (WIDTH - drawing.width) / 2
        renderPDF.draw(drawing, self.c, x, HEIGHT - y - drawing.height)
        return y + drawing.height

    def materials(self, y):
        rows, totals = parts()
        y = self.caption(
            y,
            "Table 1",
            "Components and estimated costs for the two configurations. Quantities refer to complete assemblies, including the disposable pads and the bench fixture.",
        )
        y += 7
        self.rule(y, thickness=0.85)
        split = LEFT + 119
        # The two grouped headings span right-aligned numeric columns.
        positions = [RIGHT - i for i in (176, 143, 98, 51, 3)]
        self.label(LEFT + 2, y + 22, "Component", BOLD, 9.6)
        self.label(split, y + 22, "Manufacturer or specification", BOLD, 9.6)
        self.label(RIGHT - 170, y + 10, "Quantity", BOLD, 9.5, "center")
        self.label(RIGHT - 65, y + 10, "Cost (€)", BOLD, 9.5, "center")
        self.rule(y + 14, RIGHT - 204, RIGHT - 138, 0.35)
        self.rule(y + 14, RIGHT - 132, RIGHT, 0.35)
        for x, title in zip(positions, ("1 ch.", "2 ch.", "Unit", "1 ch.", "2 ch."), strict=True):
            self.label(x, y + 24, title, BOLD, 9.3, "right")
        y += 29
        self.rule(y)
        y += 4
        row_h = 15.3
        for name, spec, q1, q2, unit, one, two, url in rows:
            self.label(LEFT + 2, y + 10, name, BODY, 9.6)
            if stringWidth(name, BODY, 9.6) > split - LEFT - 5:
                raise ValueError(f"Component label too long: {name}")
            if url:
                spec = f'<link href="{escape(url)}">{escape(spec)}</link>'
            if (
                self.paragraph(
                    y + 0.6, spec, split, SPAN - 119 - 207, size=9.6, leading=11.4, left=True
                )
                > y + row_h
            ):
                raise ValueError(f"Specification too long: {name}")
            for x, number in zip(positions, (q1, q2, unit, one, two), strict=True):
                self.label(x, y + 10, number, BODY, 9.6, "right")
            y += row_h
        self.rule(y)
        self.label(LEFT + 2, y + 13, "Estimated total", BOLD, 9.8)
        for x, total in zip(positions[-2:], totals, strict=True):
            self.label(x, y + 13, f"{total:.2f}", BOLD, 9.8, "right")
        self.rule(y + 19, thickness=0.85)
        extra = totals[1] - totals[0]
        return self.paragraph(
            y + 25,
            "<i>Note.</i> Prices are rounded Spanish retail estimates with VAT, or allowances for generic parts. "
            f"The additional channel costs €{extra:.2f} for the sensor, adapter and lead. "
            "One wire allowance covers three conductors per sensor and four for the radio. "
            "The 2.54 mm dimension denotes contact pitch. The divider uses one resistor of each value. "
            "Delivery, tools and the host computer are excluded. Linked specifications identify example products.",
            size=9.3,
            leading=11.7,
        )


def introduction(p):
    p.begin(1, "Design and bill of materials")
    p.label(WIDTH / 2, 82, "A battery-powered interface for surface", BOLD, 22, "center")
    p.label(WIDTH / 2, 107, "electromyography with OpenFEMG", BOLD, 22, "center")
    p.label(WIDTH / 2, 132, AUTHOR, ITALIC, 11.8, "center")
    y = p.paragraph(
        151,
        "<b>Abstract.</b> This protocol describes the assembly and bench verification of a portable interface "
        "for one or two channels of surface electromyography (sEMG). The UNO R3 samples the envelope output "
        "of each MyoWare 2.0 sensor at a nominal 50 Hz and transmits the readings by Bluetooth Low Energy "
        "(BLE). A test voltage applied before sensor installation allows the operator to check the supply, "
        "channel order and data link independently of muscle activity.",
        LEFT + 17,
        SPAN - 34,
        size=10.4,
        leading=13.2,
    )
    y = p.heading(y + 14, "1.  Design and scope")
    y = p.columns(
        y,
        [
            (
                "The sensor amplifies, rectifies and smooths the potential difference at its inputs [1]. "
                "The controller reads this analogue envelope (ENV) on A0 and, for the second channel, A3. "
                "The 10-bit converter reports counts from 0 to 1023. The raw EMG waveform is unavailable."
            ),
            (
                "A 9 V battery supplies the sensor unit. The computer receives the data wirelessly. "
                "Figure 2 identifies every connection in the assembled circuit."
            ),
        ],
        [
            (
                "<b>Electrical safety.</b> Test the unit with no person connected. Remove the electrode leads before "
                "attaching USB, a charger, a programmer or any wired instrument [2,3]. Unplug the battery before rewiring."
            ),
            (
                "The prototype has no medical electrical safety certification. Battery operation alone cannot establish "
                "safety. Human use requires a separate qualified assessment of the circuit and electrode placement."
            ),
        ],
        size=10.25,
        leading=12.9,
        gap=5,
    )
    y = p.materials(y + 16)
    p.end(y)


def bench(p):
    p.begin(2, "Firmware and bench verification")
    y = p.heading(58, "2.  Firmware and bench verification")
    y = p.paragraph(
        y,
        "Use a multimeter, a computer with BLE support and a solderless breadboard. Keep the sensors and leads "
        "disconnected throughout this procedure. The example readings below are expected values for a test input.",
    )
    y = p.columns(
        y + 12,
        [
            (
                "<b>1. Identify the radio.</b> Select a BLE serial bridge rated for a 5 V supply and 3.3 V logic. "
                "Check the advertised name and verify notifications on characteristic FFE1, normally under service FFE0. "
                "The prototype advertised as HC-05. A conventional Bluetooth Classic HC-05 cannot deliver these BLE notifications."
            ),
        ],
        [
            (
                "<b>2. Program the controller.</b> Connect only the UNO to the PC by USB. In Arduino IDE, install Arduino AVR Boards "
                "and select the Uno and its port. In the firmware directory, open <i>OpenFEMG/OpenFEMG.ino</i>. "
                "Set OPENFEMG_CHANNELS to 1 "
                "and match kBaud to the radio data rate (default 38,400 bit/s, 8N1). Verify, upload and disconnect USB."
            ),
        ],
    )
    y = p.figure(y + 15, bench_circuit())
    y = p.caption(
        y + 8,
        "Figure 1",
        "Bench connections. (a) A linear potentiometer supplies a known range of voltages in place of a sensor. "
        "(b) The radio transmits to D2. The divider reduces the high level from D3 before it reaches RXD. "
        "Both circuits use the same regulated 5 V and ground rails.",
    )
    y = p.columns(
        y + 15,
        [
            (
                "<b>3. Wire the test input.</b> Route the controller’s 5V and GND terminals to separate breadboard rails [4]. "
                "Check for breaks along each rail. Connect the outer terminals of RV1 to the rails and the wiper to A0. "
                "Leave A3 unused for the first test."
            ),
            (
                "<b>4. Check the divider.</b> Connect the radio supply, ground and TXD as shown in Fig. 1b. Connect D3 to R1 and "
                "the far side of R1 to R2. Return R2 to GND. Leave RXD disconnected until the voltage has been checked."
            ),
            (
                "Check rail separation, battery polarity and switch operation. Plug the switched battery lead into the centre-positive "
                "barrel jack [5]. Switch on. Measure the regulated rail and the idle voltage at the junction of R1 and R2. "
                "With D3 high, the expected voltage is"
            ),
            "<i>V</i><sub>RX</sub> = 5 V × R2 / (R1 + R2) = 3.33 V.",
            (
                "Disconnect the battery, attach RXD to the junction and restore battery power. Never connect the 5 V output of D3 directly to RXD. "
                "Leave D0 and D1 free. The sketch transmits its readings through D3, so the USB serial monitor will be silent."
            ),
        ],
        [
            (
                "<b>5. Connect the receiver.</b> Install the desktop application as described in README.md. Close the BLE browser "
                "and power only the intended bridge. From the project directory, run"
            ),
            '<font name="Courier" size="8.6">python -m app.main --source ble --no-camera</font>',
            (
                "For a different name, append the case-sensitive filter <i>--ble-name HMSoft</i> or the corresponding name. "
                "Choose <i>1 sensor (512)</i>. Assign channel 1 to one side and disable the other."
            ),
            (
                "<b>6. Sweep the input.</b> Rotate RV1 slowly. Check readings near 0, 512 and 1023. Record a sweep, export the CSV "
                "and inspect the values. Disconnect and restore the battery to check reconnection."
            ),
            (
                "<b>7. Check the second input.</b> For two channels, repeat step 2 with OPENFEMG_CHANNELS set to 2. "
                "Choose <i>2 sensors (512,430)</i>. Test A0 while A3 is grounded, power down and interchange the test inputs. "
                "Only the driven channel should vary. Disconnect the battery, then remove RV1 and all temporary ground links "
                "before connecting either ENV output."
            ),
        ],
        size=10.4,
        leading=13.3,
        gap=7,
    )
    p.end(y)


def assembly(p):
    p.begin(3, "Sensor assembly and checks")
    y = p.heading(58, "3.  Sensor assembly")
    y = p.columns(
        y,
        [
            (
                "<b>8. Prepare the sensor headers.</b> Disconnect the battery and USB cable. Solder a three-pin header to the marked "
                "VIN, GND and ENV holes on each sensor. Check for bridges and loose joints. Leave RAW and RECT open. The pad "
                "marked E is an electrode input, distinct from ENV [2]."
            ),
            (
                "<b>9. Transfer the wiring.</b> Align the terminal shield with the UNO headers. Check continuity between each terminal "
                "and its pin. Form separate 5 V and GND buses on the shield and transfer the radio and divider from the breadboard."
            ),
            (
                "Label the two harnesses. Connect each sensor VIN to the regulated 5V terminal and GND to common ground. "
                "<b>Never supply the sensors from the UNO VIN pin or the 9 V battery.</b> Route ENV1 to A0 and ENV2 to A3 (Fig. 2)."
            ),
        ],
        [
            (
                "<b>10. Check each lead.</b> Seat a Cable Shield on the electrode side of each sensor, matching MID, END and REF. "
                "On each detached cable, verify continuity from plug to contacts. Tip corresponds to MID, ring to END and sleeve "
                "to REF [1]. Use one dedicated lead per shield. Do not rely on wire colour. Confirm that each plug seats fully, "
                "then remove it before the electrical tests."
            ),
            (
                "<b>11. Fit the enclosure.</b> Secure the boards on insulating spacers. Keep analogue wiring short and clear of "
                "the antenna. Insulate exposed joints, provide strain relief and secure the battery. Fit the switch in its "
                "positive lead. Leave the power plug accessible."
            ),
            (
                "<b>12. Repeat the checks.</b> Leave all electrode leads unplugged. Inspect for shorts and stray strands. With the "
                "battery connected, repeat the supply and radio tests. Disconnect power if any part heats up."
            ),
        ],
        size=10.5,
        leading=13.5,
    )
    y = p.heading(y + 15, "4.  Verification criteria and limitations")
    y = p.paragraph(
        y,
        "Record the firmware settings, rail voltage, sample count, elapsed time, channel order and reconnect result. "
        "If a channel fails, unplug the battery and remove the sensor outputs before repeating the voltage sweep. "
        "Floating sensor inputs can produce a fluctuating trace without a physiological signal.",
    )
    y = p.caption(
        y + 12, "Table 2", "Expected bench observations and checks when the result differs."
    )
    y += 7
    p.rule(y, thickness=0.85)
    for x, label in (
        (LEFT + 2, "Test"),
        (LEFT + 96, "Expected observation"),
        (LEFT + 291, "Check if absent"),
    ):
        p.label(x, y + 12, label, BOLD, 9.7)
    y += 17
    p.rule(y)
    for label, expected, check in [
        (
            "Supply",
            "Approximately 5 V on the regulated rail",
            "Battery under load, polarity and switch",
        ),
        ("Divider", "Approximately 3.33 V at idle", "R1, R2 and the common ground"),
        ("Discovery", "One matching BLE peripheral", "Name filter and BLE permissions"),
        ("Input sweep", "Only the driven channel changes", "A0/A3 wiring and channel assignments"),
        (
            "Reception",
            "About 50 rows/s in either configuration",
            "FFE1, UART rate and packet format",
        ),
        (
            "Power cycle",
            "Loss of link followed by reconnection",
            "Other BLE clients and battery contacts",
        ),
    ]:
        for x, value, max_width in (
            (LEFT + 2, label, 89),
            (LEFT + 96, expected, 191),
            (LEFT + 291, check, SPAN - 292),
        ):
            if stringWidth(value, BODY, 9.5) > max_width:
                raise ValueError(value)
            p.label(x, y + 12, value, BODY, 9.5)
        y += 16
    p.rule(y + 2, thickness=0.85)
    y = p.paragraph(
        y + 11,
        "The sketch reads A0 every 20 ms and, in two-channel mode, reads A3 immediately afterwards. "
        "Each newline-terminated record contains a single count "
        "or two comma-separated counts. The firmware does not send sequence numbers or device timestamps. Host arrival "
        "times include radio and scheduling jitter.",
        size=10.3,
        leading=13,
    )
    y = p.paragraph(
        y + 6,
        "To estimate the received rate over a continuous sweep, divide the number of intervals between samples "
        "by the elapsed time between the first and last rows. For example, 501 rows spanning 10.0 s give "
        "(501 − 1) / 10.0 = 50 rows/s. A matching mean rate cannot rule out individual losses. "
        "These checks cover the electronics and data path only.",
        size=10.3,
        leading=13,
    )
    y = p.heading(y + 13, "References")
    references = [
        (
            "Advancer Technologies.",
            "MyoWare 2.0 technical specifications",
            "Sensor supply, envelope and Cable Shield connections.",
            "https://myoware.com/products/technical-specifications/",
        ),
        (
            "SparkFun Electronics.",
            "Getting started with the MyoWare 2.0 Muscle Sensor ecosystem",
            "Power isolation and solder pads.",
            "https://learn.sparkfun.com/tutorials/getting-started-with-the-myoware-20-muscle-sensor-ecosystem/all?print=1",
        ),
        (
            "Advancer Technologies.",
            "MyoWare 2.0 advanced guide",
            "Sensor outputs, safety precautions and accessories.",
            "https://myoware.com/wp-content/uploads/2022/03/MyoWare_v2_AdvancedGuide-Updated.pdf",
        ),
        (
            "Arduino.",
            "UNO R3 full pinout (A000066)",
            "Controller terminals and analogue input assignments.",
            "https://docs.arduino.cc/static/c57a658e0f7afad334f6f73e82dfd83d/A000066-full-pinout.pdf",
        ),
        (
            "Arduino.",
            "What power supply can I use with my Arduino board?",
            "Barrel jack polarity and DC input.",
            "https://support.arduino.cc/hc/en-us/articles/360018922259-What-power-supply-can-I-use-with-my-Arduino-board",
        ),
    ]
    for i, (author, title, topic, link) in enumerate(references, 1):
        p.label(LEFT, y + 8.8, f"[{i}]", BODY, 9.4)
        punctuation = "" if title.endswith("?") else "."
        y = (
            p.paragraph(
                y,
                f'{author} <link href="{link}"><i>{title}</i></link>{punctuation} {topic}',
                LEFT + 17,
                SPAN - 17,
                size=9.3,
                leading=11.6,
                left=True,
            )
            + 3
        )
    p.end(y)


def schematic(p):
    p.begin(4, "Complete circuit diagram")
    y = p.heading(58, "5.  Complete circuit diagram")
    y = p.paragraph(
        y,
        "The drawing shows electrical connections. Locate each pin by its printed label. The switch is shown open. "
        "USB, the test potentiometer and the temporary ground links are absent from the assembled unit.",
        size=10.4,
        leading=13,
    )
    drawing = complete_circuit()
    write_svg(drawing, DOCS / "images" / "wiring.svg")
    y = p.figure(y + 12, drawing)
    y = p.caption(
        y + 10,
        "Figure 2",
        "Two-channel assembly. J1 is the UNO barrel jack. J2 and J3 connect the sensor headers to the terminal shield. "
        "Each Cable Shield connects a separate three-contact lead. For one channel, omit J3, M2, X2 and W2 with its three pads, "
        "leave A3 open and select the single-channel firmware. REF remains on its own sensor input.",
    )
    p.end(y)


def main():
    OUT.parent.mkdir(exist_ok=True, parents=True)
    paper = Paper()
    introduction(paper)
    bench(paper)
    assembly(paper)
    schematic(paper)
    paper.c.save()
    copyfile(OUT, DOCS / OUT.name)


if __name__ == "__main__":
    main()
