#!/usr/bin/env python3
"""A tiny, earnest kitchen robot, dusted in flour, proudly holding a
hilariously lopsided sourdough loaf.

Pure standard library: a small supersampling rasterizer (ellipses,
rounded rectangles, polygons, thick strokes, soft alpha layers) drawn
at 2x and box-downsampled to 1024x1024, encoded as PNG with zlib.
Writes /output/entry.png (falls back to ./entry.png locally).
"""
import math
import os
import struct
import zlib

S = 2                 # supersample factor
W = H = 1024
CW = W * S            # canvas size


def hexcol(h):
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CW * 3)

    def vgrad(self, top, bottom, y0=0, y1=H):
        top, bottom = hexcol(top), hexcol(bottom)
        for yy in range(int(y0 * S), int(y1 * S)):
            t = (yy / S - y0) / max(1, (y1 - y0))
            col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.px[yy * CW * 3:(yy + 1) * CW * 3] = bytes(col) * CW

    _tables = {}

    def _table(self, val, a):
        key = (val, round(a, 3))
        t = self._tables.get(key)
        if t is None:
            b = 1 - a
            t = bytes(min(255, int(i * b + val * a)) for i in range(256))
            self._tables[key] = t
        return t

    def span(self, yy, x0, x1, col, a):
        """Fill canvas row yy, pixels x0..x1 inclusive (canvas coords)."""
        if yy < 0 or yy >= CW:
            return
        x0, x1 = max(0, x0), min(CW - 1, x1)
        if x1 < x0 or a <= 0:
            return
        i0 = (yy * CW + x0) * 3
        n = x1 - x0 + 1
        if a >= 1:
            self.px[i0:i0 + 3 * n] = bytes(col) * n
        else:
            for ch in range(3):
                seg = bytes(self.px[i0 + ch:i0 + 3 * n:3])
                self.px[i0 + ch:i0 + 3 * n:3] = seg.translate(self._table(col[ch], a))

    def ellipse(self, cx, cy, rx, ry, col, a=1.0, rot=0.0):
        col = hexcol(col) if isinstance(col, str) else col
        cr, sr = math.cos(rot), math.sin(rot)
        # quadratic in dx for each row: A dx^2 + B dx + C <= 0
        A = (cr / rx) ** 2 + (sr / ry) ** 2
        Bf = 2 * cr * sr * (1 / rx ** 2 - 1 / ry ** 2)
        Cf = (sr / rx) ** 2 + (cr / ry) ** 2
        R = max(rx, ry) + 2
        for yy in range(int((cy - R) * S), int((cy + R) * S) + 1):
            dy = (yy + 0.5) / S - cy
            B, C = Bf * dy, Cf * dy * dy - 1
            disc = B * B - 4 * A * C
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            xa = cx + (-B - sq) / (2 * A)
            xb = cx + (-B + sq) / (2 * A)
            self.span(yy, math.ceil(xa * S - 0.5), math.floor(xb * S - 0.5), col, a)

    def poly(self, pts, col, a=1.0):
        col = hexcol(col) if isinstance(col, str) else col
        ys = [p[1] for p in pts]
        n = len(pts)
        edges = [(pts[i], pts[(i + 1) % n]) for i in range(n)]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = (yy + 0.5) / S
            xs = []
            for (x1, y1), (x2, y2) in edges:
                if (y1 > y) != (y2 > y):
                    xs.append(x1 + (x2 - x1) * (y - y1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, math.ceil(xs[i] * S - 0.5),
                          math.floor(xs[i + 1] * S - 0.5), col, a)

    def rrect(self, x0, y0, x1, y1, r, col, a=1.0, rot=0.0, cx=None, cy=None):
        cx = (x0 + x1) / 2 if cx is None else cx
        cy = (y0 + y1) / 2 if cy is None else cy
        cr, sr = math.cos(rot), math.sin(rot)
        hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
        r = min(r, hw, hh)
        pts = []
        for (ccx, ccy, a0) in [(hw - r, hh - r, 0), (-(hw - r), hh - r, 90),
                               (-(hw - r), -(hh - r), 180), (hw - r, -(hh - r), 270)]:
            for k in range(9):
                ang = math.radians(a0 + k * 11.25)
                u, v = ccx + r * math.cos(ang), ccy + r * math.sin(ang)
                pts.append((cx + u * cr - v * sr, cy + u * sr + v * cr))
        self.poly(pts, col, a)

    def stroke(self, pts, width, col, a=1.0):
        """Thick polyline with round joints/caps."""
        for (x, y) in pts:
            self.ellipse(x, y, width / 2, width / 2, col, a)
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            dx, dy = x2 - x1, y2 - y1
            L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L * width / 2, dx / L * width / 2
            self.poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                       (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, a)

    def bezier(self, p0, p1, p2, p3, n=40):
        out = []
        for i in range(n + 1):
            t = i / n
            u = 1 - t
            out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                        3 * u * t * t * p2[0] + t**3 * p3[0],
                        u**3 * p0[1] + 3 * u * u * t * p1[1] +
                        3 * u * t * t * p2[1] + t**3 * p3[1]))
        return out

    def blob(self, cx, cy, pts, col, a=1.0):
        """Closed smooth blob through polar-ish control points (Catmull-Rom)."""
        smooth = []
        n = len(pts)
        for i in range(n):
            p0, p1 = pts[(i - 1) % n], pts[i]
            p2, p3 = pts[(i + 1) % n], pts[(i + 2) % n]
            for k in range(14):
                t = k / 14
                smooth.append(tuple(
                    0.5 * ((2 * p1[d]) + (-p0[d] + p2[d]) * t +
                           (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t * t +
                           (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * t**3)
                    for d in (0, 1)))
        self.poly(smooth, col, a)
        return smooth

    def soft_ellipse(self, cx, cy, rx, ry, col, amax=0.35, steps=14):
        for i in range(steps, 0, -1):
            t = i / steps
            self.ellipse(cx, cy, rx * t, ry * t, col, amax / steps * 2.2)

    def sparkle(self, cx, cy, r, col, a=1.0):
        pts = []
        for k in range(8):
            ang = k * math.pi / 4
            rad = r if k % 2 == 0 else r * 0.28
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        self.poly(pts, col, a)

    def heart(self, cx, cy, r, col, a=1.0):
        pts = []
        for k in range(48):
            t = k / 48 * 2 * math.pi
            x = 16 * math.sin(t) ** 3
            y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            pts.append((cx + x * r / 16, cy - y * r / 16))
        self.poly(pts, col, a)

    def downsample(self):
        out = bytearray(W * H * 3)
        for y in range(H):
            for x in range(W):
                r = g = b = 0
                for dy in range(S):
                    base = ((y * S + dy) * CW + x * S) * 3
                    for dx in range(S):
                        i = base + dx * 3
                        r += self.px[i]
                        g += self.px[i + 1]
                        b += self.px[i + 2]
                o = (y * W + x) * 3
                n = S * S
                out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
        return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)




def draw():
    c = Canvas()

    # ---------- kitchen backdrop ----------
    c.vgrad("#ffe9c9", "#ffd9a8", 0, 800)
    # arched window glow behind the hero
    c.soft_ellipse(512, 430, 470, 430, "#fff3d6", 0.5, 18)
    c.rrect(212, 70, 812, 800, 300, "#ffefcf", 0.55)
    # window mullions (very soft)
    c.stroke([(512, 84), (512, 760)], 10, "#f3cf9a", 0.5)
    c.stroke([(238, 420), (786, 420)], 10, "#f3cf9a", 0.45)
    # bunting across the top corners
    for (x0, x1, sag) in [(30, 400, 90), (624, 994, 90)]:
        pts = c.bezier((x0, 36), (x0 + (x1 - x0) * .3, 36 + sag),
                       (x0 + (x1 - x0) * .7, 36 + sag), (x1, 36), 30)
        c.stroke(pts, 5, "#c98a5a", 0.8)
        cols = ["#e86a5e", "#f2b04e", "#7fb069", "#5e9bb5", "#e86a5e", "#f2b04e"]
        for i in range(6):
            t = (i + 0.5) / 6
            bx = x0 + (x1 - x0) * t
            by = 36 + sag * 2.2 * t * (1 - t) * 1.35
            c.poly([(bx - 26, by), (bx + 26, by), (bx, by + 52)], cols[i], 0.95)
    # hanging utensils, far left / right, kept quiet
    c.stroke([(96, 210), (96, 300)], 7, "#b07a4f")
    c.ellipse(96, 330, 30, 38, "#d9a066")
    c.ellipse(96, 330, 20, 28, "#e8b57e")
    c.stroke([(928, 210), (928, 292)], 7, "#b07a4f")
    c.rrect(900, 292, 956, 372, 16, "#d9a066")
    for i in range(3):
        c.stroke([(916 + i * 12, 306), (916 + i * 12, 356)], 5, "#b07a4f")

    # ---------- counter ----------
    c.vgrad("#c98a5a", "#a96f42", 792, 1024)
    c.rrect(-10, 780, 1034, 824, 18, "#e0a56c")
    for cx0 in (70, 392, 714):
        c.rrect(cx0, 856, cx0 + 240, 992, 14, "#b57a4a", 0.55)
        c.rrect(cx0 + 16, 872, cx0 + 224, 976, 10, "#a96f42", 0.55)
        c.ellipse(cx0 + 120, 892, 10, 10, "#7a4a28", 0.8)
    for i, x in enumerate(range(40, 1024, 150)):
        c.stroke([(x, 850 + (i % 2) * 46), (x + 96, 850 + (i % 2) * 46)], 6, "#96603a", 0.55)
    # flour spill on the counter
    c.soft_ellipse(500, 822, 330, 34, "#ffffff", 0.55, 10)
    c.ellipse(330, 818, 90, 16, "#ffffff", 0.75)
    c.ellipse(690, 826, 110, 15, "#ffffff", 0.7)

    # tipped flour sack, left
    c.soft_ellipse(168, 806, 96, 20, "#7a4a28", 0.35, 8)
    c.blob(168, 730, [(96, 668), (150, 636), (216, 648), (244, 706),
                      (238, 788), (180, 812), (112, 800), (84, 736)], "#f3e2c2")
    c.rrect(104, 690, 232, 762, 14, "#e86a5e")
    glyphs = {"F": [(0, 6, 0, 0), (0, 6, 4, 6), (0, 3, 3, 3)],
              "L": [(0, 6, 0, 0), (0, 0, 4, 0)],
              "O": [(0, 0, 0, 6), (0, 6, 4, 6), (4, 6, 4, 0), (4, 0, 0, 0)],
              "U": [(0, 6, 0, 1), (0, 0, 4, 0), (4, 1, 4, 6)],
              "R": [(0, 6, 0, 0), (0, 6, 4, 6), (4, 6, 4, 3), (4, 3, 0, 3), (2, 3, 4, 0)]}
    for i, ch in enumerate("FLOUR"):
        ox = 116 + i * 22
        for (x1, y1, x2, y2) in glyphs[ch]:
            c.stroke([(ox + x1 * 3.6, 742 - y1 * 5.4), (ox + x2 * 3.6, 742 - y2 * 5.4)],
                     5, "#fff6e8")
    c.ellipse(168, 648, 66, 20, "#ffffff", 0.95)    # flour mounding out of the top
    c.ellipse(140, 636, 34, 16, "#ffffff", 0.95)
    # rolling pin, right
    c.soft_ellipse(862, 812, 120, 18, "#7a4a28", 0.35, 8)
    c.rrect(782, 758, 942, 816, 29, "#e8b57e", rot=-0.05)
    c.rrect(782, 792, 942, 816, 12, "#d9a066", 0.8, rot=-0.05)
    c.rrect(744, 778, 790, 800, 11, "#b07a4f", rot=-0.05)
    c.rrect(934, 778, 980, 800, 11, "#b07a4f", rot=-0.05)
    c.ellipse(862, 776, 70, 13, "#ffffff", 0.55)

    # ---------- robot shadow ----------
    c.soft_ellipse(478, 836, 210, 30, "#7a4a28", 0.45, 12)

    # ---------- legs / feet (one lifted in a proud little hop) ----------
    c.stroke([(428, 742), (420, 800)], 34, "#8fb8c9")
    c.rrect(372, 792, 468, 832, 20, "#e86a5e")       # planted shoe
    c.rrect(372, 792, 468, 812, 20, "#f0836f")
    c.stroke([(528, 742), (586, 782)], 34, "#8fb8c9")
    c.rrect(552, 758, 648, 798, 20, "#e86a5e", rot=0.35)   # kicked-up shoe
    c.rrect(552, 758, 648, 778, 20, "#f0836f", rot=0.35)

    # ---------- body + apron ----------
    c.blob(478, 640, [(478, 520), (572, 548), (604, 646), (566, 748),
                      (478, 772), (390, 748), (352, 646), (384, 548)], "#a8cede")
    # belly panel
    c.ellipse(478, 648, 86, 96, "#cfe6ef")
    # apron
    c.blob(478, 668, [(414, 566), (542, 566), (566, 668), (540, 756),
                      (416, 756), (390, 668)], "#fff6e8")
    c.stroke([(414, 572), (478, 612), (542, 572)], 9, "#e86a5e")
    c.rrect(438, 688, 518, 744, 12, "#f6e3c4")       # pocket
    c.heart(478, 714, 17, "#e86a5e")
    # flour handprints / dust on apron
    for (x, y, r) in [(428, 640, 15), (528, 628, 12), (452, 742, 10)]:
        c.ellipse(x, y, r, r * 0.8, "#ffffff", 0.85)
        for k in range(4):
            c.ellipse(x - r + k * r * 0.66, y - r * 0.95, r * 0.32, r * 0.5, "#ffffff", 0.85)
    # chest light
    c.ellipse(478, 548, 15, 15, "#ffd166")
    c.ellipse(473, 543, 5, 5, "#fff3d6")

    # ---------- arms raised, holding the tray up ----------
    # far arm (right, behind tray edge)
    c.stroke(c.bezier((566, 596), (648, 560), (668, 486), (640, 430), 24), 36, "#8fb8c9")
    c.ellipse(640, 424, 30, 30, "#a8cede")
    # near arm (left)
    c.stroke(c.bezier((390, 596), (318, 556), (300, 486), (330, 428), 24), 38, "#9cc4d6")
    c.ellipse(332, 422, 32, 32, "#b7d8e6")
    for dx in (-16, 0, 16):                          # stubby fingers gripping
        c.ellipse(332 + dx, 398, 10, 16, "#b7d8e6")
        c.ellipse(640 + dx, 402, 10, 15, "#a8cede")

    # ---------- head ----------
    # antenna with a cherry-red bobble
    c.stroke(c.bezier((478, 300), (478, 252), (512, 232), (540, 240), 20), 12, "#8fb8c9")
    c.ellipse(548, 242, 21, 21, "#e86a5e")
    c.ellipse(541, 235, 7, 7, "#ffb3a3")
    # ear caps
    c.rrect(300, 404, 344, 478, 20, "#f2b04e")
    c.rrect(612, 404, 656, 478, 20, "#f2b04e")
    c.ellipse(322, 441, 11, 18, "#d98f2e")
    c.ellipse(634, 441, 11, 18, "#d98f2e")
    # head shell
    c.blob(478, 428, [(478, 288), (590, 312), (636, 410), (606, 516),
                      (478, 552), (350, 516), (320, 410), (366, 312)], "#b7d8e6")
    c.ellipse(408, 356, 78, 44, "#ffffff", 0.35, rot=-0.5)   # sheen
    # face screen
    c.blob(478, 438, [(478, 332), (566, 352), (594, 434), (560, 510),
                      (478, 532), (396, 510), (362, 434), (390, 352)], "#33566b")
    c.ellipse(420, 384, 66, 34, "#ffffff", 0.13, rot=-0.45)
    # eyes: huge, shining, looking up-right at the loaf
    for cx in (430, 528):
        c.ellipse(cx, 428, 34, 44, "#ffffff")
        c.ellipse(cx + 9, 410, 19, 26, "#26343f")
        c.ellipse(cx + 15, 400, 7, 10, "#ffffff")
        c.ellipse(cx + 2, 430, 4, 6, "#ffffff", 0.9)
    # proud raised brows
    c.stroke(c.bezier((398, 372), (424, 354), (452, 352), (466, 366), 16), 10, "#ffd166")
    c.stroke(c.bezier((496, 366), (512, 350), (542, 350), (562, 366), 16), 10, "#ffd166")
    # open delighted smile
    c.blob(478, 492, [(438, 478), (478, 470), (518, 478), (506, 512),
                      (478, 522), (450, 512)], "#7a3b2e")
    c.blob(478, 506, [(458, 502), (478, 498), (498, 502), (490, 516),
                      (478, 519), (466, 516)], "#e88a7a")   # tongue
    c.rrect(452, 472, 504, 486, 7, "#ffffff")               # top teeth
    # rosy cheeks (on the shell, below the screen corners)
    c.soft_ellipse(356, 500, 30, 19, "#f49a8a", 0.75, 8)
    c.soft_ellipse(600, 500, 30, 19, "#f49a8a", 0.75, 8)
    # flour dust: on the shell, a smudge on the "nose" area, speckles
    c.ellipse(392, 330, 44, 20, "#ffffff", 0.9, rot=-0.4)
    c.ellipse(578, 344, 34, 16, "#ffffff", 0.85, rot=0.4)
    c.ellipse(478, 462, 13, 9, "#ffffff", 0.9)      # floury nose smudge
    for (x, y, r) in [(352, 452, 9), (612, 448, 8), (430, 312, 8),
                      (540, 306, 7), (368, 540, 10), (592, 536, 9)]:
        c.ellipse(x, y, r, r * 0.75, "#ffffff", 0.9)

    # ---------- chef hat, tilted with pride ----------
    c.blob(300, 252, [(206, 282), (188, 202), (240, 142), (314, 128),
                      (380, 156), (400, 224), (368, 286), (282, 298)], "#ffffff")
    c.ellipse(254, 184, 54, 44, "#ffffff")
    c.ellipse(332, 168, 56, 46, "#ffffff")
    c.ellipse(290, 226, 66, 38, "#e9e2d2", 0.85)    # soft fold shading
    c.stroke(c.bezier((226, 196), (246, 160), (282, 146), (312, 156), 16), 7, "#d8cfba", 0.9)
    c.stroke(c.bezier((300, 250), (322, 216), (352, 202), (378, 212), 16), 7, "#d8cfba", 0.8)
    c.rrect(196, 262, 392, 320, 24, "#f0dfc0", rot=-0.09)
    c.rrect(196, 262, 392, 290, 20, "#fff6e8", rot=-0.09)
    c.ellipse(262, 244, 30, 13, "#ffffff", 0.95)    # more flour, of course

    # ---------- THE LOAF: hilariously lopsided, held high ----------
    # tray
    c.soft_ellipse(492, 402, 268, 26, "#7a4a28", 0.3, 8)
    c.ellipse(492, 388, 272, 34, "#c9d6dd")
    c.ellipse(492, 380, 272, 34, "#e6eef2")
    c.ellipse(492, 380, 238, 26, "#d3dfe6")
    # loaf body: tall bulging left dome, sagging droopy right end
    loaf = [(268, 372), (258, 300), (300, 218), (384, 162), (478, 150),
            (556, 178), (606, 238), (676, 262), (736, 300), (748, 348),
            (706, 384), (560, 396), (392, 396), (296, 390)]
    c.blob(500, 280, loaf, "#c97e3f")
    # golden top crust, lighter where it ballooned
    c.blob(430, 240, [(292, 330), (292, 244), (356, 182), (452, 166),
                      (536, 192), (584, 248), (540, 300), (420, 330),
                      (330, 344)], "#e09a4e")
    c.ellipse(420, 222, 118, 52, "#eda95c", 0.85, rot=-0.12)
    # the droopy end: paler, flopping down past the tray edge
    c.blob(700, 348, [(636, 272), (708, 284), (756, 330), (750, 398),
                      (706, 442), (660, 414), (642, 336)], "#d98f45")
    c.ellipse(706, 418, 34, 24, "#f0c184", 0.9)     # soft under-belly of the flop
    c.ellipse(700, 348, 40, 13, "#f7e3bc", rot=0.55)  # slash on the flop
    c.ellipse(700, 348, 28, 7, "#fff3d6", rot=0.55)
    # shading under the dome + a crack where it split unevenly
    c.stroke(c.bezier((300, 356), (420, 386), (580, 386), (700, 362), 24), 13, "#a9622c", 0.35)
    c.stroke(c.bezier((560, 196), (596, 240), (612, 282), (606, 322), 20), 9, "#a9622c", 0.7)
    # scoring slashes with pale opened crumb
    for (x, y, r, rot) in [(372, 238, 52, -0.5), (462, 208, 58, -0.45), (548, 232, 44, -0.4)]:
        c.ellipse(x, y, r, r * 0.30, "#f7e3bc", rot=rot)
        c.ellipse(x, y, r * 0.72, r * 0.16, "#fff3d6", rot=rot)
    # flour dusting over the crust
    for (x, y, rx, ry) in [(404, 186, 74, 24), (520, 200, 52, 18), (322, 268, 40, 18)]:
        c.ellipse(x, y, rx, ry, "#ffffff", 0.55, rot=-0.15)
    for (x, y, r) in [(356, 214, 7), (486, 176, 6), (576, 262, 6), (668, 300, 6)]:
        c.ellipse(x, y, r, r * 0.7, "#ffffff", 0.8)
    for (x, y) in [(340, 282), (418, 268), (500, 282), (382, 312), (472, 318), (556, 300)]:
        c.ellipse(x, y, 9, 5, "#f7e3bc", 0.9, rot=0.4)
    # a tiny flag planted in the summit: TA-DA energy, no words needed
    c.stroke([(452, 168), (452, 96)], 7, "#8a5a34")
    c.poly([(452, 96), (528, 112), (452, 132)], "#e86a5e")
    c.sparkle(484, 113, 11, "#fff6e8")
    # steam curls
    for (x, y, s) in [(356, 128, 1.0), (612, 168, 0.8), (700, 226, 0.65)]:
        pts = c.bezier((x, y), (x - 26 * s, y - 34 * s), (x + 26 * s, y - 58 * s),
                       (x, y - 92 * s), 24)
        c.stroke(pts, 11 * s, "#ffffff", 0.75)

    # ---------- comic accents ----------
    for (x, y, r) in [(196, 300, 20), (806, 300, 24), (856, 448, 16),
                      (150, 470, 15), (764, 150, 17)]:
        c.sparkle(x, y, r, "#f2b04e")
    c.heart(838, 548, 26, "#e86a5e")
    c.heart(140, 580, 20, "#f0836f")
    # flour puffs drifting in the air
    for (x, y, r) in [(238, 560, 17), (724, 620, 14), (282, 150, 12),
                      (806, 660, 11), (660, 96, 10)]:
        c.soft_ellipse(x, y, r * 1.7, r, "#ffffff", 0.8, 7)
    # motion ticks by the kicked-up shoe
    for (x1, y1, x2, y2) in [(668, 724, 706, 706), (676, 762, 718, 758), (660, 798, 698, 812)]:
        c.stroke([(x1, y1), (x2, y2)], 9, "#c98a5a", 0.85)

    # gentle vignette
    for (x, y) in [(0, 0), (1024, 0), (0, 1024), (1024, 1024)]:
        c.soft_ellipse(x, y, 420, 420, "#8a5a34", 0.16, 7)

    return c


def main():
    canvas = draw()
    rgb = canvas.downsample()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    try:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        n = write_png(out, rgb)
    except OSError:
        out = "entry.png"
        n = write_png(out, rgb)
    print(f"wrote {out}: {W}x{H}, {n} bytes")


if __name__ == "__main__":
    main()
