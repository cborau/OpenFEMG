"""Vector schematics for the printable protocol and the GitHub hardware page.

All coordinates are in points from the upper left. Terminal positions show
electrical connectivity, not the physical order of the pins on a particular PCB.
"""

import itertools
from pathlib import Path

import reportlab
from reportlab.graphics import renderSVG
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

INK = HexColor("#111111")
GREY = HexColor("#535353")
FONTS = Path(reportlab.__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("Vera", str(FONTS / "Vera.ttf")))
pdfmetrics.registerFont(TTFont("Vera-Bold", str(FONTS / "VeraBd.ttf")))


class Diagram:
    def __init__(self, width, height):
        self.height = height
        self.drawing = Drawing(width, height)
        # Preserve legibility on both light and dark repository backgrounds.
        self.drawing.add(Rect(0, 0, width, height, fillColor=white, strokeColor=None))

    def wire(self, *points, weight=0.95, color=INK, dash=None):
        for (x1, y1), (x2, y2) in itertools.pairwise(points):
            self.drawing.add(
                Line(
                    x1,
                    self.height - y1,
                    x2,
                    self.height - y2,
                    strokeWidth=weight,
                    strokeColor=color,
                    strokeDashArray=dash,
                )
            )

    def text(self, x, y, value, size=8.5, anchor="middle", *, bold=False, color=INK):
        self.drawing.add(
            String(
                x,
                self.height - y,
                value,
                fontName="Vera-Bold" if bold else "Vera",
                fontSize=size,
                textAnchor=anchor,
                fillColor=color,
            )
        )

    def box(self, x, y, width, height, *, dash=None, weight=0.9, color=INK):
        self.drawing.add(
            Rect(
                x,
                self.height - y - height,
                width,
                height,
                fillColor=white,
                strokeWidth=weight,
                strokeColor=color,
                strokeDashArray=dash,
            )
        )

    def node(self, x, y, radius=2.1, *, open_pin=False):
        self.drawing.add(
            Circle(
                x,
                self.height - y,
                radius,
                fillColor=white if open_pin else INK,
                strokeWidth=0.85,
                strokeColor=INK,
            )
        )

    def arrow(self, x, y, direction):
        delta = {"right": (-6, 0), "left": (6, 0), "up": (0, 6), "down": (0, -6)}
        dx, dy = delta[direction]
        self.drawing.add(
            Polygon(
                [
                    x,
                    self.height - y,
                    x + dx + dy * 0.39,
                    self.height - y - dy + dx * 0.39,
                    x + dx - dy * 0.39,
                    self.height - y - dy - dx * 0.39,
                ],
                strokeColor=None,
                fillColor=INK,
            )
        )

    def crossing(self, x, y):
        """A continuous vertical conductor, with a white break in the horizontal."""
        self.wire((x, y - 3), (x, y + 3), weight=6, color=white)
        self.wire((x, y - 4), (x, y + 4))

    def horizontal_resistor(self, x, y, length, label):
        self.box(x, y - 3.4, length, 6.8)
        self.text(x + length / 2, y - 8, label, 8.2)

    def vertical_resistor(self, x, y, length, label):
        self.box(x - 3.4, y, 6.8, length)
        self.text(x + 9, y + length / 2 + 3, label, 8.2, "start")

    def divider(self, x1, x2, y, x_mid, ground_y):
        self.wire((x1, y), (x2, y))
        self.wire((x_mid, y), (x_mid, ground_y))
        self.horizontal_resistor((x1 + x_mid) / 2 - 12, y, 24, "R1   1 kΩ")
        self.vertical_resistor(x_mid, y + 10, ground_y - y - 20, "R2   2 kΩ")
        self.node(x_mid, y)
        self.node(x_mid, ground_y)
        self.arrow(x2 - 3, y, "right")


def complete_circuit():
    """Two independent sensor chains share only the supply buses and controller."""
    d = Diagram(500, 612)
    # Conventions and external host. The dashed radio path has no wired return.
    d.wire((5, 17), (39, 17))
    d.wire((22, 7), (22, 27))
    d.node(22, 17)
    d.text(45, 20, "Junction", 8.6, "start")
    d.wire((94, 17), (128, 17))
    d.wire((111, 7), (111, 27))
    d.crossing(111, 17)
    d.text(133, 20, "No junction", 8.6, "start")
    d.node(210, 17, 2.4, open_pin=True)
    d.text(221, 20, "Terminal", 8.6, "start")
    d.text(4, 44, "Sensing circuit inside the dashed boundary", 8.6, "start", color=GREY)
    d.box(367, 2, 128, 34)
    d.text(431, 16, "PC running OpenFEMG", 9, bold=True)
    d.text(431, 28, "Bluetooth LE receiver", 8.2)
    d.box(1, 63, 498, 449, weight=0.65, dash=[5, 3], color=GREY)
    d.wire((434, 90), (434, 36), dash=[2.5, 2])
    d.arrow(434, 37, "up")
    d.text(424, 51, "BLE notifications on FFE1", 8.3, "end")
    d.text(424, 75, "Wireless link", 8.1, "end")

    # Power enters via the DC jack. The two wires are kept separate from 5V.
    d.wire((31, 139), (31, 124), (71, 124))
    d.wire((92, 124), (128, 124))
    d.wire((31, 146), (31, 159), (128, 159))
    d.wire((21, 139), (41, 139), weight=1.6)
    d.wire((25, 146), (37, 146), weight=1.6)
    d.text(45, 137, "+", 9, bold=True)
    d.text(45, 151, "−", 9, bold=True)
    d.wire((71, 124), (91, 114))
    for x in (71, 92):
        d.node(x, 124, 1.9, open_pin=True)
    d.text(80, 106, "S1", 8.7, bold=True)
    d.text(70, 179, "B1   9 V battery", 9, bold=True)
    d.text(70, 191, "Snap lead to J1", 8.5)
    d.text(70, 203, "Centre positive", 8.5)

    # A shield carries the Uno pins to terminals. TX is shifted before RXD.
    d.box(128, 90, 128, 164)
    d.text(192, 104, "U1   UNO R3", 10, bold=True)
    d.text(136, 127, "J1  Centre", 8.6, "start")
    d.text(136, 162, "J1  Sleeve", 8.6, "start")
    for y, name in ((124, "5V"), (159, "D2  (RX)"), (194, "D3  (TX)"), (236, "GND")):
        d.text(248, y + 3, name, 8.5, "end")
        d.node(256, y, 2, open_pin=True)
    for y in (124, 159):
        d.node(128, y, 2, open_pin=True)
    d.text(138, 197, "Screw terminal", 8.1, "start", color=GREY)
    d.text(138, 208, "shield", 8.1, "start", color=GREY)
    for x, name in ((159, "A0"), (211, "A3")):
        d.text(x, 246, name, 8.7, bold=True)
        d.node(x, 254, 2, open_pin=True)

    d.box(395, 90, 80, 164)
    d.text(435, 104, "U2   BLE UART", 8.6, bold=True)
    for y, name in ((124, "VCC  (5 V)"), (159, "TXD"), (194, "RXD"), (236, "GND")):
        d.text(403, y + 3, name, 8.5, "start")
        d.node(395, y, 2, open_pin=True)
    d.text(435, 216, "3.3 V logic", 8.2, color=GREY)
    for y in (124, 159, 236):
        d.wire((258, y), (393, y))
    d.arrow(260, 159, "left")
    d.divider(258, 393, 194, 327, 236)
    d.wire((271, 124), (271, 77), (12, 77), (12, 294), (309, 294))
    d.node(271, 124)
    d.text(275, 114, "Regulated 5 V", 8.5, "start")
    d.text(326, 151, "UART", 8.2)
    d.text(76, 288, "+5 V", 8.6, bold=True)
    d.wire((382, 236), (382, 318))
    d.wire((174, 318), (427, 318))
    d.node(382, 236)
    d.node(382, 318)
    d.text(246, 312, "Common GND", 8.6, bold=True)
    d.node(56, 294)

    # The signal wires cross but do not join the common rails.
    for channel, center, adc_x, adc in ((1, 115, 159, "A0"), (2, 368, 211, "A3")):
        d.wire((adc_x, 256), (adc_x, 271), (center, 271), (center, 350))
        d.arrow(center, 278, "up")
        d.text(
            center + (-13 if channel == 1 else 25),
            268,
            f"ENV{channel} to {adc}",
            8.2,
            "end" if channel == 1 else "start",
        )
        d.wire((center - 59, 294), (center - 59, 350))
        d.wire((center + 59, 318), (center + 59, 350))
        d.text(center - 71, 341, f"J{channel + 1}", 8.2, "end", bold=True)
        for x in (center - 59, center, center + 59):
            d.node(x, 338, 2.1, open_pin=True)
        d.box(center - 86, 350, 172, 73)
        d.text(center, 389, f"M{channel}   MyoWare 2.0", 10, bold=True)
        d.box(center - 86, 453, 172, 42)
        d.text(center, 468, f"X{channel}   Cable Shield", 9.4, bold=True)
        for dx, pin, electrode, plug in (
            (-59, "VIN", "MID", "Tip"),
            (0, "ENV", "END", "Ring"),
            (59, "GND", "REF", "Sleeve"),
        ):
            x = center + dx
            d.text(x, 363, pin)
            d.text(x, 414, electrode)
            d.wire((x, 423), (x, 453))
            d.node(x, 438, 2.5, open_pin=True)
            d.text(x, 486, plug)
            d.wire((x, 495), (x, 570))
            d.node(x, 570, 8, open_pin=True)
            d.node(x, 570, 3, open_pin=True)
            d.text(x, 593, electrode, 8.3)
        d.text(center - 29.5, 441, "Snap", 7.7, color=GREY)
        d.text(center + 29.5, 441, "Snap", 7.7, color=GREY)
        d.text(center - 29.5, 535, f"W{channel}", 8.5, bold=True)
        d.text(center + 29.5, 535, "3.5 mm", 8.1)
        d.text(center + 29.5, 546, "TRS", 8.1)
        d.text(center, 608, f"Channel {channel} electrode contacts", 8.8, bold=True)
    d.crossing(115, 294)
    d.crossing(309, 318)
    d.crossing(368, 318)
    return d.drawing


def bench_circuit():
    """Test fixture used before any sensor board is connected."""
    d = Diagram(490, 146)
    d.text(5, 11, "(a)   Bench input", 9.5, "start", bold=True)
    d.text(211, 11, "(b)   Serial interface", 9.5, "start", bold=True)
    d.wire((45, 28), (45, 118))
    d.vertical_resistor(45, 51, 43, "")
    d.text(45, 25, "+5 V", 8.5, bold=True)
    d.text(34, 66, "RV1", 8.5, "end", bold=True)
    d.text(34, 79, "10 kΩ", 8.3, "end")
    d.wire((51, 72), (113, 72))
    d.arrow(50, 72, "left")
    d.text(84, 64, "Wiper", 8.4)
    d.node(113, 72, 2.2, open_pin=True)
    d.text(121, 75, "A0 or A3", 8.6, "start")
    d.wire((34, 118), (56, 118))
    d.wire((38, 122), (52, 122))
    d.wire((42, 126), (48, 126))
    d.text(45, 139, "GND", 8.4, bold=True)
    d.text(237, 29, "UNO R3", 9, bold=True)
    d.text(447, 29, "BLE UART", 9, bold=True)
    for y, src, target in (
        (45, "5V", "VCC"),
        (68, "D2 (RX)", "TXD"),
        (94, "D3 (TX)", "RXD"),
        (136, "GND", "GND"),
    ):
        d.text(263, y + 3, src, 8.5, "end")
        d.text(416, y + 3, target, 8.5, "start")
        if y != 94:
            d.wire((271, y), (408, y))
        d.node(270, y, 1.9, open_pin=True)
        d.node(409, y, 1.9, open_pin=True)
    d.arrow(276, 68, "left")
    d.divider(272, 407, 94, 347, 136)
    return d.drawing


def write_svg(figure, path):
    svg = renderSVG.drawToString(figure)
    # ReportLab closes line paths by retracing them, which fills the radio dashes.
    svg = svg.replace(' Z" style="stroke:', '" style="stroke:')
    svg = svg.replace("<title>...</title>", "<title>OpenFEMG two-channel wiring diagram</title>")
    svg = svg.replace(
        "<desc>...</desc>",
        "<desc>Two MyoWare sensors feed A0 and A3. "
        "A battery and a BLE bridge keep the sensor unit separate from the PC.</desc>",
    )
    svg = svg.replace("font-family: Vera;", "font-family: DejaVu Sans, Arial, sans-serif;")
    svg = svg.replace(
        "font-family: Vera-Bold;", "font-family: DejaVu Sans, Arial, sans-serif; font-weight: bold;"
    )
    svg = svg.replace(
        'width="500" height="612" preserveAspectRatio',
        'width="1000" height="1224" preserveAspectRatio',
    )
    path.write_text(svg, encoding="utf-8")
