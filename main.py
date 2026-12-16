#!/usr/bin/env python3
"""Snowman on His First Beach Job: The Melting Ice Cream Seller.

Draws one original 1024x1024 PNG procedurally with the Python standard
library only. The scene is rendered at 2x and downscaled for smooth edges,
then encoded as a PNG by hand (zlib + struct). Deterministic: no network,
no input, no randomness beyond a fixed-seed speckle generator.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor
W = SIZE * SS
H = SIZE * SS

# Palette
INK = (29, 78, 95)          # cartoon outline, deep teal
SKY_TOP = (38, 170, 226)
SKY_BOT = (186, 238, 250)
SEA_TOP = (16, 150, 178)
SEA_BOT = (72, 205, 205)
SAND_TOP = (250, 225, 160)
SAND_BOT = (238, 190, 105)
SNOW = (255, 255, 255)
SNOW_SHADE = (196, 228, 245)
PUDDLE = (150, 216, 242)
CARROT = (245, 124, 32)
CARROT_DARK = (214, 92, 18)
PINK = (244, 114, 160)
PINK_DARK = (219, 72, 128)
CREAM = (255, 248, 230)
RED = (228, 62, 72)
BROWN = (122, 78, 44)
CONE = (222, 160, 84)
CONE_DARK = (186, 122, 54)
YELLOW = (255, 205, 52)
SUN_CORE = (255, 222, 89)
CHEEK = (255, 170, 185)
MOUTH = (122, 38, 48)
TONGUE = (244, 128, 150)
MINT = (140, 230, 190)
CHOCO = (120, 72, 44)
STRAW = (250, 214, 120)
TEAL = (32, 178, 170)

buf = bytearray(W * H * 3)


def _set_span(y, x0, x1, color):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    start = (y * W + x0) * 3
    buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, color):
    """Filled rectangle, coordinates in 1024-space."""
    for y in range(int(y0 * SS), int(y1 * SS)):
        _set_span(y, int(x0 * SS), int(x1 * SS) - 1, color)


def gradient(y0, y1, c_top, c_bot):
    """Vertical gradient band across the full width, 1024-space y."""
    top, bot = int(y0 * SS), int(y1 * SS)
    span = max(1, bot - top - 1)
    for y in range(top, bot):
        t = (y - top) / span
        color = tuple(round(c_top[i] + (c_bot[i] - c_top[i]) * t)
                      for i in range(3))
        _set_span(y, 0, W - 1, color)


def ellipse(cx, cy, rx, ry, color):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        dy = (y - cy) / ry
        if abs(dy) > 1:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        _set_span(y, int(cx - dx), int(cx + dx), color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def outlined_ellipse(cx, cy, rx, ry, color, width=5):
    ellipse(cx, cy, rx + width, ry + width, INK)
    ellipse(cx, cy, rx, ry, color)


def polygon(points, color, outline=None, width=5):
    """Scanline polygon fill; points in 1024-space."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _set_span(y, int(nodes[i]), int(nodes[i + 1]), color)
    if outline:
        for i in range(len(points)):
            line(points[i], points[(i + 1) % len(points)], width, outline)


def line(p1, p2, width, color):
    """Thick round-capped line, 1024-space."""
    x1, y1 = p1[0] * SS, p1[1] * SS
    x2, y2 = p2[0] * SS, p2[1] * SS
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist / (width * SS * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        circle((x1 + (x2 - x1) * t) / SS, (y1 + (y2 - y1) * t) / SS,
               width / 2, color)


def polyline(points, width, color):
    for i in range(len(points) - 1):
        line(points[i], points[i + 1], width, color)


def arc(cx, cy, r, a1, a2, width, color, ry=None):
    pts = []
    steps = 40
    for i in range(steps + 1):
        a = math.radians(a1 + (a2 - a1) * i / steps)
        pts.append((cx + r * math.cos(a), cy + (ry or r) * math.sin(a)))
    polyline(pts, width, color)


def wave(x0, x1, y, amp, wavelength, width, color):
    pts = []
    x = x0
    while x <= x1:
        pts.append((x, y + amp * math.sin((x - x0) / wavelength * 2 * math.pi)))
        x += 8
    polyline(pts, width, color)


def heat_wave(x, y0, y1, color):
    pts = []
    y = y0
    while y <= y1:
        pts.append((x + 9 * math.sin((y - y0) / 34.0 * 2 * math.pi), y))
        y += 6
    polyline(pts, 6, color)


def teardrop(cx, cy, r, color):
    """A sweat / melt drop: round bottom, pointed top."""
    polygon([(cx - r * 0.72, cy + r * 0.25), (cx, cy - r * 1.5),
             (cx + r * 0.72, cy + r * 0.25)], color)
    circle(cx, cy + r * 0.3, r * 0.78, color)
    circle(cx - r * 0.25, cy + r * 0.1, r * 0.22, SNOW)


def cone_with_scoop(cx, top_y, scoop_colors, scale=1.0):
    """An ice-cream cone: waffle triangle plus stacked scoops."""
    w = 34 * scale
    tip_y = top_y + 118 * scale
    polygon([(cx - w, top_y + 38 * scale), (cx + w, top_y + 38 * scale),
             (cx, tip_y)], CONE, outline=INK, width=4)
    # waffle cross-hatch
    for i in (-1, 0, 1):
        line((cx + i * 18 * scale - 8 * scale, top_y + 46 * scale),
             (cx + i * 7 * scale + 4 * scale, tip_y - 26 * scale),
             3.5, CONE_DARK)
        line((cx + i * 18 * scale + 8 * scale, top_y + 46 * scale),
             (cx + i * 7 * scale - 4 * scale, tip_y - 26 * scale),
             3.5, CONE_DARK)
    y = top_y + 34 * scale
    for color in scoop_colors:
        outlined_ellipse(cx, y, 36 * scale, 30 * scale, color, width=4)
        ellipse(cx - 12 * scale, y - 10 * scale, 13 * scale, 8 * scale, SNOW)
        y -= 42 * scale
    circle(cx, y + 14 * scale, 9 * scale, RED)  # cherry on top


def cloud(cx, cy, s):
    for dx, dy, rx, ry in ((-70, 12, 62, 30), (0, -12, 78, 40),
                           (72, 12, 60, 28), (0, 18, 95, 26)):
        ellipse(cx + dx * s, cy + dy * s, rx * s, ry * s, SNOW)


def draw_background():
    gradient(0, 445, SKY_TOP, SKY_BOT)
    gradient(430, 655, SEA_TOP, SEA_BOT)
    gradient(640, SIZE, SAND_TOP, SAND_BOT)

    # Sun with rays, top right, beaming a little too hard.
    sx, sy = 878, 132
    for k in range(12):
        a = math.radians(k * 30 + 8)
        inner, outer = 92, 128 if k % 2 == 0 else 112
        line((sx + inner * math.cos(a), sy + inner * math.sin(a)),
             (sx + outer * math.cos(a), sy + outer * math.sin(a)), 13, YELLOW)
    outlined_ellipse(sx, sy, 80, 80, SUN_CORE, width=5)
    ellipse(sx - 24, sy - 26, 30, 20, (255, 240, 170))
    circle(sx - 26, sy - 8, 7, INK)
    circle(sx + 26, sy - 8, 7, INK)
    arc(sx, sy + 12, 30, 15, 165, 7, INK)
    ellipse(sx - 48, sy + 16, 13, 8, CHEEK)
    ellipse(sx + 48, sy + 16, 13, 8, CHEEK)

    cloud(185, 105, 1.0)
    cloud(480, 72, 0.72)
    cloud(690, 150, 0.55)

    # Sea foam and sparkles.
    wave(0, SIZE, 448, 7, 150, 9, SNOW)
    wave(0, SIZE, 520, 6, 190, 6, (190, 240, 245))
    wave(0, SIZE, 596, 6, 170, 6, (190, 240, 245))
    wave(0, SIZE, 650, 8, 160, 12, SNOW)

    seed = 1234567

    def rnd():
        nonlocal seed
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        return seed / 0x7FFFFFFF

    for _ in range(90):  # sea sparkles
        x, y = rnd() * SIZE, 465 + rnd() * 165
        line((x, y), (x + 16 + rnd() * 22, y), 4, (210, 248, 250))
    for _ in range(260):  # sand speckles
        x, y = rnd() * SIZE, 665 + rnd() * 345
        circle(x, y, 2.5 + rnd() * 2.5,
               (232, 192, 112) if rnd() < 0.5 else (255, 238, 190))


def draw_cart():
    """Ice-cream cart on the left, striped awning, big cone sign."""
    # shadow
    ellipse(185, 872, 175, 30, (226, 172, 92))
    # poles
    line((62, 540), (62, 800), 10, INK)
    line((308, 540), (308, 800), 10, INK)
    # body
    polygon([(48, 640), (322, 640), (306, 828), (64, 828)], CREAM,
             outline=INK, width=6)
    polygon([(54, 742), (316, 742), (310, 800), (60, 800)], PINK)
    # glass case with scoops inside
    polygon([(66, 566), (304, 566), (316, 640), (54, 640)],
            (205, 242, 250), outline=INK, width=6)
    scoop_cols = [PINK, MINT, YELLOW, CHOCO, (170, 140, 240), RED]
    for i, col in enumerate(scoop_cols):
        outlined_ellipse(96 + i * 36, 612, 19, 17, col, width=3)
    line((92, 578), (140, 630), 7, SNOW)  # glass shine
    # awning: striped trapezoid with scalloped edge
    awning = [(30, 548), (340, 548), (306, 452), (64, 452)]
    polygon(awning, SNOW, outline=INK, width=6)
    for i in range(5):
        x_top = 64 + i * 48.4
        x_bot = 30 + i * 62
        if i % 2 == 0:
            polygon([(x_top, 452), (x_top + 48.4, 452),
                     (x_bot + 62, 548), (x_bot, 548)], PINK)
    for i in range(len(awning)):  # restore outline over the stripes
        line(awning[i], awning[(i + 1) % len(awning)], 6, INK)
    for i in range(6):  # scalloped valance along the front edge
        cx = 56 + i * 52
        outlined_ellipse(cx, 548, 27, 20, PINK if i % 2 == 0 else SNOW,
                         width=4)
    # big cone sign above the awning
    cone_with_scoop(185, 330, [MINT, PINK], scale=1.25)
    # wheels + handle
    outlined_ellipse(105, 852, 34, 34, INK, width=3)
    circle(105, 852, 15, CREAM)
    outlined_ellipse(272, 852, 34, 34, INK, width=3)
    circle(272, 852, 15, CREAM)
    line((322, 690), (366, 660), 9, INK)
    # little flag
    line((64, 452), (64, 392), 6, INK)
    polygon([(64, 392), (112, 404), (64, 418)], RED, outline=INK, width=3)


def draw_snowman():
    cx = 655
    # Melt puddle first: he is standing in himself.
    outlined_ellipse(cx, 958, 285, 52, PUDDLE, width=5)
    ellipse(cx - 90, 946, 120, 22, (196, 236, 250))
    ellipse(cx + 150, 966, 80, 16, (196, 236, 250))
    # shadow on sand
    ellipse(cx + 30, 940, 240, 34, (226, 172, 92))
    outlined_ellipse(cx, 958, 285, 52, PUDDLE, width=5)
    ellipse(cx - 90, 946, 120, 22, (196, 236, 250))

    # Arms behind the body: stick arms.
    # Viewer-left arm raised, holding the tray (drawn later, on top).
    line((530, 655), (462, 560), 15, BROWN)
    line((462, 560), (438, 528), 11, BROWN)
    # Viewer-right arm bent up for the thumbs-up.
    line((778, 650), (872, 612), 15, BROWN)
    line((872, 612), (898, 528), 13, BROWN)

    # Three snowballs, slumping: shade crescent + white offset up-left.
    for bx, by, rx, ry in ((cx, 848, 212, 138),      # base, spreading
                           (cx, 682, 158, 142),      # belly
                           (cx - 6, 470, 126, 118)):  # head, drooping
        outlined_ellipse(bx, by, rx, ry, SNOW_SHADE, width=6)
        ellipse(bx - rx * 0.10, by - ry * 0.12, rx * 0.92, ry * 0.92, SNOW)
        ellipse(bx - rx * 0.42, by - ry * 0.48, rx * 0.30, ry * 0.20, SNOW)

    # Melt drips: short, wavy, tapering runs with a blob at the end,
    # hugging the silhouette so they read as melting, not pillars.
    for dx, top, length, w in ((-120, 516, 52, 15), (116, 508, 66, 16),
                               (-150, 706, 78, 17), (148, 722, 58, 15)):
        for pass_color, shrink in ((INK, 0), ((224, 243, 252), 4.5)):
            steps = 14
            for i in range(steps + 1):
                t = i / steps
                x = cx + dx + 5 * math.sin(t * 5.2 + dx)
                r = max(3.0, w * (1.0 - 0.45 * t) - shrink)
                circle(x, top + length * t, r, pass_color)
        outlined_ellipse(cx + dx + 5 * math.sin(5.2 + dx),
                         top + length + 10, w * 0.62, w * 0.8,
                         (224, 243, 252), width=4)
    # Drips falling into the puddle.
    for dx, y in ((-205, 905), (215, 888), (120, 925)):
        teardrop(cx + dx, y, 15, PUDDLE)

    # Apron: proud first-day uniform, already soaked at the hem.
    polygon([(cx - 92, 612), (cx + 92, 612), (cx + 118, 800),
             (cx - 118, 800)], (255, 240, 246), outline=INK, width=6)
    polygon([(cx - 118, 800), (cx + 118, 800), (cx + 112, 762),
             (cx - 112, 762)], (205, 232, 246))  # wet hem
    line((cx - 92, 612), (cx - 60, 566), 9, PINK_DARK)   # straps
    line((cx + 92, 612), (cx + 60, 566), 9, PINK_DARK)
    polygon([(cx - 52, 700), (cx + 52, 700), (cx + 44, 776),
             (cx - 44, 776)], PINK, outline=INK, width=5)  # pocket
    cone_with_scoop(cx, 716, [SNOW], scale=0.42)  # pocket emblem
    circle(cx + 68, 648, 17, YELLOW)               # name badge
    arc(cx + 68, 648, 17, 0, 360, 4, INK)
    circle(cx + 68, 644, 4, INK)
    arc(cx + 68, 650, 8, 20, 160, 3.5, INK)

    # Bow tie at the neck.
    polygon([(cx, 578), (cx - 52, 552), (cx - 52, 604)], RED,
             outline=INK, width=4)
    polygon([(cx, 578), (cx + 52, 552), (cx + 52, 604)], RED,
             outline=INK, width=4)
    outlined_ellipse(cx, 578, 15, 15, PINK_DARK, width=4)

    # Coal buttons peeking beside the apron.
    circle(cx - 128, 640, 11, INK)
    circle(cx + 130, 660, 11, INK)

    # ---- Face: brave grin, pretending everything is fine. ----
    hx, hy = cx - 6, 470
    # eyebrows: determined, raised in the middle
    arc(hx - 48, hy - 52, 30, 195, 330, 9, INK, ry=20)
    arc(hx + 52, hy - 46, 30, 210, 345, 9, INK, ry=20)
    # eyes: left bright, right sliding a little down his cheek
    outlined_ellipse(hx - 48, hy - 22, 17, 21, INK, width=2)
    circle(hx - 54, hy - 30, 6, SNOW)
    line((hx + 52, hy - 34), (hx + 52, hy - 6), 10, SNOW_SHADE)
    outlined_ellipse(hx + 52, hy + 2, 17, 21, INK, width=2)
    circle(hx + 46, hy - 6, 6, SNOW)
    # rosy cheeks
    ellipse(hx - 84, hy + 34, 24, 15, CHEEK)
    ellipse(hx + 88, hy + 40, 24, 15, CHEEK)
    # carrot nose, drooping in the heat, with a drip on the tip
    polygon([(hx - 8, hy + 2), (hx + 118, hy + 44), (hx - 2, hy + 34)],
            CARROT, outline=INK, width=5)
    line((hx + 34, hy + 14), (hx + 30, hy + 30), 5, CARROT_DARK)
    line((hx + 68, hy + 26), (hx + 64, hy + 38), 5, CARROT_DARK)
    teardrop(hx + 112, hy + 66, 11, PUDDLE)
    # huge open grin with tongue and one brave tooth
    grin = []
    for i in range(21):
        a = math.radians(8 + 164 * i / 20)
        grin.append((hx - 6 + 62 * math.cos(a), hy + 52 + 37 * math.sin(a)))
    polygon([(hx - 68, hy + 52)] + grin + [(hx + 56, hy + 52)], MOUTH,
            outline=INK, width=5)
    ellipse(hx - 6, hy + 76, 30, 12, TONGUE)
    polygon([(hx - 40, hy + 52), (hx - 14, hy + 52), (hx - 18, hy + 72),
             (hx - 36, hy + 72)], SNOW)

    # Straw boater hat, sliding sideways as his head softens.
    hat_x, hat_y = hx - 34, hy - 108
    polygon([(hat_x - 62, hat_y), (hat_x + 62, hat_y),
             (hat_x + 52, hat_y - 52), (hat_x - 52, hat_y - 52)], STRAW,
             outline=INK, width=5)
    polygon([(hat_x - 58, hat_y - 16), (hat_x + 58, hat_y - 16),
             (hat_x + 62, hat_y), (hat_x - 62, hat_y)], RED)
    outlined_ellipse(hat_x, hat_y + 4, 108, 24, STRAW, width=5)
    arc(hat_x, hat_y + 4, 108, 0, 180, 4, CONE_DARK, ry=24)
    polygon([(hat_x - 56, hat_y - 20), (hat_x + 56, hat_y - 20),
             (hat_x + 58, hat_y - 4), (hat_x - 58, hat_y - 4)], RED)
    teardrop(hat_x + 96, hat_y + 34, 10, PUDDLE)  # drip off the brim

    # Sweat drops flying off: the pretense is costing him.
    teardrop(hx - 152, hy - 62, 16, PUDDLE)
    teardrop(hx + 150, hy - 84, 18, PUDDLE)
    teardrop(hx + 168, hy + 6, 14, PUDDLE)
    teardrop(hx - 162, hy + 30, 13, PUDDLE)

    # Heat waves rising off his head.
    heat_wave(hx + 96, hy - 196, hy - 128, (244, 140, 60))
    heat_wave(hx + 140, hy - 176, hy - 108, (244, 140, 60))

    # Tray of cones held high in the left twig hand.
    tx, ty = 432, 520
    for dx, cols in ((-72, [PINK]), (0, [MINT, YELLOW]), (72, [CHOCO])):
        cone_with_scoop(tx + dx, ty - 94, cols, scale=0.78)
    outlined_ellipse(tx, ty, 128, 24, (210, 220, 228), width=5)
    ellipse(tx - 30, ty - 6, 70, 10, SNOW)
    # twig fingers gripping the tray edge
    line((438, 528), (420, 548), 10, BROWN)
    line((438, 528), (452, 550), 10, BROWN)

    # Thumbs-up mitten on the right: "I'm fine. Totally fine."
    mx, my = 905, 492
    outlined_ellipse(mx, my + 26, 42, 46, SNOW, width=6)
    line((mx + 6, my - 6), (mx + 10, my - 66), 44, INK)   # thumb outline
    line((mx + 6, my - 6), (mx + 10, my - 66), 33, SNOW)   # thumb
    arc(mx - 8, my + 6, 30, 300, 80, 5, SNOW_SHADE, ry=34)
    line((mx - 34, my + 18), (mx - 12, my + 30), 5, SNOW_SHADE)


def draw_foreground():
    # Beach ball, bottom right.
    bx, by, br = 922, 918, 64
    outlined_ellipse(bx, by, br, br, SNOW, width=6)
    for a1, a2, col in ((-90, -30, RED), (30, 90, TEAL), (150, 210, YELLOW)):
        pts = [(bx, by)]
        for i in range(13):
            a = math.radians(a1 + (a2 - a1) * i / 12)
            pts.append((bx + (br - 4) * math.cos(a),
                        by + (br - 4) * math.sin(a)))
        polygon(pts, col)
    circle(bx, by, 13, SNOW)
    arc(bx, by, 13, 0, 360, 4, INK)

    # Bucket and spade, bottom left.
    polygon([(52, 918), (150, 918), (138, 992), (64, 992)], TEAL,
             outline=INK, width=6)
    outlined_ellipse(101, 918, 50, 14, (120, 225, 218), width=5)
    arc(101, 918, 52, 180, 360, 6, INK, ry=44)
    line((150, 940), (196, 892), 11, RED)
    polygon([(196, 892), (228, 862), (244, 886), (214, 912)], RED,
             outline=INK, width=4)

    # Starfish and shells on the sand.
    sx, sy = 330, 952
    pts = []
    for i in range(10):
        a = math.radians(-90 + i * 36)
        r = 42 if i % 2 == 0 else 18
        pts.append((sx + r * math.cos(a), sy + r * math.sin(a) * 0.82))
    polygon(pts, (250, 150, 90), outline=INK, width=4)
    circle(sx, sy, 6, (214, 110, 60))
    for x, y, col in ((430, 892, PINK), (250, 1010, (255, 200, 215)),
                      (980, 800, PINK)):
        outlined_ellipse(x, y, 22, 15, col, width=4)
        arc(x, y + 4, 13, 180, 360, 3.5, PINK_DARK, ry=9)


def downscale():
    """Average each 2x2 block: 2048x2048 -> 1024x1024."""
    out = bytearray(SIZE * SIZE * 3)
    row = W * 3
    for y in range(SIZE):
        r0 = (2 * y) * row
        r1 = r0 + row
        o = y * SIZE * 3
        for x in range(SIZE):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            j = o + x * 3
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] +
                          buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] +
                          buf[i1 + 2] + buf[i1 + 5]) >> 2
    return bytes(out)


def png_bytes(pixels):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)  # filter: none
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    draw_background()
    draw_cart()
    draw_snowman()
    draw_foreground()
    data = png_bytes(downscale())
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (SIZE, SIZE), (width, height)
    assert len(data) <= 1024 * 1024, len(data)
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        path = "./entry.png"
        with open(path, "wb") as fh:
            fh.write(data)
    print(f"wrote {path}: {width}x{height}, {len(data)} bytes")


if __name__ == "__main__":
    main()
