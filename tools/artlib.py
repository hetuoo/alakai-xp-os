"""Small cairo helpers shared by the Alakai XP art generators (theme frames,
Start buttons, icons, login/boot art). Pure python-cairo, no other deps."""
import math

import cairo


# ------------------------------------------------------------------ colour
def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def hexc(c):
    return "#%02X%02X%02X" % tuple(max(0, min(255, round(x * 255))) for x in c)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return hexc(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)))


def lighten(c, t):
    return mix(c, "#FFFFFF", t)


def darken(c, t):
    return mix(c, "#000000", t)


def bright(c, k):
    """Multiply brightness (CSS filter: brightness(k))."""
    return hexc(tuple(min(1, x * k) for x in rgb(c)))


def rgba_css(c, a):
    r, g, b = (round(x * 255) for x in rgb(c))
    return f"rgba({r},{g},{b},{a})"


def src(cr, c, a=1.0):
    if a >= 1:
        cr.set_source_rgb(*rgb(c))
    else:
        cr.set_source_rgba(*rgb(c), a)


def vgrad(y0, y1, stops, alpha=None):
    """Vertical linear gradient; stops = [(t, '#RRGGBB'[, alpha]), ...]."""
    g = cairo.LinearGradient(0, y0, 0, y1)
    for st in stops:
        a = st[2] if len(st) > 2 else (alpha if alpha is not None else 1)
        g.add_color_stop_rgba(st[0], *rgb(st[1]), a)
    return g


def hgrad(x0, x1, stops):
    g = cairo.LinearGradient(x0, 0, x1, 0)
    for st in stops:
        g.add_color_stop_rgba(st[0], *rgb(st[1]), st[2] if len(st) > 2 else 1)
    return g


def radial(cx, cy, r, stops):
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, r)
    for st in stops:
        g.add_color_stop_rgba(st[0], *rgb(st[1]), st[2] if len(st) > 2 else 1)
    return g


# ------------------------------------------------------------------ paths
def rounded(cr, x, y, w, h, rt, rb=None, rl=None):
    """Rectangle with top corner radius rt and bottom radius rb."""
    rb = rt if rb is None else rb
    rt = min(rt, w / 2, h / 2)
    rb = min(rb, w / 2, h / 2)
    cr.new_path()
    cr.move_to(x + rt, y)
    cr.line_to(x + w - rt, y)
    if rt:
        cr.arc(x + w - rt, y + rt, rt, -math.pi / 2, 0)
    cr.line_to(x + w, y + h - rb)
    if rb:
        cr.arc(x + w - rb, y + h - rb, rb, 0, math.pi / 2)
    cr.line_to(x + rb, y + h)
    if rb:
        cr.arc(x + rb, y + h - rb, rb, math.pi / 2, math.pi)
    cr.line_to(x, y + rt)
    if rt:
        cr.arc(x + rt, y + rt, rt, math.pi, 1.5 * math.pi)
    cr.close_path()


def rrect(cr, x, y, w, h, r):
    rounded(cr, x, y, w, h, r, r)


def pill(cr, x, y, w, h):
    rrect(cr, x, y, w, h, h / 2)


def circle(cr, x, y, r):
    cr.new_path()
    cr.arc(x, y, r, 0, 2 * math.pi)
    cr.close_path()


# ------------------------------------------------------------------ effects
def gloss(cr, x, y, w, h, r, top=0.45, bottom=0.08, frac=0.5):
    """Glassy highlight over the top part of a shape."""
    cr.save()
    rrect(cr, x, y, w, h * frac, r)
    cr.set_source(vgrad(y, y + h * frac, [(0, "#FFFFFF", top), (1, "#FFFFFF", bottom)]))
    cr.fill()
    cr.restore()


def halftone(cr, x, y, w, h, color, step, rmin, rmax, alpha=1.0, direction="right"):
    """Comic-book dots growing toward one side (clip first)."""
    src(cr, color, alpha)
    rows = int(h / step) + 2
    cols = int(w / step) + 2
    for j in range(rows):
        for i in range(cols):
            px = x + i * step + (step / 2 if j % 2 else 0)
            py = y + j * step
            t = (px - x) / max(1, w) if direction == "right" else (py - y) / max(1, h)
            if direction == "left":
                t = 1 - (px - x) / max(1, w)
            rr = rmin + (rmax - rmin) * max(0, min(1, t))
            if rr <= 0.05:
                continue
            cr.new_sub_path()
            cr.arc(px, py, rr, 0, 2 * math.pi)
    cr.fill()


def soft_shadow(cr, path_fn, dx, dy, blur, color="#000000", alpha=0.35, steps=6):
    """Cheap blurred shadow: the same path, stroked wider and fainter."""
    cr.save()
    cr.translate(dx, dy)
    for i in range(steps, 0, -1):
        path_fn(cr)
        src(cr, color, alpha / steps)
        cr.set_line_width(blur * i / steps * 2)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke_preserve()
        cr.fill()
    cr.restore()


def text_size(family, size, text, bold=True, italic=False):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4)
    c = cairo.Context(s)
    c.select_font_face(family, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                       cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    return c.text_extents(text)


def save_png(surf, path):
    surf.write_to_png(path)
