#!/usr/bin/env python3
"""Draw the three Alakai XP wallpapers (1920x1080 PNGs, original art).

    python3 tools/make-wallpapers.py [outdir]      (needs python-numpy + python-pillow)

The PNGs are committed under assets/wallpapers; build.sh does not redraw them.

  green-hills.png   Classic  - a deep blue sky, soft drifting clouds, one big
                               rolling green hill (the classic desktop feeling)
  sunny-meadow.png  Friendly - a bright illustrated valley: glowing sun, shaded
                               cumulus clouds, layered hills, trees, flowers
  bouncy-hills.png  Cartoon  - comic town: halftone sky, smiling sun, rainbow,
                               ink-outlined hills, houses, trees and sparkles
  neon-ribbons.png  Future   - a neon city night: synthwave sun with cut lines,
                               a glowing grid, city towers and ribbons of light
  ringed-planet.png Galaxy   - a starfield with a soft nebula, a big ringed
                               planet, a small moon and a tiny rocket
  coral-reef.png    Ocean    - under the sea: sun rays from the surface, bubbles,
                               coral, seaweed, a friendly turtle and small fish
The left part of each stays calm: the desktop icons sit there.
"""
import math
import os
import random
import sys

import cairo
import numpy as np
from PIL import Image, ImageFilter

W, H = 1920, 1080
INK = (30, 30, 46)


# ------------------------------------------------------------------ helpers
def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def noise(shape, scale, seed, octaves=5, persist=0.5):
    """Fractal value noise in [0,1], made from upsampled random grids."""
    rng = np.random.default_rng(seed)
    h, w = shape
    out = np.zeros(shape, np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        gw = max(2, int(w / scale * 2 ** o) + 2)
        gh = max(2, int(h / scale * 2 ** o) + 2)
        grid = rng.random((gh, gw)).astype(np.float32)
        img = Image.fromarray((grid * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += amp * (np.asarray(img, np.float32) / 255)
        total += amp
        amp *= persist
    return out / total


def vgrad(stops, h=H, w=W):
    ys = np.linspace(0, 1, h)
    col = np.zeros((h, 3), np.float32)
    ts = [s[0] for s in stops]
    cs = [hexrgb(s[1]) for s in stops]
    for c in range(3):
        col[:, c] = np.interp(ys, ts, [x[c] for x in cs])
    return np.repeat(col[:, None, :], w, axis=1)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def blend(base, color, alpha):
    a = alpha[..., None] if alpha.ndim == 2 else alpha
    return base * (1 - a) + np.asarray(color, np.float32) * a


def hill_mask(ys, curve, soft=1.5):
    """alpha = 1 below the curve (per column y values)."""
    return smoothstep(-soft, soft, ys - curve[None, :])


def to_img(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def cairo_layer(draw):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(s)
    draw(cr)
    s.flush()
    buf = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4).astype(np.float32)
    a = buf[..., 3:4] / 255
    rgb = np.where(a > 0, buf[..., 2::-1][..., :3] / np.maximum(a, 1e-6), 0)   # BGRA premultiplied
    return rgb, a[..., 0]


def put(base, layer):
    rgb, a = layer
    return base * (1 - a[..., None]) + rgb * a[..., None]


def crgb(cr, h, a=1):
    c = hexrgb(h) / 255
    cr.set_source_rgba(*c, a)


Y, X = np.mgrid[0:H, 0:W].astype(np.float32)


# ================================================================== Classic
def classic():
    sky = vgrad([(0, "#0A3FB8"), (0.25, "#2163D8"), (0.55, "#5B97EA"), (0.72, "#9CC6F4"), (1, "#C9E1FA")])
    # soft clouds: noise thresholded in two drifting bands, brighter tops
    n = noise((H, W), 520, 7, 6, 0.55)
    n2 = noise((H, W), 180, 11, 4, 0.5)
    band = np.exp(-((Y - 250) / 170) ** 2) * 0.9 + np.exp(-((Y - 470) / 90) ** 2) * 0.6
    stretch = noise((H, W // 3), 300, 3, 3)                 # horizontal wisps
    stretch = np.asarray(Image.fromarray((stretch * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255
    c = (n * 0.65 + n2 * 0.2 + stretch * 0.35) * band
    cloud = smoothstep(0.42, 0.78, c)
    shade = smoothstep(0.0, 1.0, (n2 - 0.3) * 1.4)
    ccol = blend(np.full((H, W, 3), 255, np.float32), (196, 214, 240), 0.55 * shade)
    img = blend(sky, ccol, cloud * 0.92)
    # distant hill on the right, hazy
    xs = np.arange(W, dtype=np.float32)
    far = 700 - 95 * np.exp(-((xs - 1560) / 380) ** 2) - 18 * np.sin(xs / 210 + 1)
    fd = np.clip((Y - far[None, :]) / 200, 0, 1)[..., None]
    img = blend(img, np.array([118, 172, 110], np.float32) * (1 - fd) + np.array([84, 140, 70], np.float32) * fd, hill_mask(Y, far, 2) * 0.95)
    # the big hill: rises from the left, crest left of centre, long slope right
    crest = 600 + 200 * ((xs - 620) / 1150) ** 2 - 30 * np.exp(-((xs - 280) / 240) ** 2) + 10 * np.sin(xs / 150)
    m = hill_mask(Y, crest, 2.2)
    depth = np.clip((Y - crest[None, :]) / 520, 0, 1)
    g_light, g_mid, g_dark = hexrgb("#8FD24A"), hexrgb("#4FA82A"), hexrgb("#2C7A18")
    t = depth[..., None]
    grass = g_light * (1 - t) ** 2 + g_mid * 2 * t * (1 - t) + g_dark * t ** 2
    # sun from the upper left: light on the left slope, darker in the right dip
    lit = np.clip(1 - (X - 300) / 1800, 0.2, 1)[..., None]
    grass = grass * (0.82 + 0.28 * lit)
    rim = np.exp(-((Y - crest[None, :]) / 10) ** 2)[..., None]       # bright crest line
    grass = grass + (rim * np.array([40, 46, 20], np.float32))
    tex = noise((H, W), 6, 5, 2) - 0.5                                # fine grass grain
    blot = noise((H, W), 160, 9, 4) - 0.5                             # patches
    grass = grass * (1 + tex[..., None] * 0.10 + blot[..., None] * 0.22)
    img = blend(img, grass, m)
    return to_img(img).filter(ImageFilter.GaussianBlur(0.6))


# ================================================================== Friendly
def fluffy(cr, x, y, s, light="#FFFFFF", shade="#D3E4FA"):
    puffs = [(0, 0, 1.0), (0.95, 0.18, 0.78), (-0.95, 0.22, 0.72), (0.45, -0.42, 0.82), (-0.4, -0.3, 0.7),
             (1.7, 0.38, 0.52), (-1.7, 0.42, 0.48), (0.05, 0.35, 0.9)]
    for k, (col, dy) in enumerate(((shade, 0.10), (light, 0.0))):
        for dx, py, r in puffs:
            cr.new_sub_path()
            cr.arc(x + dx * s, y + (py + dy) * s, r * s, 0, 2 * math.pi)
        if k == 1:
            g = cairo.LinearGradient(0, y - s, 0, y + s)
            g.add_color_stop_rgb(0, 1, 1, 1)
            g.add_color_stop_rgb(1, *(hexrgb("#EAF2FF") / 255))
            cr.set_source(g)
        else:
            crgb(cr, col)
        cr.fill()


def friendly():
    img = vgrad([(0, "#3D8BF0"), (0.38, "#7CB9FA"), (0.62, "#BFE0FF"), (1, "#E8F6FF")])
    # sun glow top right
    sx, sy = 1560, 210
    d = np.sqrt((X - sx) ** 2 + (Y - sy) ** 2)
    img = blend(img, (255, 247, 214), np.exp(-(d / 330) ** 2) * 0.85)
    img = blend(img, (255, 236, 160), smoothstep(98, 92, d))
    img = blend(img, (255, 214, 90), smoothstep(86, 80, d))

    def sky_things(cr):
        for x, y, s in ((330, 230, 62), (860, 150, 40), (1180, 330, 52), (640, 420, 30), (1760, 470, 34)):
            fluffy(cr, x, y, s)
    img = put(img, cairo_layer(sky_things))
    xs = np.arange(W, dtype=np.float32)
    layers = [   # (curve, colour top, colour bottom)
        (640 - 60 * np.sin(xs / 330 + 1.2) - 30 * np.sin(xs / 140), "#9CCB9A", "#7FB98A"),
        (720 - 70 * np.sin(xs / 400 + 3.0) - 20 * np.sin(xs / 120 + 1), "#7BCB5C", "#5DB04A"),
        (820 - 60 * np.sin(xs / 520 + 0.4) - 18 * np.sin(xs / 170), "#62C14A", "#45A238"),
    ]
    for k, (curve, top, bot) in enumerate(layers):
        depth = np.clip((Y - curve[None, :]) / 300, 0, 1)[..., None]
        col = hexrgb(top) * (1 - depth) + hexrgb(bot) * depth
        rim = np.exp(-((Y - curve[None, :]) / 8) ** 2)[..., None] * 35
        img = blend(img, col + rim, hill_mask(Y, curve, 1.6))
        if k == 1:   # trees on the middle hill
            def trees(cr, curve=curve):
                rnd = random.Random(4)
                for tx in (420, 470, 1240, 1300, 1660):
                    ty = float(curve[tx]) + 6
                    s = rnd.uniform(0.8, 1.15)
                    crgb(cr, "#8B5A2B")
                    cr.rectangle(tx - 4 * s, ty - 26 * s, 8 * s, 30 * s)
                    cr.fill()
                    for dx, dy, r, c in ((0, -48, 30, "#2F9A3E"), (-12, -38, 20, "#2F9A3E"), (12, -38, 20, "#2F9A3E"),
                                         (-6, -54, 16, "#4DBB52")):
                        crgb(cr, c)
                        cr.arc(tx + dx * s, ty + dy * s, r * s, 0, 2 * math.pi)
                        cr.fill()
            img = put(img, cairo_layer(trees))
    # foreground meadow: a winding path and flowers
    near = 930 - 40 * np.sin(xs / 600 + 2)
    depth = np.clip((Y - near[None, :]) / 160, 0, 1)[..., None]
    img = blend(img, hexrgb("#57C84A") * (1 - depth) + hexrgb("#3FAE3A") * depth, hill_mask(Y, near, 1.6))
    grain = noise((H, W), 5, 2, 2) - 0.5
    ground = np.maximum.reduce([hill_mask(Y, c[0], 1.6) for c in layers])
    img = img * (1 + grain[..., None] * 0.05 * ground[..., None])

    def meadow(cr):
        rnd = random.Random(12)
        cr.move_to(1050, 1080)
        cr.curve_to(1000, 1000, 1180, 950, 1110, 860)
        cr.curve_to(1080, 820, 1120, 800, 1100, 790)
        cr.line_to(1112, 790)
        cr.curve_to(1150, 820, 1140, 860, 1180, 900)
        cr.curve_to(1260, 980, 1160, 1020, 1210, 1080)
        cr.close_path()
        crgb(cr, "#F3DFA4", 0.9)
        cr.fill()
        for _ in range(260):
            x = rnd.uniform(0, W)
            y = rnd.uniform(930, 1075)
            s = 2.5 + (y - 930) / 145 * 5
            col = rnd.choice(["#FFFFFF", "#FFD23F", "#FF7AA8", "#FF9F43", "#B48CFF"])
            crgb(cr, col)
            for i in range(5):
                a = i * 2 * math.pi / 5
                cr.arc(x + s * 0.9 * math.cos(a), y + s * 0.9 * math.sin(a), s * 0.6, 0, 2 * math.pi)
                cr.fill()
            crgb(cr, "#FFE08A" if col != "#FFD23F" else "#FF9F43")
            cr.arc(x, y, s * 0.45, 0, 2 * math.pi)
            cr.fill()
        # birds
        cr.set_line_width(3)
        crgb(cr, "#3A5A8C")
        for bx, by in ((720, 250), (760, 230), (790, 262)):
            cr.move_to(bx - 12, by)
            cr.curve_to(bx - 6, by - 7, bx - 2, by - 5, bx, by)
            cr.curve_to(bx + 2, by - 5, bx + 6, by - 7, bx + 12, by)
            cr.stroke()
    img = put(img, cairo_layer(meadow))
    return to_img(img)


# ================================================================== Cartoon
def ink_stroke(cr, w=6):
    cr.set_source_rgb(*(np.array(INK) / 255))
    cr.set_line_width(w)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.stroke()


def cartoon():
    img = vgrad([(0, "#36B9F5"), (0.6, "#8FE0FF"), (1, "#C8F2FF")])
    # halftone dots in the sky, bigger toward the top
    step = 22
    gx = (X % step) - step / 2
    gy = ((Y + (np.floor(X / step) % 2) * step / 2) % step) - step / 2
    r = np.clip((560 - Y) / 560, 0, 1) * 5.5
    dots = smoothstep(r + 0.8, r - 0.8, np.sqrt(gx ** 2 + gy ** 2)) * (r > 0.3)
    img = blend(img, (255, 255, 255), dots * 0.22)

    def scene(cr):
        # rainbow
        cx, cy = 1180, 900
        for i, c in enumerate(("#FF4D6D", "#FF9F43", "#FFD93B", "#4ADE80", "#38BDF8", "#8B5CF6")):
            cr.new_path()
            cr.arc(cx, cy, 560 - i * 34, math.pi, 2 * math.pi)
            cr.set_line_width(34)
            crgb(cr, c)
            cr.stroke()
        cr.new_path()
        cr.arc(cx, cy, 577, math.pi, 2 * math.pi)
        ink_stroke(cr, 5)
        cr.new_path()
        cr.arc(cx, cy, 577 - 34 * 6, math.pi, 2 * math.pi)
        ink_stroke(cr, 5)
        # sun with rays and a face
        sx, sy, sr = 1660, 190, 105
        for i in range(12):
            a = i * math.pi / 6 + 0.1
            cr.new_path()
            cr.move_to(sx + math.cos(a) * (sr + 26), sy + math.sin(a) * (sr + 26))
            cr.line_to(sx + math.cos(a) * (sr + 70), sy + math.sin(a) * (sr + 70))
            cr.set_line_width(22)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            crgb(cr, INK_HEX)
            cr.stroke_preserve()
            cr.set_line_width(13)
            crgb(cr, "#FFD93B")
            cr.stroke()
        cr.new_path()
        cr.arc(sx, sy, sr, 0, 2 * math.pi)
        crgb(cr, "#FFD93B")
        cr.fill_preserve()
        ink_stroke(cr, 7)
        crgb(cr, "#FFF3A6")
        cr.arc(sx - 40, sy - 42, 20, 0, 2 * math.pi)
        cr.fill()
        for ex in (-32, 32):
            crgb(cr, INK_HEX)
            cr.arc(sx + ex, sy - 12, 10, 0, 2 * math.pi)
            cr.fill()
            crgb(cr, "#FFFFFF")
            cr.arc(sx + ex + 3, sy - 15, 3.5, 0, 2 * math.pi)
            cr.fill()
        crgb(cr, "#FF8FA3")
        for ex in (-58, 58):
            cr.arc(sx + ex, sy + 18, 13, 0, 2 * math.pi)
            cr.fill()
        cr.new_path()
        cr.arc(sx, sy + 8, 38, 0.15 * math.pi, 0.85 * math.pi)
        ink_stroke(cr, 7)
        # clouds
        for x, y, s in ((320, 200, 58), (900, 130, 44), (1240, 330, 40)):
            puffs = [(0, 0, 1.0), (0.95, 0.2, 0.75), (-0.95, 0.25, 0.7), (0.4, -0.45, 0.8), (-0.4, -0.3, 0.7)]

            def shape():
                cr.new_path()
                for dx, dy, r in puffs:
                    cr.new_sub_path()
                    cr.arc(x + dx * s, y + dy * s, r * s, 0, 2 * math.pi)
            shape()
            ink_stroke(cr, 12)
            shape()
            crgb(cr, "#FFFFFF")
            cr.fill()
            cr.save()
            shape()
            cr.clip()
            crgb(cr, "#D9F2FF")
            cr.rectangle(x - 3 * s, y + 0.4 * s, 6 * s, 2 * s)
            cr.fill()
            cr.restore()
        # sparkles
        rnd = random.Random(3)
        for _ in range(9):
            x, y, s = rnd.uniform(560, 1400), rnd.uniform(60, 470), rnd.uniform(12, 22)
            cr.new_path()
            cr.move_to(x, y - s)
            cr.curve_to(x + s * 0.15, y - s * 0.15, x + s * 0.15, y - s * 0.15, x + s, y)
            cr.curve_to(x + s * 0.15, y + s * 0.15, x + s * 0.15, y + s * 0.15, x, y + s)
            cr.curve_to(x - s * 0.15, y + s * 0.15, x - s * 0.15, y + s * 0.15, x - s, y)
            cr.curve_to(x - s * 0.15, y - s * 0.15, x - s * 0.15, y - s * 0.15, x, y - s)
            crgb(cr, "#FFFFFF")
            cr.fill_preserve()
            ink_stroke(cr, 3.5)

    img = put(img, cairo_layer(scene))

    def ground(cr):
        hills = [
            (lambda x: 640 - 70 * math.sin(x / 310 + 0.8), "#B6F07A", "#98DD5C"),
            (lambda x: 760 - 60 * math.sin(x / 380 + 2.6), "#7EE25A", "#5FCB45"),
            (lambda x: 880 - 50 * math.sin(x / 450 + 0.3), "#4CCB3F", "#38B22F"),
        ]
        rnd = random.Random(8)
        for k, (f, top, stripe) in enumerate(hills):
            cr.new_path()
            cr.move_to(-20, H + 20)
            for x in range(-20, W + 21, 10):
                cr.line_to(x, f(x))
            cr.line_to(W + 20, H + 20)
            cr.close_path()
            crgb(cr, top)
            cr.fill_preserve()
            ink_stroke(cr, 6)
            # highlight stripes along the crest
            cr.set_line_width(10)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            crgb(cr, "#FFFFFF", 0.45)
            for x0 in range(80 + k * 140, W, 520):
                cr.new_path()
                for x in range(x0, x0 + 140, 10):
                    (cr.move_to if x == x0 else cr.line_to)(x, f(x) + 22)
                cr.stroke()
            # dashes of grass
            crgb(cr, stripe)
            cr.set_line_width(5)
            for _ in range(40):
                x = rnd.uniform(0, W)
                y = f(x) + rnd.uniform(40, 160)
                cr.move_to(x, y)
                cr.line_to(x + 6, y - 14)
                cr.move_to(x + 12, y)
                cr.line_to(x + 14, y - 12)
                cr.stroke()
            if k == 1:     # houses and trees on the middle hill
                for hx, roof, wall in ((520, "#FF4D6D", "#FFF3C4"), (1380, "#6C5CE7", "#FFFFFF"), (1520, "#FF9F43", "#FFF3C4")):
                    hy = f(hx) + 12
                    cr.new_path()
                    cr.rectangle(hx - 48, hy - 78, 96, 80)
                    crgb(cr, wall)
                    cr.fill_preserve()
                    ink_stroke(cr, 5)
                    cr.new_path()
                    cr.move_to(hx - 66, hy - 74)
                    cr.line_to(hx, hy - 136)
                    cr.line_to(hx + 66, hy - 74)
                    cr.close_path()
                    crgb(cr, roof)
                    cr.fill_preserve()
                    ink_stroke(cr, 5)
                    cr.new_path()
                    cr.rectangle(hx - 32, hy - 60, 24, 24)
                    crgb(cr, "#38BDF8")
                    cr.fill_preserve()
                    ink_stroke(cr, 4)
                    cr.new_path()
                    cr.rectangle(hx + 8, hy - 52, 24, 52)
                    crgb(cr, "#8B5A2B")
                    cr.fill_preserve()
                    ink_stroke(cr, 4)
                for tx in (380, 700, 1220, 1700):
                    ty = f(tx) + 8
                    cr.new_path()
                    cr.rectangle(tx - 8, ty - 50, 16, 52)
                    crgb(cr, "#8B5A2B")
                    cr.fill_preserve()
                    ink_stroke(cr, 4)
                    cr.new_path()
                    cr.arc(tx, ty - 84, 46, 0, 2 * math.pi)
                    crgb(cr, "#2FBF5A")
                    cr.fill_preserve()
                    ink_stroke(cr, 5)
                    crgb(cr, "#FFFFFF", 0.5)
                    cr.arc(tx - 18, ty - 104, 10, 0, 2 * math.pi)
                    cr.fill()
        # flowers in front
        for _ in range(26):
            x = rnd.uniform(40, W - 40)
            y = rnd.uniform(960, 1060)
            col = rnd.choice(["#FF4D6D", "#FFD93B", "#FFFFFF", "#8B5CF6"])
            for i in range(5):
                a = i * 2 * math.pi / 5
                cr.new_path()
                cr.arc(x + 11 * math.cos(a), y + 11 * math.sin(a), 8, 0, 2 * math.pi)
                crgb(cr, col)
                cr.fill_preserve()
                ink_stroke(cr, 3)
            cr.new_path()
            cr.arc(x, y, 7, 0, 2 * math.pi)
            crgb(cr, "#FF9F43" if col == "#FFD93B" else "#FFD93B")
            cr.fill_preserve()
            ink_stroke(cr, 3)
    img = put(img, cairo_layer(ground))
    return to_img(img)


INK_HEX = "#1E1E2E"


# ================================================================== Future
def glow_line(cr, pts, color, width, glow=3, alpha=0.18):
    """A crisp line with a static glow drawn around it (wider, faint copies)."""
    for k in range(glow, 0, -1):
        crgb(cr, color, alpha)
        cr.set_line_width(width * (1 + 2.2 * k))
        cr.move_to(*pts[0])
        for q in pts[1:]:
            cr.line_to(*q)
        cr.stroke()
    crgb(cr, color)
    cr.set_line_width(width)
    cr.move_to(*pts[0])
    for q in pts[1:]:
        cr.line_to(*q)
    cr.stroke()


def future():
    horizon = 690
    img = vgrad([(0, "#070B18"), (0.35, "#0B1020"), (0.58, "#2A1B5C"), (horizon / H, "#5A2A86"), (horizon / H + 0.001, "#0B1020"), (1, "#0B1020")])
    rng = np.random.default_rng(7)
    def stars(cr):
        for _ in range(170):
            x, y = rng.uniform(300, W), rng.uniform(0, horizon - 160)
            crgb(cr, "#FFFFFF", float(rng.uniform(0.25, 0.9)))
            cr.arc(x, y, float(rng.uniform(0.6, 1.8)), 0, 2 * math.pi)
            cr.fill()
    img = put(img, cairo_layer(stars))
    # synthwave sun with horizontal cut lines
    sx, sy, sr = 1290, 470, 230
    d = np.sqrt((X - sx) ** 2 + (Y - sy) ** 2)
    img = blend(img, (255, 61, 127), np.exp(-((d - sr) / 70).clip(0) ** 2) * 0.35 * (Y < horizon))
    def sun(cr):
        cr.save()
        cr.rectangle(0, 0, W, horizon)
        cr.clip()
        g = cairo.LinearGradient(0, sy - sr, 0, sy + sr)
        g.add_color_stop_rgb(0, *hexrgb("#FFD166") / 255)
        g.add_color_stop_rgb(0.45, *hexrgb("#FF7A59") / 255)
        g.add_color_stop_rgb(1, *hexrgb("#FF3D7F") / 255)
        cr.arc(sx, sy, sr, 0, 2 * math.pi)
        cr.set_source(g)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        for i in range(8):          # cuts get thicker towards the bottom
            y = sy + 12 + i * 28
            cr.rectangle(sx - sr, y, 2 * sr, 4 + i * 2.2)
            cr.fill()
        cr.restore()
    img = put(img, cairo_layer(sun))
    # city towers in front of the sun, with lit windows and cyan roof lines
    def city(cr):
        r = random.Random(11)
        x = 520
        while x < W:
            w = r.randint(50, 110)
            h = r.randint(60, 260) if abs(x - sx) > 260 else r.randint(40, 140)
            crgb(cr, "#10172E")
            cr.rectangle(x, horizon - h, w, h)
            cr.fill()
            glow_line(cr, [(x, horizon - h), (x + w, horizon - h)], "#22E4FF", 2, glow=2, alpha=0.15)
            for wy in range(horizon - h + 14, horizon - 8, 18):
                for wx in range(x + 8, x + w - 10, 16):
                    if r.random() < 0.35:
                        crgb(cr, r.choice(["#22E4FF", "#7B5CFF", "#FFD166", "#FF3D7F"]), 0.8)
                        cr.rectangle(wx, wy, 7, 9)
                        cr.fill()
            x += w + r.randint(4, 30)
    img = put(img, cairo_layer(city))
    # the glowing grid on the ground, in perspective
    def grid(cr):
        vx = sx
        for k in range(-26, 27):
            x0 = vx + k * 26
            x1 = vx + k * 260
            glow_line(cr, [(x0, horizon), (x1, H)], "#7B5CFF" if k % 2 else "#22E4FF", 1.6, glow=2, alpha=0.12)
        y, step = horizon + 6, 6
        while y < H:
            glow_line(cr, [(0, y), (W, y)], "#22E4FF", 1.4 + (y - horizon) / 260, glow=2, alpha=0.12)
            step *= 1.32
            y += step
        glow_line(cr, [(0, horizon), (W, horizon)], "#22E4FF", 3, glow=3, alpha=0.2)
    img = put(img, cairo_layer(grid))
    # ribbons of light sweeping across the sky
    def ribbons(cr):
        for base, amp, ph, col, wdt in ((300, 70, 0.4, "#22E4FF", 4), (340, 90, 1.6, "#7B5CFF", 3), (380, 60, 2.6, "#FF3D7F", 2.5)):
            pts = [(x, base - amp * math.sin(x / 380 + ph) - amp * 0.35 * math.sin(x / 150 + ph * 2)) for x in range(-20, W + 20, 8)]
            glow_line(cr, pts, col, wdt, glow=3, alpha=0.14)
    img = put(img, cairo_layer(ribbons))
    return to_img(img)


# ================================================================== Galaxy
def galaxy():
    img = vgrad([(0, "#05041A"), (0.5, "#0D0B26"), (1, "#1A1745")])
    # soft nebula cloud (purple, blue, a little pink), mostly on the right
    n1 = noise((H, W), 520, 21, 5)
    n2 = noise((H, W), 300, 22, 4)
    fade = smoothstep(250, 900, X) * (1 - smoothstep(700, 1080, Y) * 0.4)
    img = blend(img, (123, 92, 255), smoothstep(0.42, 0.78, n1) * 0.45 * fade)
    img = blend(img, (64, 140, 255), smoothstep(0.5, 0.8, n2) * 0.30 * fade)
    img = blend(img, (255, 110, 180), smoothstep(0.62, 0.85, n1 * n2 * 1.6) * 0.25 * fade)
    rng = np.random.default_rng(5)
    def stars(cr):
        for _ in range(420):
            x, y = rng.uniform(0, W), rng.uniform(0, H)
            r = float(rng.choice([0.6, 0.9, 1.2, 1.7], p=[0.45, 0.3, 0.17, 0.08]))
            crgb(cr, rng.choice(["#FFFFFF", "#FFF4D6", "#D6E4FF"]), float(rng.uniform(0.35, 1.0)))
            cr.arc(x, y, r, 0, 2 * math.pi)
            cr.fill()
        for x, y in ((420, 160), (1800, 120), (980, 90), (1640, 860), (300, 900)):   # a few twinkly ones
            crgb(cr, "#FFFFFF", 0.95)
            cr.set_line_width(1.6)
            for dx, dy in ((9, 0), (0, 9)):
                cr.move_to(x - dx, y - dy)
                cr.line_to(x + dx, y + dy)
                cr.stroke()
    img = put(img, cairo_layer(stars))
    px, py, pr = 1340, 500, 240
    tilt = -0.32
    def ring(cr, front):
        cr.save()
        cr.translate(px, py)
        cr.rotate(tilt)
        cr.scale(1, 0.28)
        if front:      # only the half in front of the planet
            cr.rectangle(-700, 0, 1400, 700)
            cr.clip()
        for rr, col, a, wdt in ((430, "#FFD166", 0.85, 26), (395, "#FF9F1C", 0.7, 14), (468, "#C9B6FF", 0.55, 12), (360, "#FFE7B0", 0.5, 8)):
            crgb(cr, col, a)
            cr.set_line_width(wdt)
            cr.arc(0, 0, rr, 0, 2 * math.pi)
            cr.stroke()
        cr.restore()
    img = put(img, cairo_layer(lambda cr: ring(cr, False)))
    def planet(cr):
        g = cairo.RadialGradient(px - pr * 0.4, py - pr * 0.45, pr * 0.1, px, py, pr * 1.05)
        g.add_color_stop_rgb(0, *hexrgb("#FFB4D8") / 255)
        g.add_color_stop_rgb(0.45, *hexrgb("#B26BFF") / 255)
        g.add_color_stop_rgb(1, *hexrgb("#3A1E7A") / 255)
        cr.arc(px, py, pr, 0, 2 * math.pi)
        cr.set_source(g)
        cr.fill_preserve()
        cr.save()
        cr.clip()
        cr.translate(px, py)
        cr.rotate(tilt)
        for by, bh, col, a in ((-140, 26, "#FFD6EC", 0.35), (-70, 40, "#7E4BD8", 0.35), (10, 22, "#FFC1E3", 0.3), (70, 50, "#6A3BC4", 0.35), (150, 24, "#D9A6FF", 0.3)):
            crgb(cr, col, a)
            cr.rectangle(-pr, by, 2 * pr, bh)
            cr.fill()
        cr.restore()
        # night side
        g2 = cairo.LinearGradient(px - pr, py - pr, px + pr, py + pr)
        g2.add_color_stop_rgba(0.45, 0, 0, 0.1, 0)
        g2.add_color_stop_rgba(1, 0.02, 0, 0.1, 0.55)
        cr.arc(px, py, pr, 0, 2 * math.pi)
        cr.set_source(g2)
        cr.fill()
    img = put(img, cairo_layer(planet))
    img = put(img, cairo_layer(lambda cr: ring(cr, True)))
    # small moon with craters
    def moon(cr):
        mx, my, mr = 820, 250, 62
        g = cairo.RadialGradient(mx - 20, my - 22, 6, mx, my, mr)
        g.add_color_stop_rgb(0, *hexrgb("#F2F0FF") / 255)
        g.add_color_stop_rgb(1, *hexrgb("#8C88B0") / 255)
        cr.arc(mx, my, mr, 0, 2 * math.pi)
        cr.set_source(g)
        cr.fill()
        for dx, dy, r in ((-18, -10, 13), (20, 14, 9), (6, -30, 7), (-10, 26, 8), (30, -14, 5)):
            crgb(cr, "#77739A", 0.55)
            cr.arc(mx + dx, my + dy, r, 0, 2 * math.pi)
            cr.fill()
            crgb(cr, "#FFFFFF", 0.35)
            cr.arc(mx + dx - r * 0.2, my + dy - r * 0.2, r * 0.75, math.pi * 1.1, math.pi * 1.6)
            cr.set_line_width(1.5)
            cr.stroke()
    img = put(img, cairo_layer(moon))
    # tiny rocket with a flame trail
    def rocket(cr):
        trail = [(330 + t * 9, 930 - 150 * math.sin(t / 26) - t * 1.6) for t in range(0, 58)]
        for i in range(len(trail) - 1):
            a = i / len(trail)
            crgb(cr, "#FF9F1C", 0.15 + 0.5 * a)
            cr.set_line_width(2 + 7 * a)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(*trail[i])
            cr.line_to(*trail[i + 1])
            cr.stroke()
        x, y = trail[-1]
        ang = math.atan2(trail[-1][1] - trail[-3][1], trail[-1][0] - trail[-3][0])
        cr.save()
        cr.translate(x, y)
        cr.rotate(ang)
        crgb(cr, "#FFD166")            # flame
        cr.move_to(-8, -7); cr.line_to(-30, 0); cr.line_to(-8, 7); cr.close_path(); cr.fill()
        crgb(cr, "#FF5D5D")            # fins
        cr.move_to(-4, -9); cr.line_to(-14, -18); cr.line_to(-14, -6); cr.close_path(); cr.fill()
        cr.move_to(-4, 9); cr.line_to(-14, 18); cr.line_to(-14, 6); cr.close_path(); cr.fill()
        crgb(cr, "#F4F6FF")            # body
        cr.move_to(-12, -9); cr.line_to(16, -9); cr.curve_to(30, -8, 36, 0, 36, 0)
        cr.curve_to(36, 0, 30, 8, 16, 9); cr.line_to(-12, 9); cr.close_path(); cr.fill()
        crgb(cr, "#4CC9F0")            # window
        cr.arc(12, 0, 5, 0, 2 * math.pi); cr.fill()
        crgb(cr, "#1A1745")
        cr.set_line_width(1.5)
        cr.arc(12, 0, 5, 0, 2 * math.pi); cr.stroke()
        cr.restore()
    img = put(img, cairo_layer(rocket))
    return to_img(img)


# ================================================================== Ocean
def ocean():
    img = vgrad([(0, "#5ED6E6"), (0.18, "#1FB5C9"), (0.55, "#0B7E9C"), (1, "#06506B")])
    # sun rays from the surface
    def rays(cr):
        for x0, w0, a in ((700, 60, 0.16), (980, 90, 0.13), (1260, 50, 0.15), (1500, 80, 0.12), (1750, 40, 0.14), (420, 50, 0.08)):
            g = cairo.LinearGradient(0, 0, 0, 900)
            g.add_color_stop_rgba(0, 1, 1, 0.92, a)
            g.add_color_stop_rgba(1, 1, 1, 0.92, 0)
            cr.move_to(x0, -10)
            cr.line_to(x0 + w0, -10)
            cr.line_to(x0 + w0 * 3.2 - 260, 900)
            cr.line_to(x0 - 300, 900)
            cr.close_path()
            cr.set_source(g)
            cr.fill()
        # the wavy bright surface
        crgb(cr, "#E9FBFF", 0.55)
        cr.set_line_width(4)
        cr.move_to(0, 22)
        for x in range(0, W + 10, 10):
            cr.line_to(x, 22 + 6 * math.sin(x / 60))
        cr.stroke()
    img = put(img, cairo_layer(rays))
    xs = np.arange(W, dtype=np.float32)
    far = 820 - 30 * np.sin(xs / 300 + 1) - 14 * np.sin(xs / 90)
    img = blend(img, hexrgb("#0F6F8A"), hill_mask(Y, far, 2))
    sand = 900 - 40 * np.sin(xs / 420 + 0.5) - 12 * np.sin(xs / 130)
    depth = np.clip((Y - sand[None, :]) / 180, 0, 1)[..., None]
    sand_col = hexrgb("#F5D58A") * (1 - depth) + hexrgb("#D9B26A") * depth
    img = blend(img, sand_col, hill_mask(Y, sand, 1.6))
    def reef(cr):
        r = random.Random(3)
        # seaweed
        for sx0 in (560, 640, 1180, 1560, 1620, 1860):
            for k in range(3):
                h = r.randint(160, 300)
                base = float(sand[min(W - 1, sx0 + k * 14)]) + 8
                crgb(cr, ["#2FA36B", "#45C17E", "#1F8A5A"][k], 0.95)
                cr.set_line_width(12 - k * 2)
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
                cr.move_to(sx0 + k * 14, base)
                for t in range(1, 21):
                    yy = base - h * t / 20
                    cr.line_to(sx0 + k * 14 + 16 * math.sin(t / 3 + k), yy)
                cr.stroke()
        # branching coral
        def branch(x, y, ang, ln, wdt, col):
            if ln < 14:
                crgb(cr, col)
                cr.arc(x, y, wdt * 0.9, 0, 2 * math.pi)
                cr.fill()
                return
            x2, y2 = x + ln * math.cos(ang), y + ln * math.sin(ang)
            crgb(cr, col)
            cr.set_line_width(wdt)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(x, y)
            cr.line_to(x2, y2)
            cr.stroke()
            branch(x2, y2, ang - 0.42, ln * 0.72, wdt * 0.78, col)
            branch(x2, y2, ang + 0.38, ln * 0.7, wdt * 0.78, col)
        for cx, col, ln in ((760, "#FF6F61", 70), (1420, "#FF8FB1", 80), (1700, "#FFB347", 60), (980, "#C77DFF", 55)):
            branch(cx, float(sand[cx]) + 10, -math.pi / 2, ln, 14, col)
        # brain corals and a sea fan
        for cx, col in ((880, "#FF9E80"), (1290, "#FFCF5C")):
            cy = float(sand[cx]) + 4
            crgb(cr, col)
            cr.save(); cr.translate(cx, cy); cr.scale(1, 0.62); cr.arc(0, 0, 58, math.pi, 2 * math.pi); cr.fill(); cr.restore()
            crgb(cr, "#FFFFFF", 0.35)
            cr.set_line_width(3)
            for k in range(4):
                cr.save(); cr.translate(cx, cy); cr.scale(1, 0.62); cr.arc(0, 0, 14 + k * 11, math.pi * 1.08, math.pi * 1.92); cr.stroke(); cr.restore()
        # starfish
        for sx1, col in ((1080, "#FF6F61"), (1500, "#FFD166")):
            sy1 = float(sand[sx1]) + 40
            crgb(cr, col)
            cr.move_to(sx1, sy1 - 24)
            for i in range(1, 10):
                rad = 24 if i % 2 == 0 else 10
                a = -math.pi / 2 + i * math.pi / 5
                cr.line_to(sx1 + rad * math.cos(a), sy1 + rad * math.sin(a))
            cr.close_path()
            cr.fill()
    img = put(img, cairo_layer(reef))
    def turtle(cr):
        tx, ty = 1240, 420
        cr.save()
        cr.translate(tx, ty)
        cr.rotate(-0.12)
        crgb(cr, "#7BC67B")                                         # flippers
        for fx, fy, ang in ((-60, -46, -0.7), (60, -46, 0.7), (-58, 44, 0.5), (58, 44, -0.5)):
            cr.save(); cr.translate(fx, fy); cr.rotate(ang); cr.scale(1.8, 0.7); cr.arc(0, 0, 22, 0, 2 * math.pi); cr.restore(); cr.fill()
        crgb(cr, "#8FD68F")                                         # head
        cr.arc(0, -98, 30, 0, 2 * math.pi); cr.fill()
        crgb(cr, "#1E3A2F")                                         # eyes + smile
        for ex in (-11, 11):
            cr.arc(ex, -104, 4.5, 0, 2 * math.pi); cr.fill()
        crgb(cr, "#FFFFFF")
        for ex in (-12.5, 9.5):
            cr.arc(ex, -105.5, 1.6, 0, 2 * math.pi); cr.fill()
        crgb(cr, "#1E3A2F")
        cr.set_line_width(3)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.arc(0, -96, 11, 0.25 * math.pi, 0.75 * math.pi); cr.stroke()
        crgb(cr, "#FF9EAA", 0.6)                                    # cheeks
        for ex in (-19, 19):
            cr.arc(ex, -92, 5, 0, 2 * math.pi); cr.fill()
        g = cairo.RadialGradient(-20, -30, 10, 0, 0, 85)             # shell
        g.add_color_stop_rgb(0, *hexrgb("#7CC46A") / 255)
        g.add_color_stop_rgb(1, *hexrgb("#3E8A45") / 255)
        cr.save(); cr.scale(1, 1.15); cr.arc(0, 0, 72, 0, 2 * math.pi); cr.restore()
        cr.set_source(g); cr.fill()
        crgb(cr, "#2F6E37", 0.8)
        cr.set_line_width(4)
        def hexagon(cx, cy, r):
            cr.move_to(cx + r, cy)
            for i in range(1, 7):
                cr.line_to(cx + r * math.cos(i * math.pi / 3), cy + r * math.sin(i * math.pi / 3))
            cr.close_path(); cr.stroke()
        hexagon(0, 0, 24)
        for i in range(6):
            a = i * math.pi / 3 + math.pi / 6
            hexagon(44 * math.cos(a), 44 * math.sin(a) * 1.1, 18)
        crgb(cr, "#FFFFFF", 0.3)
        cr.arc(-24, -40, 12, 0, 2 * math.pi); cr.fill()
        cr.restore()
    img = put(img, cairo_layer(turtle))
    def fish_and_bubbles(cr):
        def fish(x, y, s, col, flip=False):
            cr.save(); cr.translate(x, y); cr.scale(-s if flip else s, s)
            crgb(cr, col)
            cr.save(); cr.scale(1.6, 1); cr.arc(0, 0, 12, 0, 2 * math.pi); cr.restore(); cr.fill()
            cr.move_to(-16, 0); cr.line_to(-32, -11); cr.line_to(-32, 11); cr.close_path(); cr.fill()
            crgb(cr, "#FFFFFF", 0.55)
            cr.set_line_width(3)
            cr.move_to(-2, -11); cr.line_to(-2, 11); cr.stroke()
            crgb(cr, "#FFFFFF"); cr.arc(10, -3, 4, 0, 2 * math.pi); cr.fill()
            crgb(cr, "#10304A"); cr.arc(11, -3, 2, 0, 2 * math.pi); cr.fill()
            cr.restore()
        for x, y, s, c, f in ((760, 300, 1.4, "#FF9F1C", False), (820, 340, 1.0, "#FF9F1C", False), (1640, 610, 1.3, "#FFD166", True),
                              (1700, 640, 0.9, "#FFD166", True), (1040, 640, 1.1, "#FF6F61", False), (1880, 300, 1.0, "#7FDBFF", True)):
            fish(x, y, s, c, f)
        r = random.Random(9)
        for _ in range(46):
            bx, by, br = r.uniform(420, W - 20), r.uniform(60, 860), r.choice([4, 5, 6, 8, 10, 14])
            crgb(cr, "#E9FBFF", 0.25)
            cr.arc(bx, by, br, 0, 2 * math.pi); cr.fill()
            crgb(cr, "#FFFFFF", 0.8)
            cr.set_line_width(1.5)
            cr.arc(bx, by, br, 0, 2 * math.pi); cr.stroke()
            cr.arc(bx - br * 0.35, by - br * 0.35, br * 0.25, 0, 2 * math.pi); cr.fill()
    img = put(img, cairo_layer(fish_and_bubbles))
    return to_img(img)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "assets", "wallpapers")
    os.makedirs(out, exist_ok=True)
    walls = (("green-hills", classic), ("sunny-meadow", friendly), ("bouncy-hills", cartoon),
             ("neon-ribbons", future), ("ringed-planet", galaxy), ("coral-reef", ocean))
    only = sys.argv[2:] or [n for n, _f in walls]
    for name, fn in walls:
        if name in only:
            fn().save(os.path.join(out, name + ".png"), optimize=True)
            print("wallpaper", name)


if __name__ == "__main__":
    main()
