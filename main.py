#!/usr/bin/env python3
"""Brewed to Perfection: A Sleepy Owl Barista's First Latte Art.

Draws one 1024x1024 picture with the standard library only: a tiny,
sleepy owl barista in a cafe apron, one eye half-shut and feathers
ruffled, pouring steamed milk into a big ceramic mug to reveal a
hilariously crooked heart. Rendered at 2x and box-downscaled for smooth
edges, then written as a PNG to /output/entry.png. Deterministic and
independent of the working directory.
"""

import math
import os
import struct
import zlib

SS = 2                 # supersampling factor
W = H = 1024           # final size
CW, CH = W * SS, H * SS

# Palette: warm morning cafe.
WALL_TOP = (250, 222, 178)
WALL_BOT = (240, 196, 143)
WOOD = (166, 106, 64)
WOOD_DARK = (128, 76, 44)
WOOD_LIGHT = (196, 138, 86)
CREAM = (255, 243, 221)
OWL = (146, 94, 58)
OWL_DARK = (112, 68, 40)
OWL_LIGHT = (196, 144, 96)
FACE = (250, 231, 199)
APRON = (46, 128, 122)
APRON_DARK = (34, 100, 96)
CORAL = (216, 84, 70)
CORAL_DARK = (178, 62, 52)
LATTE = (201, 138, 75)
MILK = (255, 250, 240)
STEEL = (176, 190, 198)
STEEL_DARK = (128, 146, 156)
INK = (62, 42, 32)
PINK = (244, 164, 150)
MUSTARD = (232, 176, 76)
SKY = (255, 227, 174)
TEAL_BOARD = (52, 84, 80)
SLATE = (96, 110, 140)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def set(self, x, y, color):
        if 0 <= x < CW and 0 <= y < CH:
            i = (y * CW + x) * 3
            self.px[i:i + 3] = bytes(color)

    def blend(self, x, y, color, alpha):
        if 0 <= x < CW and 0 <= y < CH:
            i = (y * CW + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - alpha)
                                     + color[k] * alpha)

    def span(self, y, x0, x1, color):
        # One logical row is SS canvas rows tall; fill every one, or the
        # downscale averages the picture with unpainted black.
        x0 = max(0, int(round(x0 * SS)))
        x1 = min(CW - 1, int(round(x1 * SS)))
        if x1 < x0:
            return
        row = bytes(color) * (x1 - x0 + 1)
        for dy in range(SS):
            yy = int(round(y * SS)) + dy
            if 0 <= yy < CH:
                i = (yy * CW + x0) * 3
                self.px[i:i + len(row)] = row

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, color)

    def vgradient(self, x0, y0, x1, y1, top, bottom):
        for y in range(int(y0), int(y1) + 1):
            t = (y - y0) / max(1, (y1 - y0))
            color = tuple(int(top[k] + (bottom[k] - top[k]) * t)
                          for k in range(3))
            self.span(y, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            if alpha >= 1.0:
                self.span(yy, cx - half, cx + half, color)
            else:
                for xx in range(int(cx - half), int(cx + half) + 1):
                    for dy in range(SS):
                        for dx in range(SS):
                            self.blend(xx * SS + dx, yy * SS + dy,
                                       color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, points, color):
        ys = [p[1] for p in points]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1], color)

    def thick_line(self, p0, p1, width, color, alpha=1.0):
        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        steps = max(2, int(dist * 2))
        for i in range(steps + 1):
            t = i / steps
            self.circle(p0[0] + (p1[0] - p0[0]) * t,
                        p0[1] + (p1[1] - p0[1]) * t,
                        width / 2, color, alpha)

    def polyline(self, points, width, color, alpha=1.0):
        for a, b in zip(points, points[1:]):
            self.thick_line(a, b, width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, width, color, alpha)

    def curve(self, p0, p1, p2, width, color, alpha=1.0, taper=1.0):
        steps = 60
        for i in range(steps + 1):
            t = i / steps
            x = ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0]
                 + t * t * p2[0])
            y = ((1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1]
                 + t * t * p2[1])
            r = width / 2 * (1 - t + t * taper)
            self.circle(x, y, r, color, alpha)


def heart_points(cx, cy, scale_x, scale_y, crooked=0.0):
    """A heart outline, deliberately lopsided: the right lobe droops,
    the whole shape leans, and the tip bends off to one side."""
    pts = []
    for i in range(72):
        t = 2 * math.pi * i / 72
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        if x > 0:                      # right lobe: smaller and droopier
            x *= 0.72
            y = y * 0.82 - 2.2
        lean = -y * crooked            # tip swings sideways
        pts.append((cx + (x + lean) * scale_x, cy - y * scale_y))
    return pts


def draw_z(c, x, y, size, color):
    c.polyline([(x, y), (x + size, y), (x, y + size),
                (x + size, y + size)], max(5, size * 0.16), color)


def draw(c):
    # ---- cafe wall, window, shelf, menu board, lamp, bunting ----
    c.vgradient(0, 0, W, 760, WALL_TOP, WALL_BOT)
    c.rect(0, 648, W, 760, (233, 181, 128))
    for x in range(0, W, 86):
        c.rect(x, 648, x + 3, 760, (222, 168, 116))

    # Arched morning window (left).
    c.polygon([(78, 486), (78, 220)], WOOD_DARK)
    c.ellipse(204, 220, 132, 132, WOOD_DARK)
    c.rect(72, 220, 336, 492, WOOD_DARK)
    c.ellipse(204, 220, 116, 116, SKY)
    c.rect(88, 220, 320, 476, SKY)
    c.circle(262, 196, 42, (255, 196, 84))
    c.circle(262, 196, 58, (255, 214, 120), alpha=0.45)
    c.ellipse(160, 468, 68, 36, (168, 196, 140))
    c.ellipse(262, 476, 54, 30, (140, 178, 118))
    c.rect(198, 112, 210, 476, WOOD_DARK)
    c.rect(88, 300, 320, 312, WOOD_DARK)
    c.rect(60, 486, 348, 508, WOOD)

    # Shelf with jars and cups (right).
    c.rect(688, 196, 972, 212, WOOD)
    for jx, jc in [(716, CORAL), (778, APRON), (840, MUSTARD)]:
        c.rect(jx, 140, jx + 44, 196, jc)
        c.rect(jx - 3, 130, jx + 47, 142, WOOD_DARK)
        c.rect(jx + 8, 152, jx + 16, 188, CREAM)
    c.ellipse(934, 176, 30, 20, CREAM)
    c.arc(958, 176, 14, 12, -1.2, 1.2, 7, CREAM)

    # Chalk menu board.
    c.rect(716, 268, 956, 470, WOOD_DARK)
    c.rect(730, 282, 942, 456, TEAL_BOARD)
    for i, wlen in enumerate([150, 110, 168, 96]):
        c.rect(752, 312 + i * 34, 752 + wlen, 320 + i * 34,
               (226, 238, 230))
    c.ellipse(884, 420, 30, 12, CREAM)
    c.rect(856, 420, 912, 442, CREAM)
    c.arc(912, 430, 12, 10, -1.2, 1.2, 6, CREAM)
    c.polygon(heart_points(884, 402, 1.1, 1.1), PINK)

    # Hanging lamp.
    c.thick_line((548, 0), (548, 92), 6, INK)
    c.polygon([(492, 158), (604, 158), (566, 92), (530, 92)], MUSTARD)
    c.circle(548, 168, 20, (255, 226, 150))
    c.circle(548, 180, 74, (255, 226, 150), alpha=0.20)

    # Bunting across the top.
    bunt = [(0, 46), (256, 96), (512, 66), (768, 96), (1024, 40)]
    c.polyline(bunt, 4, WOOD_DARK)
    flag_colors = [CORAL, APRON, MUSTARD, PINK]
    for i in range(13):
        t = i / 12
        x = 30 + t * 964
        y = 52 + 38 * math.sin(t * math.pi * 2.2)
        c.polygon([(x - 22, y), (x + 22, y + 4), (x, y + 52)],
                  flag_colors[i % 4])

    # ---- the owl ----
    # Ear tufts and one stray ruffled feather.
    c.polygon([(300, 330), (268, 216), (368, 282)], OWL_DARK)
    c.polygon([(540, 330), (576, 210), (474, 282)], OWL_DARK)
    c.curve((452, 262), (470, 196), (522, 178), 13, OWL_DARK, taper=0.4)
    c.curve((404, 258), (398, 200), (356, 182), 11, OWL, taper=0.4)

    # Body and belly.
    c.ellipse(420, 548, 208, 262, OWL)
    c.ellipse(420, 636, 142, 178, FACE)
    for sx, sy in [(268, 470), (252, 548), (572, 470), (588, 548),
                   (292, 640), (552, 640)]:
        c.arc(sx, sy, 26, 18, 0.15 * math.pi, 0.85 * math.pi, 7,
              OWL_LIGHT)

    # Left wing, drooping sleepily.
    c.polygon([(252, 500), (196, 640), (238, 764), (316, 700),
               (318, 540)], OWL_DARK)
    c.arc(258, 640, 30, 52, 0.4, 2.4, 7, OWL_LIGHT)

    # Face disc.
    c.ellipse(420, 428, 152, 128, FACE)
    c.ellipse(356, 408, 74, 78, CREAM)
    c.ellipse(486, 408, 74, 78, CREAM)

    # Left eye: open, but the lid is winning.
    c.ellipse(358, 416, 40, 46, (255, 255, 255))
    c.circle(368, 432, 21, INK)
    c.circle(375, 424, 7, (255, 255, 255))
    c.ellipse(358, 378, 44, 22, OWL)                # heavy lid
    c.arc(358, 394, 42, 24, 0.1 * math.pi, 0.9 * math.pi, 8, OWL_DARK)
    # Right eye: fully shut, a happy sleepy curve with lashes.
    c.arc(484, 404, 40, 30, 0.08 * math.pi, 0.92 * math.pi, 9, INK)
    for lx, ly in [(452, 424), (484, 434), (516, 424)]:
        c.thick_line((lx, ly), (lx - 4, ly + 14), 6, INK)
    # Sleepy brows.
    c.arc(358, 356, 44, 22, 1.15 * math.pi, 1.85 * math.pi, 8, OWL_DARK)
    c.arc(484, 356, 44, 22, 1.15 * math.pi, 1.85 * math.pi, 8, OWL_DARK)

    # Beak and blush.
    c.polygon([(398, 462), (442, 462), (420, 496)], (238, 150, 62))
    c.ellipse(306, 478, 34, 20, PINK, alpha=0.75)
    c.ellipse(536, 478, 34, 20, PINK, alpha=0.75)

    # Sleepy Zzz drifting up.
    draw_z(c, 596, 318, 34, SLATE)
    draw_z(c, 644, 258, 48, SLATE)
    draw_z(c, 706, 182, 64, SLATE)

    # Apron with pocket and a tiny heart.
    c.thick_line((348, 522), (316, 484), 12, APRON_DARK)
    c.thick_line((492, 522), (524, 484), 12, APRON_DARK)
    c.polygon([(322, 516), (518, 516), (548, 772), (292, 772)], APRON)
    c.rect(322, 516, 518, 540, APRON_DARK)
    c.rect(378, 648, 462, 726, APRON_DARK)
    c.rect(378, 648, 462, 664, APRON)
    c.polygon(heart_points(420, 690, 1.5, 1.5), CREAM)
    c.circle(420, 584, 13, MUSTARD)

    # Right wing reaching out to the pitcher.
    c.polygon([(576, 540), (676, 478), (712, 522), (620, 624)], OWL_DARK)
    c.arc(648, 540, 34, 24, -0.4, 1.8, 7, OWL_LIGHT)

    # ---- counter ----
    c.polygon([(0, 752), (1024, 752), (1024, 806), (0, 806)], WOOD_LIGHT)
    c.rect(0, 806, W, H, WOOD)
    for x in range(64, W, 128):
        c.rect(x, 806, x + 4, H, WOOD_DARK)
    c.rect(0, 752, W, 760, (214, 160, 104))
    c.ellipse(420, 790, 230, 26, WOOD_DARK, alpha=0.35)

    # Croissant on a plate (left of the counter).
    c.ellipse(176, 868, 118, 30, CREAM)
    c.ellipse(176, 860, 96, 24, (238, 224, 200))
    for cx, cy, rx, ry in [(104, 842, 34, 26), (146, 824, 40, 32),
                            (196, 820, 42, 34), (240, 838, 34, 26)]:
        c.ellipse(cx, cy, rx, ry, (222, 160, 84))
    for cx in (128, 172, 218):
        c.arc(cx, 826, 16, 24, -1.2, 1.2, 6, (188, 122, 56))

    # Scattered coffee beans.
    for bx, by in [(356, 856), (398, 884), (330, 902), (560, 862),
                   (606, 896)]:
        c.ellipse(bx, by, 15, 11, (96, 58, 38))
        c.arc(bx, by, 9, 6, -1.4, 1.4, 4, (64, 38, 24))

    # ---- the mug, front and centre-right ----
    c.ellipse(812, 948, 196, 30, WOOD_DARK, alpha=0.4)   # shadow
    c.ellipse(812, 936, 188, 30, CREAM)                  # saucer
    c.ellipse(812, 930, 150, 22, (238, 224, 200))
    # Handle behind the body.
    c.arc(946, 812, 62, 76, -1.25, 1.25, 30, CORAL_DARK)
    # Body with a rounded bottom.
    c.rect(664, 706, 960, 884, CORAL)
    c.ellipse(812, 884, 148, 52, CORAL)
    c.rect(664, 706, 700, 884, CORAL_DARK)                # shade
    c.ellipse(812, 884, 148, 52, CORAL)
    c.rect(700, 706, 960, 884, CORAL)
    c.ellipse(812, 884, 148, 52, CORAL)
    c.rect(724, 736, 748, 856, (232, 120, 104))           # highlight
    # A little cream heart badge on the mug.
    c.polygon(heart_points(812, 812, 2.0, 2.0), CREAM)
    # Rim and latte surface.
    c.ellipse(812, 706, 152, 42, CREAM)
    c.ellipse(812, 706, 140, 36, LATTE)
    c.ellipse(812, 702, 118, 28, (214, 156, 92))
    # The hilariously crooked heart, still being poured.
    c.polygon(heart_points(804, 700, 5.0, 1.65, crooked=0.34), MILK)
    c.circle(884, 716, 7, MILK)
    c.circle(906, 724, 5, MILK)
    c.circle(724, 722, 5, MILK)

    # ---- milk pitcher, tilted, mid-pour ----
    c.arc(676, 492, 40, 48, 1.9, 4.4, 16, STEEL_DARK)     # handle
    c.polygon([(668, 428), (772, 452), (748, 566), (664, 548)], STEEL)
    c.polygon([(668, 428), (700, 436), (688, 554), (664, 548)],
              STEEL_DARK)
    c.ellipse(720, 440, 56, 16, STEEL_DARK)               # rim
    c.ellipse(724, 440, 46, 12, MILK)                    # milk surface
    c.polygon([(764, 448), (826, 486), (762, 500)], STEEL)  # spout
    c.thick_line((716, 470), (706, 536), 10, (220, 230, 236))
    # Wing tip gripping the handle.
    c.ellipse(668, 500, 30, 42, OWL_DARK)
    c.arc(660, 492, 18, 30, 2.6, 5.2, 6, OWL_LIGHT)

    # The milk stream, arcing into the mug.
    c.curve((818, 492), (846, 600), (812, 694), 13, MILK, taper=0.45)
    c.circle(812, 700, 10, MILK)
    for dx, dy, r in [(-34, -16, 5), (30, -22, 4), (48, -6, 4)]:
        c.circle(812 + dx, 700 + dy, r, MILK)

    # Steam curls and sparkles of triumph.
    c.curve((730, 660), (706, 606), (738, 556), 11, MILK,
            alpha=0.55, taper=0.5)
    c.curve((896, 656), (922, 602), (890, 552), 11, MILK,
            alpha=0.55, taper=0.5)
    for sx, sy, sr in [(636, 640, 20), (962, 622, 16), (600, 420, 14)]:
        c.polygon([(sx, sy - sr), (sx + sr * 0.28, sy - sr * 0.28),
                   (sx + sr, sy), (sx + sr * 0.28, sy + sr * 0.28),
                   (sx, sy + sr), (sx - sr * 0.28, sy + sr * 0.28),
                   (sx - sr, sy), (sx - sr * 0.28, sy - sr * 0.28)],
                  MUSTARD)


def downscale(c):
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i = (y * W + x) * 3
            for k in range(3):
                total = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * CW + x * SS) * 3 + k
                    for dx in range(SS):
                        total += c.px[base + dx * 3]
                out[i + k] = total // (SS * SS)
    return out


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def output_path():
    if os.path.isdir("/output") and os.access("/output", os.W_OK):
        return "/output/entry.png"
    here = os.path.dirname(os.path.abspath(__file__))
    fallback = os.path.join(here, "output")
    os.makedirs(fallback, exist_ok=True)
    return os.path.join(fallback, "entry.png")


def main():
    canvas = Canvas()
    draw(canvas)
    size = write_png(output_path(), downscale(canvas))
    assert size <= 1024 * 1024, "PNG over the 1 MiB gate"


if __name__ == "__main__":
    main()
