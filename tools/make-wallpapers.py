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


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "assets", "wallpapers")
    os.makedirs(out, exist_ok=True)
    only = sys.argv[2:] or ["green-hills", "sunny-meadow", "bouncy-hills"]
    for name, fn in (("green-hills", classic), ("sunny-meadow", friendly), ("bouncy-hills", cartoon)):
        if name in only:
            fn().save(os.path.join(out, name + ".png"), optimize=True)
            print("wallpaper", name)


if __name__ == "__main__":
    main()
