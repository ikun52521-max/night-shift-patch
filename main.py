#!/usr/bin/env python3
"""Night Shift Operator mission patch.

Draws one original retro-futuristic mission patch (1024x1024 PNG) using
only the Python standard library. The scene is rendered on a supersampled
canvas and box-downsampled, which gives clean anti-aliased edges without
any third-party imaging library.
"""
import math
import os
import struct
import zlib

SS = 3                 # supersampling factor
W = H = 1024
SW = W * SS

# --- palette: deliberate, limited, high contrast ---------------------------
INK    = (10, 16, 38)      # near-black navy (lettering, visor)
BG     = (7, 10, 24)       # square ground outside the patch
SKY    = (16, 32, 66)      # inner night sky
SKY2   = (23, 47, 92)      # lighter sky band
CREAM  = (244, 231, 199)   # patch cloth / moon / helmet
ORANGE = (228, 84, 44)     # burnt orange suit + rings
AMBER  = (255, 183, 64)    # glowing eyes / lights
TEAL   = (46, 196, 182)    # orbit ring accent
RED    = (178, 44, 44)     # deep red stripe

canvas = bytearray(SW * SW * 3)


def put_span(y, x0, x1, col):
    if y < 0 or y >= SW:
        return
    x0 = max(0, int(x0)); x1 = min(SW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    canvas[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def fill_rect(x, y, w, h, col):
    for yy in range(int(y * SS), int((y + h) * SS)):
        put_span(yy, x * SS, (x + w) * SS - 1, col)


def fill_circle(cx, cy, r, col):
    cx *= SS; cy *= SS; r *= SS
    for yy in range(int(cy - r), int(cy + r) + 1):
        dy = yy - cy
        dx = math.sqrt(max(0.0, r * r - dy * dy))
        put_span(yy, cx - dx, cx + dx, col)


def annulus(cx, cy, r_out, r_in, col):
    """Filled ring between r_in and r_out (used to re-mask the scene)."""
    cx *= SS; cy *= SS; r_out *= SS; r_in *= SS
    for yy in range(int(cy - r_out), int(cy + r_out) + 1):
        dy = yy - cy
        dxo = math.sqrt(max(0.0, r_out * r_out - dy * dy))
        if abs(dy) < r_in:
            dxi = math.sqrt(r_in * r_in - dy * dy)
            put_span(yy, cx - dxo, cx - dxi, col)
            put_span(yy, cx + dxi, cx + dxo, col)
        else:
            put_span(yy, cx - dxo, cx + dxo, col)


def fill_poly(pts, col):
    pts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]; x1, y1 = pts[(i + 1) % n]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            put_span(yy, nodes[i], nodes[i + 1], col)


def thick_line(x0, y0, x1, y1, width, col):
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * width / 2, dx / ln * width / 2
    fill_poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
               (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], col)
    fill_circle(x0, y0, width / 2, col)
    fill_circle(x1, y1, width / 2, col)


def rounded_rect(x, y, w, h, r, col):
    fill_rect(x + r, y, w - 2 * r, h, col)
    fill_rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        fill_circle(cx, cy, r, col)


def sparkle(cx, cy, r, col):
    """Four-point retro star."""
    k = r * 0.22
    fill_poly([(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k),
               (cx, cy + r), (cx - k, cy + k), (cx - r, cy), (cx - k, cy - k)], col)


# --- 5x7 block lettering ----------------------------------------------------
FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    '2': ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    '0': ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    '8': ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    '4': ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    '*': ["00000", "10101", "01110", "11111", "01110", "10101", "00000"],
    ' ': ["00000"] * 7,
}


def arc_text(text, cx, cy, radius, centre_deg, flip, col, scale=8.5):
    """Letters set along a circular arc, upright relative to the radius.

    flip=False: text across the top, reading left to right.
    flip=True:  text across the bottom, still reading left to right.
    """
    # theta: standard polar angle (x right, y down). Top text is centred at
    # theta=-90deg and reads with theta increasing; bottom text is centred
    # at theta=+90deg and reads with theta decreasing, letters' tops
    # pointing at the patch centre so they stay upright to read.
    step = math.degrees((6.9 * scale) / radius)
    span = step * (len(text) - 1)
    for i, ch in enumerate(text):
        if not flip:
            theta = math.radians(-90 + centre_deg - span / 2 + i * step)
            ux, uy = -math.sin(theta), math.cos(theta)   # reading direction
            vx, vy = math.cos(theta), math.sin(theta)    # letter up = outward
        else:
            theta = math.radians(90 + centre_deg + span / 2 - i * step)
            ux, uy = math.sin(theta), -math.cos(theta)
            vx, vy = -math.cos(theta), -math.sin(theta)  # letter up = inward
        gx = cx + radius * math.cos(theta)
        gy = cy + radius * math.sin(theta)
        glyph = FONT[ch]
        for row in range(7):
            for col_i in range(5):
                if glyph[row][col_i] != '1':
                    continue
                lu = (col_i - 2) * scale
                lv = (3 - row) * scale
                px = gx + ux * lu + vx * lv
                py = gy + uy * lu + vy * lv
                s = scale * 0.54
                fill_poly([(px + ux * a + vx * b, py + uy * a + vy * b)
                           for a, b in ((-s, -s), (s, -s), (s, s), (-s, s))], col)


def draw():
    cx = cy = 512

    # square ground + faint halftone dots in the corners
    fill_rect(0, 0, W, H, BG)
    for gy in range(36, H, 72):
        for gx in range(36 + (36 if (gy // 72) % 2 else 0), W, 72):
            if math.hypot(gx - cx, gy - cy) > 500:
                fill_circle(gx, gy, 4, (28, 38, 72))

    # patch body: cream cloth, orange edge, cream lettering band, night sky
    fill_circle(cx, cy, 484, CREAM)
    fill_circle(cx, cy, 470, ORANGE)
    fill_circle(cx, cy, 442, CREAM)
    fill_circle(cx, cy, 352, ORANGE)
    fill_circle(cx, cy, 340, SKY)

    # --- inside the sky disc (re-masked by the band afterwards) ---
    # retro horizon stripes behind the operator
    fill_rect(172, 648, 680, 26, RED)
    fill_rect(172, 682, 680, 20, ORANGE)
    fill_rect(172, 710, 680, 15, AMBER)
    fill_rect(172, 733, 680, 11, TEAL)
    # lighter sky glow behind the helmet
    fill_circle(cx, 452, 218, SKY2)

    # stars
    stars = [(268, 300, 5), (330, 238, 4), (700, 262, 5), (762, 348, 4),
             (742, 470, 4), (252, 452, 4), (300, 560, 4), (724, 574, 5),
             (408, 226, 4), (618, 222, 4), (662, 318, 3), (356, 330, 3)]
    for sx, sy, sr in stars:
        fill_circle(sx, sy, sr, CREAM)
    sparkle(724, 300, 26, AMBER)
    sparkle(282, 386, 20, CREAM)
    sparkle(690, 620, 16, CREAM)

    # crescent moon, upper left
    fill_circle(336, 316, 54, CREAM)
    fill_circle(364, 298, 47, SKY)

    # orbit ring sweeping behind / around the operator
    pts = []
    for t in range(0, 361, 4):
        a = math.radians(t)
        # tilted ellipse
        ex, ey = 300 * math.cos(a), 92 * math.sin(a)
        rot = math.radians(-16)
        pts.append((cx + ex * math.cos(rot) - ey * math.sin(rot),
                    512 + ex * math.sin(rot) + ey * math.cos(rot)))
    for i in range(len(pts) - 1):
        thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 9, TEAL)
    # satellite riding the ring (upper right of the sweep)
    fill_circle(764, 398, 17, CREAM)
    fill_circle(764, 398, 17 - 6, ORANGE)

    # --- the operator ---
    # torso: orange flight suit, broad trapezoid shoulders
    fill_poly([(398, 612), (626, 612), (700, 852), (324, 852)], ORANGE)
    fill_poly([(398, 612), (626, 612), (656, 730), (368, 730)], RED)
    # chest badge: cream disc, navy crescent, amber star
    fill_circle(cx, 764, 52, CREAM)
    fill_circle(cx, 764, 42, INK)
    fill_circle(cx - 6, 764, 26, AMBER)
    fill_circle(cx + 8, 754, 22, INK)
    sparkle(cx + 20, 788, 11, CREAM)
    # suit details: chest lights + zipper line
    thick_line(cx, 680, cx, 706, 8, INK)
    for lx, lc in ((420, TEAL), (452, AMBER), (572, AMBER), (604, TEAL)):
        fill_circle(lx, 700, 11, INK)
        fill_circle(lx, 700, 7, lc)

    # helmet dome (cream shell) with orange ear caps
    fill_circle(cx - 158, 486, 40, ORANGE)
    fill_circle(cx + 158, 486, 40, ORANGE)
    fill_circle(cx - 158, 486, 20, INK)
    fill_circle(cx + 158, 486, 20, INK)
    fill_circle(cx, 470, 168, CREAM)
    # dome stripe
    for t in range(195, 346, 4):
        a = math.radians(t)
        fill_circle(cx + 150 * math.cos(a), 470 + 150 * math.sin(a), 13, ORANGE)
    # antenna with amber beacon
    thick_line(cx + 96, 352, cx + 140, 262, 13, CREAM)
    fill_circle(cx + 146, 250, 24, AMBER)
    fill_circle(cx + 146, 250, 24 - 9, ORANGE)

    # visor: big dark rounded shape, glowing amber eyes, grille mouth
    rounded_rect(cx - 122, 396, 244, 176, 78, INK)
    # visor sheen
    fill_poly([(cx - 88, 548), (cx - 34, 412), (cx - 12, 412), (cx - 64, 548)],
              (30, 46, 86))
    # eyes: two bright amber discs with ink pupils, calm night-shift gaze
    for ex in (cx - 56, cx + 56):
        fill_circle(ex, 472, 30, AMBER)
        fill_circle(ex, 472, 13, INK)
        fill_circle(ex - 8, 462, 6, CREAM)
    # brow line
    thick_line(cx - 92, 424, cx + 92, 424, 10, TEAL)
    # mouth grille
    for i in range(5):
        gx = cx - 44 + i * 22
        thick_line(gx, 526, gx, 550, 9, TEAL)
    # cheek lights
    fill_circle(cx - 96, 522, 9, ORANGE)
    fill_circle(cx + 96, 522, 9, ORANGE)

    # re-mask everything outside the sky disc with the lettering band
    annulus(cx, cy, 442, 340, CREAM)
    annulus(cx, cy, 352, 340, ORANGE)
    annulus(cx, cy, 484, 442, ORANGE)
    annulus(cx, cy, 484, 470, CREAM)
    # stitched edge: dashed ink ring just inside the rim
    for t in range(0, 360, 6):
        a = math.radians(t)
        fill_circle(cx + 458 * math.cos(a), cy + 458 * math.sin(a), 4, INK)

    # lettering on the cream band
    arc_text("NIGHT SHIFT", cx, cy, 396, 0, False, INK, scale=8.6)
    arc_text("OPERATOR 2084", cx, cy, 396, 0, True, INK, scale=7.8)
    # orange star separators at the sides
    sparkle(cx - 396, cy, 24, ORANGE)
    sparkle(cx + 396, cy, 24, ORANGE)


def downsample():
    """Box-downsample SSx canvas to 1024x1024 RGB bytes."""
    out = bytearray(W * H * 3)
    n = SS * SS
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            base = (y * SS * SW + x * SS) * 3
            for dy in range(SS):
                i = base + dy * SW * 3
                for dx in range(SS):
                    j = i + dx * 3
                    r += canvas[j]; g += canvas[j + 1]; b += canvas[j + 2]
            o = (y * W + x) * 3
            out[o] = r // n; out[o + 1] = g // n; out[o + 2] = b // n
    return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    rgb = downsample()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        out_dir = "."
    write_png(os.path.join(out_dir, "entry.png"), rgb)


if __name__ == "__main__":
    main()
