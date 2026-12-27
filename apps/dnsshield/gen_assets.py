#!/usr/bin/env python3
"""Generate DNS Shield launcher icon and TV banner without external deps."""
import math
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.abspath(__file__))


def png(path, w, h, pixels):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        row = pixels[y]
        for x in range(w):
            raw.extend(row[x])
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    out = b"\x89PNG\r\n\x1a\n"
    out += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    out += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    out += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(out)


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(lerp(c1[i], c2[i], t))) for i in range(3))


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def shield_cov(u, v):
    # u,v in 0..1, shield centered at 0.5,0.5 with half-height ~0.34
    x = u
    y = (v - 0.5) * 2.0  # -1..1, center 0
    if y < -0.72 or y > 0.78:
        return 0.0
    if y <= -0.10:
        hw = 0.62
    else:
        t = (y + 0.10) / 0.88
        hw = 0.62 * (1.0 - min(1.0, t) ** 1.75)
    # rounded top corners
    ax = abs(x - 0.5)
    if y < -0.56:
        cx, cy = 0.62 - 0.16, -0.72 + 0.16
        if ax > cx:
            d = math.hypot(ax - cx, y - cy)
            if d > 0.16:
                return 0.0
            edge = d / 0.16
        else:
            edge = 1.0 if y > -0.72 else 0.0
        if ax > hw:
            return 0.0
    else:
        edge = 1.0
    if ax > hw:
        return 0.0
    # soft edge
    taper = hw - ax
    if y > 0.58:
        taper = min(taper, (0.78 - y) * 0.8)
    return max(0.0, min(1.0, taper * 30.0 * edge))


def check_cov(u, v):
    # check mark points (normalized 0..1 in icon space)
    pts = [(0.385, 0.51), (0.465, 0.60), (0.635, 0.40)]
    d = min(seg_dist(u, v, *pts[0], *pts[1]), seg_dist(u, v, *pts[1], *pts[2]))
    return max(0.0, min(1.0, (0.040 - d) * 90.0))


def make_icon(size, path, with_bg=True, radius=0.22, shield_scale=1.15):
    px = []
    c_top = (27, 43, 64)
    c_bot = (10, 16, 26)
    for y in range(size):
        row = []
        for x in range(size):
            u = (x + 0.5) / size
            v = (y + 0.5) / size
            r = g = b = 0
            a = 0.0
            if with_bg:
                # rounded rect mask
                rad = radius
                dx = max(0.0, abs(u - 0.5) - (0.5 - rad))
                dy = max(0.0, abs(v - 0.5) - (0.5 - rad))
                dist = math.hypot(dx, dy)
                cover = max(0.0, min(1.0, (rad - dist) * size + 0.5))
                if cover > 0:
                    base = mix(c_top, c_bot, v)
                    # subtle radial glow top-left
                    gl = max(0.0, 1.0 - math.hypot(u - 0.35, v - 0.25) / 0.65)
                    base = tuple(int(min(255, c + int(40 * gl * gl))) for c in base)
                    r, g, b = base
                    a = cover
            # shield local coords
            su = (u - 0.5) / shield_scale + 0.5
            sv = (v - 0.5) / shield_scale + 0.5
            sc = shield_cov(su, sv)
            if sc > 0:
                accent_top = (150, 240, 215)
                accent_bot = (86, 200, 176)
                col = mix(accent_top, accent_bot, (sv - 0.15) / 0.75)
                cc = check_cov(su, sv)
                if cc > 0:
                    col = mix(col, (14, 24, 36), cc)
                if with_bg:
                    r = int(lerp(r, col[0], sc))
                    g = int(lerp(g, col[1], sc))
                    b = int(lerp(b, col[2], sc))
                    a = max(a, sc)
                else:
                    r, g, b, a = col[0], col[1], col[2], sc
            elif not with_bg:
                a = 0.0
            row.append((r, g, b, int(round(a * 255))))
        px.append(row)
    png(path, size, size, px)


def make_banner(w, h, path):
    px = []
    for y in range(h):
        row = []
        for x in range(w):
            u = (x + 0.5) / w
            v = (y + 0.5) / h
            base = mix((22, 36, 54), (9, 14, 23), v)
            gl = max(0.0, 1.0 - math.hypot(u - 0.28, v - 0.42) / 0.62)
            base = tuple(int(min(255, c + int(46 * gl * gl))) for c in base)
            # shield at left-center, size 0.52*h -> normalized square
            s = h * 0.56
            cx, cy = w * 0.22, h * 0.5
            su = (x + 0.5 - cx) / s + 0.5
            sv = (y + 0.5 - cy) / s + 0.5
            sc = 0.0
            if 0 <= su <= 1 and 0 <= sv <= 1:
                sc = shield_cov(su, sv)
            r, g, b = base
            if sc > 0:
                col = mix((150, 240, 215), (86, 200, 176), (sv - 0.15) / 0.75)
                cc = check_cov(su, sv)
                if cc > 0:
                    col = mix(col, (14, 24, 36), cc)
                r = int(lerp(r, col[0], sc))
                g = int(lerp(g, col[1], sc))
                b = int(lerp(b, col[2], sc))
            # accent rule under shield
            if abs(y - (h * 0.80)) < h * 0.012 and abs(x - cx) < s * 0.34:
                r, g, b = 127, 227, 196
            # simple text bars to the right of shield
            tx = w * 0.42
            bar_specs = [
                (0.38, 0.045, 0.36, (244, 247, 251)),
                (0.48, 0.022, 0.30, (170, 184, 204)),
                (0.455, 0.022, 0.20, (127, 227, 196)),
            ]
            for by, bh, bw, col in bar_specs:
                if abs(v - by) < bh and tx <= u <= tx + bw:
                    r, g, b = col
            row.append((r, g, b, 255))
        px.append(row)
    png(path, w, h, px)


def main():
    res = os.path.join(ROOT, "res")
    os.makedirs(os.path.join(res, "mipmap-xxxhdpi"), exist_ok=True)
    os.makedirs(os.path.join(res, "drawable-xhdpi"), exist_ok=True)
    icon = os.path.join(res, "mipmap-xxxhdpi", "ic_launcher.png")
    banner = os.path.join(res, "drawable-xhdpi", "tv_banner.png")
    make_icon(192, icon)
    make_banner(640, 360, banner)
    print("assets written", icon, banner)


if __name__ == "__main__":
    main()
