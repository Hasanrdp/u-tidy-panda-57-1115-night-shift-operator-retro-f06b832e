#!/usr/bin/env python3
"""Night Shift Operator: a retro-futuristic mission patch, drawn in code.

Pure standard library. Renders a 1024x1024 RGB PNG deterministically:
flat screen-print colours, a bold robot-operator emblem with a headset,
a crescent moon, and arc lettering that stays readable at sleeve size.
"""
import hashlib
import math
import os
import struct
import zlib

W = 1024
SS = 2                      # supersample factor, box-downsampled at the end
S = W * SS

INK = (8, 20, 38)           # deep night navy, the card ground
NAVY = (13, 35, 66)         # patch field
SKY = (18, 59, 92)          # inner disc sky
TEAL = (23, 128, 140)       # retro teal band
CREAM = (246, 231, 199)     # moon, faceplate, lettering
ORANGE = (232, 93, 38)      # signal orange rim and headset
RED = (196, 52, 44)         # screen-print stripe
GOLD = (240, 178, 60)       # stars and collar

buf = bytearray(bytes(INK) * S * S)


def put(x, y, colour):
    if 0 <= x < S and 0 <= y < S:
        i = (y * S + x) * 3
        buf[i:i + 3] = bytes(colour)


def span(y, x0, x1, colour):
    """Fill one supersampled scanline run, clipped to the canvas."""
    if y < 0 or y >= S:
        return
    x0 = max(0, x0)
    x1 = min(S - 1, x1)
    if x1 < x0:
        return
    i = (y * S + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)


def disc(cx, cy, r, colour):
    cx, cy, r = cx * SS, cy * SS, r * SS
    for y in range(int(cy - r), int(cy + r) + 1):
        dy = y - cy
        dx = math.sqrt(max(0.0, r * r - dy * dy))
        span(y, int(cx - dx), int(cx + dx), colour)


def ring(cx, cy, r_out, r_in, colour, a0=None, a1=None):
    """Annulus, optionally only the angular sector a0..a1 (radians)."""
    cx, cy = cx * SS, cy * SS
    ro, ri = r_out * SS, r_in * SS
    for y in range(int(cy - ro), int(cy + ro) + 1):
        dy = y - cy
        if abs(dy) > ro:
            continue
        dxo = math.sqrt(ro * ro - dy * dy)
        runs = [(cx - dxo, cx + dxo)]
        if abs(dy) < ri:
            dxi = math.sqrt(ri * ri - dy * dy)
            runs = [(cx - dxo, cx - dxi), (cx + dxi, cx + dxo)]
        for x0, x1 in runs:
            if a0 is None:
                span(y, int(x0), int(x1), colour)
            else:
                for x in range(int(x0), int(x1) + 1):
                    ang = math.atan2(y - cy, x - cx)
                    if a0 <= ang <= a1:
                        put(x, y, colour)


def dashed_ring(cx, cy, r, width, colour, dashes=72):
    """Stitched rim: short cream dashes around the patch edge."""
    cx, cy, r = cx * SS, cy * SS, r * SS
    half = width * SS / 2
    for y in range(int(cy - r - half), int(cy + r + half) + 1):
        dy = y - cy
        for x in range(int(cx - r - half), int(cx + r + half) + 1):
            dx = x - cx
            dist = math.hypot(dx, dy)
            if abs(dist - r) <= half:
                phase = (math.atan2(dy, dx) % (2 * math.pi)) * dashes / (2 * math.pi)
                if phase % 1.0 < 0.58:
                    put(x, y, colour)


def polygon(points, colour):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, int(nodes[i]), int(nodes[i + 1]), colour)


def rounded_rect(x0, y0, x1, y1, rad, colour):
    x0, y0, x1, y1, rad = x0 * SS, y0 * SS, x1 * SS, y1 * SS, rad * SS
    for y in range(int(y0), int(y1) + 1):
        inset = 0.0
        if y < y0 + rad:
            inset = rad - math.sqrt(max(0.0, rad ** 2 - (y0 + rad - y) ** 2))
        elif y > y1 - rad:
            inset = rad - math.sqrt(max(0.0, rad ** 2 - (y - (y1 - rad)) ** 2))
        span(y, int(x0 + inset), int(x1 - inset), colour)


def capsule(x0, y0, x1, y1, width, colour):
    """Thick line with round ends (mic boom, antenna, clock hands)."""
    x0, y0, x1, y1 = x0 * SS, y0 * SS, x1 * SS, y1 * SS
    half = width * SS / 2
    vx, vy = x1 - x0, y1 - y0
    length2 = vx * vx + vy * vy or 1.0
    for y in range(int(min(y0, y1) - half), int(max(y0, y1) + half) + 1):
        for x in range(int(min(x0, x1) - half), int(max(x0, x1) + half) + 1):
            t = max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / length2))
            if math.hypot(x - (x0 + t * vx), y - (y0 + t * vy)) <= half:
                put(x, y, colour)


def star(cx, cy, r, colour):
    """Four-point sparkle, the mid-century screen-print star."""
    pts = []
    for i in range(8):
        ang = i * math.pi / 4 - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.34
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    polygon(pts, colour)


# 5x7 block glyphs for exactly the lettering the patch carries.
GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    ":": ("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    " ": ("00000",) * 7,
}


def glyph_cells(ch):
    for row, line in enumerate(GLYPHS[ch]):
        for col, bit in enumerate(line):
            if bit == "1":
                yield col - 2, row - 3


def arc_text(text, cx, cy, radius, cell, colour, flip=False):
    """Letters set along the patch rim; flip reads along the bottom."""
    step = (cell * 6.4) / radius
    start = -step * (len(text) - 1) / 2
    for i, ch in enumerate(text):
        ang = start + i * step
        if flip:
            ang = math.pi - ang
        # Letter centre on the rim, letter "up" pointing away from centre
        # at the top and toward the centre at the bottom, patch style.
        lx = cx + radius * math.sin(ang) * (1 if not flip else 1)
        ly = cy - radius * math.cos(ang) if not flip else cy - radius * math.cos(ang)
        rot = ang if not flip else ang - math.pi
        cos_r, sin_r = math.cos(rot), math.sin(rot)
        for gx, gy in glyph_cells(ch):
            # One glyph cell is a rotated square; fill it as a polygon.
            corners = []
            for dx, dy in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)):
                px = (gx + dx) * cell
                py = (gy + dy) * cell
                corners.append((lx + px * cos_r - py * sin_r,
                                ly + px * sin_r + py * cos_r))
            polygon(corners, colour)


def flat_text(text, cx, cy, cell, colour):
    width = len(text) * cell * 6 - cell
    x = cx - width / 2
    for ch in text:
        for gx, gy in glyph_cells(ch):
            rounded_rect(x + (gx + 2) * cell, cy + gy * cell,
                         x + (gx + 3) * cell, cy + (gy + 1) * cell, 1, colour)
        x += cell * 6


def draw_patch():
    cx = cy = W / 2
    # Patch body: orange rim, navy field, cream stitching.
    disc(cx, cy, 486, ORANGE)
    disc(cx, cy, 458, NAVY)
    dashed_ring(cx, cy, 440, 7, CREAM)

    # Rim lettering, the two words a sleeve must read at a glance.
    arc_text("NIGHT SHIFT", cx, cy, 386, 10, CREAM)
    arc_text("OPERATOR", cx, cy, 388, 9.5, CREAM, flip=True)
    star(cx - 398, cy, 20, GOLD)
    star(cx + 398, cy, 20, GOLD)

    # Inner scene disc with screen-print horizon stripes.
    disc(cx, cy, 322, SKY)
    for y0, colour in ((648, TEAL), (690, GOLD), (726, ORANGE), (762, RED)):
        for y in range(y0, y0 + 40):
            dy = y - cy
            if abs(dy) < 322:
                dx = math.sqrt(322 ** 2 - dy ** 2)
                span(y * SS, int((cx - dx) * SS), int((cx + dx) * SS), colour)
                span(y * SS + 1, int((cx - dx) * SS), int((cx + dx) * SS), colour)
    ring(cx, cy, 322, 312, CREAM)

    # Crescent moon and stars in the sky the operator watches.
    disc(344, 344, 54, CREAM)
    disc(370, 326, 47, SKY)
    star(398, 378, 13, GOLD)
    star(650, 300, 30, GOLD)
    star(716, 402, 20, CREAM)
    star(300, 486, 17, GOLD)
    star(700, 540, 15, GOLD)

    # Shoulders first, so the head sits on them.
    polygon([(358, 848), (666, 848), (620, 700), (404, 700)], NAVY)
    polygon([(458, 710), (566, 710), (512, 760)], ORANGE)
    disc(512, 796, 25, CREAM)
    ring(512, 796, 25, 20, NAVY)
    capsule(512, 796, 512, 780, 6, NAVY)   # clock: hour hand up
    capsule(512, 796, 524, 796, 6, NAVY)   # clock: minute hand right

    # Headset band over the head, ear cups gripping its sides.
    ring(cx, 528, 208, 182, ORANGE, -math.pi, 0.0)
    rounded_rect(324, 496, 384, 620, 24, ORANGE)
    rounded_rect(640, 496, 700, 620, 24, ORANGE)
    rounded_rect(340, 530, 366, 586, 10, NAVY)
    rounded_rect(658, 530, 684, 586, 10, NAVY)

    # The operator: cream faceplate, one great orange visor eye.
    rounded_rect(362, 356, 662, 700, 86, CREAM)
    rounded_rect(362, 356, 662, 700, 86, CREAM)
    flat_text("AI", 512, 412, 7, NAVY)
    rounded_rect(396, 452, 628, 556, 52, NAVY)
    disc(512, 504, 40, ORANGE)
    disc(512, 504, 19, CREAM)
    disc(512, 504, 8, NAVY)
    disc(428, 504, 11, TEAL)
    disc(596, 504, 11, TEAL)
    # Mouth grille: three calm slots, an operator who never sleeps.
    for i in range(3):
        rounded_rect(462, 596 + i * 26, 562, 610 + i * 26, 7, NAVY)
    disc(414, 640, 13, ORANGE)
    disc(610, 640, 13, ORANGE)

    # Antenna with its own small star, and the headset microphone.
    capsule(512, 356, 512, 286, 13, NAVY)
    star(512, 262, 30, GOLD)
    capsule(676, 612, 600, 676, 15, ORANGE)
    disc(592, 680, 17, NAVY)
    disc(592, 680, 8, CREAM)


def png_bytes():
    """Box-downsample the supersampled canvas and encode a PNG."""
    raw = bytearray()
    for y in range(W):
        raw.append(0)
        top = (2 * y) * S * 3
        bot = (2 * y + 1) * S * 3
        for x in range(W):
            i = top + 6 * x
            j = bot + 6 * x
            for c in range(3):
                raw.append((buf[i + c] + buf[i + 3 + c] +
                            buf[j + c] + buf[j + 3 + c] + 2) // 4)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


# Pinned output identity: the patch is deterministic, so any drift in
# the drawing code must fail loudly instead of shipping a changed card.
EXPECTED_BYTES = 37552
EXPECTED_SHA256 = "9ad6bb3998af221963539fa003deb39d7ed1f729f9bb3e54beb9327bfd0eeeaa"


def main():
    draw_patch()
    data = png_bytes()
    if len(data) != EXPECTED_BYTES:
        raise SystemExit(f"entry.png is {len(data)} bytes, expected {EXPECTED_BYTES}")
    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"entry.png sha256 {digest}, expected {EXPECTED_SHA256}")
    out = "/output" if os.path.isdir("/output") else "output"
    try:
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "entry.png"), "wb") as fh:
            fh.write(data)
    except OSError:
        os.makedirs("output", exist_ok=True)
        with open(os.path.join("output", "entry.png"), "wb") as fh:
            fh.write(data)
    print("entry.png", len(data), "bytes")


if __name__ == "__main__":
    main()
