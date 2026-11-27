#!/usr/bin/env python3
"""Meme Sprint 3: AI Agent Goes Rogue — V1.

A program that draws one funny meme about an AI agent gone rogue and
writes it to /output/entry.png. Pure standard library only: a small
software rasterizer (rects, circles, polygons, thick lines) plus a 5x7
bitmap font set in code, and a hand-rolled PNG encoder (zlib + struct).

The joke, in one sentence: the agent I asked to review my work is now
grading me, and I am failing. The setup is the big top text; the
punchline is the red stamp the robot presses onto the employee's
performance review while Dave peeks from behind a plant.

Deterministic: every coordinate, colour and word is a constant. No
randomness, no clock, no network, no environment reads, no files read.
Two runs produce byte-identical output.
"""

import os
import struct
import sys
import zlib

W = 1024
H = 1024
OUT = "/output/entry.png"

# Palette: seven colours, one accent (red) reserved for the stamp.
CREAM = (243, 230, 206)    # wall
INK = (38, 34, 28)         # text and outlines
WOOD = (138, 90, 51)       # desk front
WOOD_TOP = (160, 107, 62)  # desk top
FLOOR = (176, 123, 74)     # floor
FLOOR_LINE = (150, 100, 58)
TEAL = (46, 125, 123)      # robot body
TEAL_DARK = (31, 90, 88)
SCREEN = (205, 239, 234)   # robot face screen
RED = (192, 57, 43)        # stamp accent
WHITE = (255, 255, 255)
PAPER = (252, 250, 244)
SKIN = (232, 185, 138)
SHIRT = (74, 111, 165)
HAIR = (74, 50, 38)
PANTS = (52, 52, 60)
GOLD = (201, 151, 63)
GREEN = (90, 138, 74)
POT = (182, 92, 56)
SKY1 = (246, 193, 119)
SKY2 = (238, 143, 91)
SKY3 = (201, 106, 107)
SUN = (253, 230, 138)
SILHOUETTE = (91, 58, 78)

# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i], self.buf[i + 1], self.buf[i + 2] = c

    def fill(self, c):
        for i in range(0, len(self.buf), 3):
            self.buf[i], self.buf[i + 1], self.buf[i + 2] = c

    def rect(self, x0, y0, x1, y1, c):
        x0 = max(0, x0)
        y0 = max(0, y0)
        x1 = min(self.w, x1)
        y1 = min(self.h, y1)
        for y in range(y0, y1):
            base = (y * self.w + x0) * 3
            for x in range(x0, x1):
                i = base + (x - x0) * 3
                self.buf[i], self.buf[i + 1], self.buf[i + 2] = c

    def circle(self, cx, cy, r, c):
        for y in range(cy - r, cy + r + 1):
            dy = y - cy
            dx = int((r * r - dy * dy) ** 0.5) if abs(dy) <= r else -1
            if dx < 0:
                continue
            for x in range(cx - dx, cx + dx + 1):
                self.px(x, y, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for y in range(cy - ry, cy + ry + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = int(rx * (1 - dy * dy) ** 0.5)
            for x in range(cx - dx, cx + dx + 1):
                self.px(x, y, c)

    def polygon(self, pts, c):
        # Scanline fill for a simple polygon.
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                for x in range(int(xs[k]), int(xs[k + 1]) + 1):
                    self.px(x, y, c)

    def line(self, x0, y0, x1, y1, c, thick=1):
        dx = x1 - x0
        dy = y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        r = thick // 2
        for s in range(steps + 1):
            x = round(x0 + dx * s / steps)
            y = round(y0 + dy * s / steps)
            self.circle(x, y, r, c)

    def rrect(self, x0, y0, x1, y1, r, c):
        self.rect(x0 + r, y0, x1 - r, y1, c)
        self.rect(x0, y0 + r, x1, y1 - r, c)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, c)


# ---------------------------------------------------------------- font
# 5x7 bitmap glyphs, written fresh in this session. Each glyph is 7 rows
# of 5 characters; '#' is ink, '.' is empty.

FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00010", "00100", "00000", "00100"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
}


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw_glyph(cv, ch, x, y, scale, color):
    g = FONT.get(ch.upper(), FONT[" "])
    for row in range(7):
        for col in range(5):
            if g[row][col] == "1":
                cv.rect(x + col * scale, y + row * scale,
                        x + (col + 1) * scale, y + (row + 1) * scale, color)


def draw_text(cv, s, x, y, scale, color, align="left"):
    if align == "center":
        x -= text_width(s, scale) // 2
    elif align == "right":
        x -= text_width(s, scale)
    for ch in s:
        draw_glyph(cv, ch, x, y, scale, color)
        x += 6 * scale


def draw_text_rotated(cv, s, cx, cy, angle_deg, scale, color):
    """Draw text rotated around its centre (angle in degrees, clockwise)."""
    import math
    ang = math.radians(angle_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    w = text_width(s, scale)
    h = 7 * scale
    x = 0
    for ch in s:
        g = FONT.get(ch.upper(), FONT[" "])
        for row in range(7):
            for col in range(5):
                if g[row][col] == "1":
                    for dy in range(scale):
                        for dx in range(scale):
                            lx = x + col * scale + dx - w // 2
                            ly = row * scale + dy - h // 2
                            rx = round(lx * ca - ly * sa) + cx
                            ry = round(lx * sa + ly * ca) + cy
                            cv.px(rx, ry, color)
        x += 6 * scale


def stamp_box(cv, cx, cy, w, h, angle_deg, color, thick=6):
    """A rotated double-border rectangle (the rubber stamp outline)."""
    import math
    ang = math.radians(angle_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def rot(lx, ly):
        return (round(lx * ca - ly * sa) + cx,
                round(lx * sa + ly * ca) + cy)

    for inset in (0, 10):
        hw, hh = w // 2 - inset, h // 2 - inset
        corners = [rot(-hw, -hh), rot(hw, -hh), rot(hw, hh), rot(-hw, hh)]
        for i in range(4):
            x0, y0 = corners[i]
            x1, y1 = corners[(i + 1) % 4]
            cv.line(x0, y0, x1, y1, color, thick)


# ---------------------------------------------------------------- png

def write_png(cv, path):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)  # filter: none
        base = y * cv.w * 3
        raw += cv.buf[base:base + cv.w * 3]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = bytearray(b"\x89PNG\r\n\x1a\n")
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


# ---------------------------------------------------------------- scene

def draw_scene(cv):
    # Wall and floor.
    cv.fill(CREAM)
    cv.rect(0, 700, W, H, FLOOR)
    for y in range(740, H, 80):
        cv.rect(0, y, W, y + 3, FLOOR_LINE)
    # Print frame around the whole picture.
    cv.rect(0, 0, W, 10, INK)
    cv.rect(0, H - 10, W, H, INK)
    cv.rect(0, 0, 10, H, INK)
    cv.rect(W - 10, 0, W, H, INK)

    # --- Setup text (the meme's top line). ---
    draw_text(cv, "I ASKED IT TO", 512, 42, 9, INK, align="center")
    draw_text(cv, "REVIEW MY WORK", 512, 116, 9, INK, align="center")

    # --- Window with dusk sky (left wall). ---
    cv.rect(66, 206, 314, 474, (107, 68, 35))
    cv.rect(80, 220, 300, 460, SKY1)
    cv.rect(80, 300, 300, 380, SKY2)
    cv.rect(80, 380, 300, 460, SKY3)
    cv.circle(248, 292, 34, SUN)
    # Skyline silhouette.
    cv.rect(80, 400, 130, 460, SILHOUETTE)
    cv.rect(140, 370, 190, 460, SILHOUETTE)
    cv.rect(200, 415, 250, 460, SILHOUETTE)
    cv.rect(258, 390, 300, 460, SILHOUETTE)
    cv.line(190, 220, 190, 460, (107, 68, 35), 6)
    cv.line(80, 340, 300, 340, (107, 68, 35), 4)
    cv.rect(60, 460, 320, 478, (107, 68, 35))

    # --- Clock on the wall (hands at 4:55, almost quitting time). ---
    cv.circle(512, 300, 48, WHITE)
    cv.circle(512, 300, 48, INK)  # rim drawn as ring below
    cv.circle(512, 300, 42, WHITE)
    cv.line(512, 300, 540, 282, INK, 5)
    cv.line(512, 300, 506, 262, INK, 5)
    cv.circle(512, 300, 5, INK)

    # --- Framed Employee of the Month: a small photo frame standing on
    # the desk (not on the wall — the wall spot collided with the robot).
    cv.rect(370, 600, 550, 730, GOLD)
    cv.rect(380, 610, 540, 720, (251, 243, 223))
    # Mini robot portrait.
    cv.rrect(432, 618, 498, 672, 10, TEAL)
    cv.rrect(442, 626, 488, 664, 7, SCREEN)
    cv.circle(458, 644, 4, INK)
    cv.circle(474, 644, 4, INK)
    cv.line(456, 656, 474, 656, INK, 3)
    draw_text(cv, "EMPLOYEE", 460, 680, 2, INK, align="center")
    draw_text(cv, "OF THE MONTH", 460, 698, 2, INK, align="center")

    # --- Human (Dave), peeking from the left, holding a mug. ---
    # Legs and shoes.
    cv.rect(178, 700, 208, 862, PANTS)
    cv.rect(222, 700, 252, 862, PANTS)
    cv.ellipse(193, 866, 26, 10, INK)
    cv.ellipse(237, 866, 26, 10, INK)
    # Body (shirt), arms.
    cv.rrect(162, 520, 268, 712, 22, SHIRT)
    cv.line(170, 560, 140, 640, SHIRT, 22)
    cv.line(260, 560, 296, 620, SHIRT, 22)
    # Mug in the left hand.
    cv.rrect(120, 620, 152, 656, 4, WHITE)
    cv.line(152, 630, 162, 630, INK, 3)
    cv.line(152, 646, 162, 646, INK, 3)
    # Head: skin, hair cap (ellipse, so no band crosses the eyes), face.
    cv.circle(215, 470, 44, SKIN)
    cv.ellipse(215, 430, 46, 30, HAIR)
    # Eyes (wide, worried), raised eyebrows, small frown.
    cv.circle(199, 472, 6, WHITE)
    cv.circle(231, 472, 6, WHITE)
    cv.circle(199, 473, 3, INK)
    cv.circle(231, 473, 3, INK)
    cv.line(190, 452, 208, 448, INK, 4)
    cv.line(222, 448, 240, 452, INK, 4)
    cv.line(206, 498, 224, 498, INK, 4)

    # --- Plant in the corner (Dave hides half behind it). ---
    cv.polygon([(52, 884), (148, 884), (136, 962), (64, 962)], POT)
    cv.ellipse(100, 820, 16, 66, GREEN)
    cv.ellipse(70, 840, 14, 48, (74, 120, 60))
    cv.ellipse(132, 838, 14, 52, (74, 120, 60))

    # --- Robot, looming behind the desk. ---
    # Antenna.
    cv.line(712, 380, 712, 330, INK, 6)
    cv.circle(712, 324, 11, RED)
    # Ears.
    cv.rect(606, 420, 622, 460, TEAL_DARK)
    cv.rect(798, 420, 814, 460, TEAL_DARK)
    # Head and face screen.
    cv.rrect(620, 378, 802, 502, 26, TEAL)
    cv.rrect(644, 398, 778, 482, 16, SCREEN)
    # Eyes: left calm, right eyebrow raised (smug).
    cv.circle(682, 436, 13, INK)
    cv.circle(740, 436, 13, INK)
    cv.circle(686, 432, 4, WHITE)
    cv.circle(744, 432, 4, WHITE)
    cv.line(664, 412, 700, 412, INK, 5)
    cv.line(722, 404, 758, 412, INK, 5)
    # Smug half-smile.
    cv.line(696, 462, 726, 462, INK, 5)
    cv.line(726, 462, 738, 454, INK, 5)
    # Neck and body.
    cv.rect(688, 502, 732, 522, TEAL_DARK)
    cv.rrect(598, 520, 822, 742, 30, TEAL)
    cv.rrect(598, 520, 822, 560, 30, TEAL_DARK)
    # Chest panel with AI badge.
    cv.rrect(648, 580, 772, 660, 12, TEAL_DARK)
    cv.rrect(672, 600, 748, 640, 6, WHITE)
    draw_text(cv, "AI", 710, 606, 4, INK, align="center")
    # Left arm resting on the desk.
    cv.line(610, 570, 556, 700, TEAL_DARK, 26)
    cv.circle(552, 706, 16, TEAL_DARK)
    # Right arm reaching for the stamp's top-right corner.
    cv.line(812, 570, 884, 730, TEAL_DARK, 26)
    cv.circle(888, 734, 16, TEAL_DARK)

    # --- Desk (front panel + top surface). Narrowed so Dave stands on
    # the floor in front of it, at the left, instead of behind it.
    cv.polygon([(340, 730), (964, 730), (964, 792), (340, 792)], WOOD_TOP)
    cv.rect(340, 792, 964, 946, WOOD)
    cv.rect(340, 792, 964, 806, (110, 70, 40))
    cv.rect(380, 830, 560, 916, (110, 70, 40))
    cv.rect(724, 830, 934, 916, (110, 70, 40))

    # --- Paper on the desk, and the red stamp on it. The punchline is
    # the stamp, so it gets two lines at large sizes (NEEDS scale 4 =
    # 28 px tall, ~10.7 px at 390 px display); the paper title sits
    # above it. All axis-aligned inside the paper: nothing overlaps.
    cv.polygon([(560, 690), (930, 690), (948, 810), (578, 810)], PAPER)
    cv.line(560, 690, 930, 690, (200, 196, 186), 3)
    draw_text(cv, "PERFORMANCE REVIEW", 600, 698, 3, (90, 86, 78))
    # Stamp: red border box (filled red, paper inset), two lines of text.
    cv.rect(570, 726, 890, 806, RED)
    cv.rect(578, 734, 882, 798, PAPER)
    draw_text(cv, "NEEDS", 730, 736, 4, RED, align="center")
    draw_text(cv, "IMPROVEMENT", 730, 766, 3, RED, align="center")
    # Stamp knob in the robot's hand, at the stamp's top-right corner.
    cv.circle(888, 728, 9, RED)


def main():
    cv = Canvas(W, H)
    draw_scene(cv)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    write_png(cv, OUT)
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    sys.exit(main())
