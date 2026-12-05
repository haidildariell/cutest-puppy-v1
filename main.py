#!/usr/bin/env python3
"""Draw the Cutest Puppy.

Pure-stdlib renderer: draws one cute puppy face filling a 1024x1024
canvas and writes a PNG by hand (zlib + struct, no third-party code).
Only writes /output/entry.png. Fully deterministic.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
OUT = "/output/entry.png"

img = bytearray(W * H * 3)

# ---------------------------------------------------------------- palette
BG_TOP = (255, 226, 190)
BG_BOT = (255, 204, 156)
FUR = (247, 206, 156)
FUR_DARK = (239, 185, 131)
FUR_OUTLINE = (201, 143, 90)
FACE_LIGHT = (251, 231, 200)
EAR = (169, 116, 63)
EAR_INNER = (201, 143, 90)
EYE_DARK = (43, 26, 18)
NOSE_PINK = (232, 122, 138)
TONGUE_PINK = (242, 125, 141)
BLUSH = (242, 160, 160)
BOW_RED = (232, 74, 95)
BOW_DARK = (201, 51, 71)
MOUTH = (122, 74, 43)
WHISKER = (138, 90, 51)
CREAM = (251, 227, 192)


def _clamp01(v):
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def _blend(x, y, r, g, b, a):
    if a <= 0.0 or x < 0 or x >= W or y < 0 or y >= H:
        return
    i = (y * W + x) * 3
    if a >= 1.0:
        img[i] = r
        img[i + 1] = g
        img[i + 2] = b
    else:
        img[i] = int(r * a + img[i] * (1.0 - a) + 0.5)
        img[i + 1] = int(g * a + img[i + 1] * (1.0 - a) + 0.5)
        img[i + 2] = int(b * a + img[i + 2] * (1.0 - a) + 0.5)


def circle(cx, cy, r, col, alpha=1.0):
    """Filled circle with a 1px soft edge."""
    rr, gg, bb = col
    y0 = max(0, int(cy - r - 2))
    y1 = min(H - 1, int(cy + r + 2))
    r_in = r - 1.0
    if alpha >= 1.0:
        rowcol = bytes((rr, gg, bb))
        for y in range(y0, y1 + 1):
            dy = y - cy
            rem_in = r_in * r_in - dy * dy
            if rem_in >= 0:
                dxin = int(math.sqrt(rem_in))
                xa = max(0, int(cx - dxin))
                xb = min(W - 1, int(cx + dxin))
                base = (y * W + xa) * 3
                img[base:(y * W + xb + 1) * 3] = rowcol * (xb - xa + 1)
            rem_out = (r + 1.0) * (r + 1.0) - dy * dy
            if rem_out > 0:
                dxout = int(math.sqrt(rem_out)) + 1
                xa2 = max(0, int(cx - dxout))
                xb2 = min(W - 1, int(cx + dxout))
                for x in range(xa2, xb2 + 1):
                    dx = x - cx
                    d = math.sqrt(dx * dx + dy * dy)
                    if d > r_in:
                        a = _clamp01(1.0 - (d - r_in))
                        if a > 0.0:
                            _blend(x, y, rr, gg, bb, a)
    else:
        for y in range(y0, y1 + 1):
            dy = y - cy
            for x in range(max(0, int(cx - r - 2)), min(W - 1, int(cx + r + 2)) + 1):
                dx = x - cx
                d = math.sqrt(dx * dx + dy * dy) - r
                if d < 1.0:
                    _blend(x, y, rr, gg, bb, alpha * _clamp01(1.0 - d))


def ellipse(cx, cy, rx, ry, col, alpha=1.0, rot=0.0):
    """Filled ellipse, optionally rotated, with a soft edge."""
    rr, gg, bb = col
    ca = math.cos(rot)
    sa = math.sin(rot)
    ex = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
    ey = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
    x0 = max(0, int(cx - ex - 2))
    x1 = min(W - 1, int(cx + ex + 2))
    y0 = max(0, int(cy - ey - 2))
    y1 = min(H - 1, int(cy + ey + 2))
    for y in range(y0, y1 + 1):
        dy = y - cy
        base_y = y * W
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d2 = u * u + v * v
            if d2 <= 0.9025:
                if alpha >= 1.0:
                    i = (base_y + x) * 3
                    img[i] = rr
                    img[i + 1] = gg
                    img[i + 2] = bb
                else:
                    _blend(x, y, rr, gg, bb, alpha)
            elif d2 < 1.0:
                t = 1.0 - math.sqrt(d2)
                _blend(x, y, rr, gg, bb, alpha * _clamp01(t * 20.0))


def _inside_poly(px, py, pts):
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py):
            xin = (xj - xi) * (py - yi) / (yj - yi) + xi
            if px < xin:
                inside = not inside
        j = i
    return inside


def poly(pts, col, alpha=1.0):
    """Filled polygon, 2x2 supersampled for smooth edges."""
    rr, gg, bb = col
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0 = max(0, int(min(xs)) - 1)
    x1 = min(W - 1, int(max(xs)) + 1)
    y0 = max(0, int(min(ys)) - 1)
    y1 = min(H - 1, int(max(ys)) + 1)
    offs = ((0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            cnt = 0
            for ox, oy in offs:
                if _inside_poly(x + ox, y + oy, pts):
                    cnt += 1
            if cnt:
                _blend(x, y, rr, gg, bb, alpha * cnt / 4.0)


def heart(cx, cy, s, col, alpha=1.0):
    pts = []
    for k in range(72):
        t = 2.0 * math.pi * k / 72.0
        hx = 16.0 * math.sin(t) ** 3
        hy = (13.0 * math.cos(t) - 5.0 * math.cos(2 * t)
              - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + hx * s / 16.0, cy - hy * s / 16.0))
    poly(pts, col, alpha)


def line(x0, y0, x1, y1, w, col, alpha=1.0):
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(dist * 1.5))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2.0, col, alpha)


def arc(cx, cy, r, a0, a1, w, col, alpha=1.0):
    span = abs(a1 - a0)
    steps = max(8, int(span * r))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), w / 2.0, col, alpha)


def sparkle(cx, cy, s, col, alpha=0.8):
    line(cx - s, cy, cx + s, cy, 3, col, alpha)
    line(cx, cy - s, cx, cy + s, 3, col, alpha)


# ---------------------------------------------------------------- drawing
def draw_background():
    for y in range(H):
        t = y / (H - 1)
        r = int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t)
        row = bytes((r, g, b))
        img[y * W * 3:(y + 1) * W * 3] = row * W
    # soft polka dots, deterministic grid
    for gy in range(6):
        for gx in range(7):
            px = 60 + gx * 150 + (40 if gy % 2 else 0)
            py = 55 + gy * 170
            if 300 < px < 730 and 180 < py < 800:
                continue
            circle(px, py, 15, (255, 255, 255), 0.20)
            circle(px + 55, py + 60, 10, (255, 190, 140), 0.25)


def draw():
    draw_background()
    # floating hearts + sparkles in the warm background
    heart(150, 170, 34, TONGUE_PINK, 0.90)
    heart(875, 150, 40, BOW_RED, 0.85)
    heart(105, 830, 26, NOSE_PINK, 0.85)
    heart(920, 830, 26, BOW_RED, 0.80)
    sparkle(185, 265, 16, (255, 255, 255), 0.75)
    sparkle(845, 255, 14, (255, 255, 255), 0.75)
    sparkle(700, 110, 12, (255, 255, 255), 0.70)

    # soft shadow under the paws
    ellipse(512, 985, 330, 42, (120, 70, 40), 0.10)

    # chest, peeking below the head
    ellipse(512, 905, 255, 175, CREAM)
    ellipse(512, 905, 255, 175, FUR_OUTLINE, 0.0)  # no-op guard

    # floppy ears hanging down beside the cheeks
    ellipse(205, 480, 88, 245, EAR, 1.0, -0.18)
    ellipse(819, 480, 88, 245, EAR, 1.0, 0.18)
    ellipse(222, 500, 52, 185, EAR_INNER, 1.0, -0.18)
    ellipse(802, 500, 52, 185, EAR_INNER, 1.0, 0.18)

    # head: outline ring then fur
    circle(512, 470, 328, FUR_OUTLINE)
    circle(512, 470, 318, FUR)

    # forehead tuft, small and low
    ellipse(472, 172, 22, 40, FUR_DARK, 1.0, -0.30)
    ellipse(512, 158, 22, 44, FUR_DARK, 1.0, 0.0)
    ellipse(552, 172, 22, 40, FUR_DARK, 1.0, 0.30)

    # faint fur speckles (fixed-seed, deterministic)
    seed = 123456789

    def rnd():
        nonlocal seed
        seed = (1103515245 * seed + 12345) & 0x7FFFFFFF
        return seed / 0x7FFFFFFF

    for _ in range(420):
        a = rnd() * 2.0 * math.pi
        rr = 60.0 + rnd() * 245.0
        px = 512 + rr * math.cos(a)
        py = 470 + rr * math.sin(a) * 0.95
        if (px - 512) ** 2 + (py - 470) ** 2 > 300 * 300:
            continue
        if 300 < px < 724 and 330 < py < 760:
            continue
        circle(px, py, 2.5, FUR_DARK, 0.10)

    # lighter face patch
    ellipse(512, 540, 245, 205, FACE_LIGHT)

    # eye patches + big round eyes with highlights
    ellipse(392, 440, 80, 88, FUR_DARK)
    ellipse(632, 440, 80, 88, FUR_DARK)
    circle(392, 440, 58, EYE_DARK)
    circle(632, 440, 58, EYE_DARK)
    circle(374, 420, 18, (255, 255, 255))
    circle(614, 420, 18, (255, 255, 255))
    circle(408, 458, 8, (255, 255, 255))
    circle(648, 458, 8, (255, 255, 255))

    # happy raised eyebrows
    arc(392, 452, 78, math.pi * 1.15, math.pi * 1.85, 9, MOUTH)
    arc(632, 452, 78, math.pi * 1.15, math.pi * 1.85, 9, MOUTH)

    # muzzle, nose, mouth, tongue
    circle(455, 645, 64, FACE_LIGHT)
    circle(569, 645, 64, FACE_LIGHT)
    ellipse(512, 718, 42, 54, TONGUE_PINK)
    line(512, 690, 512, 748, 5, (214, 96, 112), 0.8)
    heart(512, 588, 52, NOSE_PINK)
    circle(496, 572, 9, (255, 255, 255), 0.85)
    line(512, 622, 512, 662, 7, MOUTH)
    arc(470, 622, 46, math.pi * 0.15, math.pi * 0.62, 7, MOUTH)
    arc(554, 622, 46, math.pi * 0.38, math.pi * 0.85, 7, MOUTH)

    # freckles on the muzzle
    for fx, fy in ((420, 660), (448, 678), (604, 660), (576, 678),
                   (436, 632), (588, 632)):
        circle(fx, fy, 4, MOUTH, 0.55)

    # blush cheeks
    ellipse(322, 598, 58, 34, BLUSH, 0.55)
    ellipse(702, 598, 58, 34, BLUSH, 0.55)

    # whiskers
    for sx in (-1, 1):
        line(512 + sx * 118, 632, 512 + sx * 218, 606, 4, WHISKER, 0.45)
        line(512 + sx * 118, 652, 512 + sx * 222, 652, 4, WHISKER, 0.45)
        line(512 + sx * 118, 672, 512 + sx * 218, 698, 4, WHISKER, 0.45)

    # red bow on the left ear side of the head
    poly([(312, 205), (222, 148), (238, 252)], BOW_RED)
    poly([(312, 205), (402, 150), (390, 248)], BOW_RED)
    poly([(312, 205), (268, 268), (330, 292)], BOW_DARK)
    circle(312, 205, 24, BOW_DARK)
    circle(312, 205, 15, BOW_RED)

    # front paws at the bottom
    ellipse(405, 952, 122, 64, FUR_OUTLINE)
    ellipse(619, 952, 122, 64, FUR_OUTLINE)
    ellipse(405, 950, 114, 56, CREAM)
    ellipse(619, 950, 114, 56, CREAM)
    for px in (375, 405, 435):
        line(px, 922, px, 952, 5, FUR_OUTLINE, 0.7)
    for px in (589, 619, 649):
        line(px, 922, px, 952, 5, FUR_OUTLINE, 0.7)


# ---------------------------------------------------------------- PNG out
def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += img[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, data):
        out = struct.pack(">I", len(data)) + typ + data
        out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def main():
    draw()
    write_png(OUT)


if __name__ == "__main__":
    main()
