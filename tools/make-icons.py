#!/usr/bin/env python3
"""Draw Alakai XP's icon sets (original art) as freedesktop icon themes.

    python3 tools/make-icons.py <out root> [--themes DIR] [--sheet out.png]

One set per theme in themes/*.toml (or DIR): <out root>/usr/share/icons/
AlakaiXP-<Name>/<size>/*.png. Every icon is one drawing in a 48x48 unit box;
the theme's [icons] set picks the style, which decides how each shape is filled
and what goes around the whole icon; [icons] rim / rim_width can add a thin
outline around every icon (so the same drawings stand out on a dark desktop):

  Classic   XP-like: diagonal light-to-dark gradients, a darker rim of the same
            colour, a white gloss on round things, a soft drop shadow
  Friendly  smooth top-to-bottom gradients, glossy highlights, a soft shadow below
  Cartoon   flat bright fills, thick ink outlines, a hard ink shadow, shine marks
  Neon      outlined: dark fills with electric cyan edges, no shadow (Future)
"""
import math
import os
import sys
import tomllib

import cairo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from artlib import darken, lighten, mix, rgb  # noqa: E402

SIZES = (16, 22, 24, 32, 48, 64, 96, 128)
INK = "#1E1E2E"


NEON = "#22E4FF"
NEON_FILL = "#121A33"


class Style:
    def __init__(self, name, **kw):
        self.name = name
        self.round_k, self.ink, self.neon = 1.0, False, False
        self.__dict__.update(kw)


# icon styles, picked by a theme's [icons] set token
STYLES = {
    "classic": Style("classic", outline="self", width=1.0, grad="diag", gloss=True,
                     shadow=("soft", 1.0, 1.6, 0.40, 1.6)),
    "friendly": Style("friendly", outline=None, width=0, grad="vert", gloss=True, round_k=1.5,
                      shadow=("soft", 0, 1.8, 0.28, 2.4)),
    "cartoon": Style("cartoon", outline=INK, width=2.6, grad=None, gloss=False, ink=True,
                     shadow=("hard", 2.2, 2.2, 1.0, 0)),
    "neon": Style("neon", outline=NEON, width=2.0, grad=None, gloss=False, neon=True, round_k=0.8,
                  shadow=("none", 0, 0, 0, 0)),
}


class Pen:
    """Draws shapes in one style on a 48-unit cairo context."""

    def __init__(self, cr, st, px):
        self.cr, self.st, self.px = cr, st, px
        self.unit = 48 / px            # one device pixel in units

    # ------------------------------------------------------------ fill + edge
    def _fill(self, color, flat=False, edge=True):
        cr, st = self.cr, self.st
        if st.neon:     # outlined: dark glass with a cyan edge; details lit in a cyan tint
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            if edge:
                cr.set_source_rgba(*rgb(NEON_FILL), 0.92)
                cr.fill_preserve()
                cr.set_source_rgb(*rgb(NEON))
                cr.set_line_width(st.width if self.px >= 32 else max(1.6, 1.3 * self.unit))
                cr.stroke()
            else:
                cr.set_source_rgb(*rgb(mix(color, NEON, 0.45)))
                cr.fill()
            return
        x1, y1, x2, y2 = cr.fill_extents()
        if st.grad == "diag" and not flat:
            g = cairo.LinearGradient(x1, y1, x2, y2)
            g.add_color_stop_rgb(0, *rgb(lighten(color, 0.42)))
            g.add_color_stop_rgb(0.55, *rgb(color))
            g.add_color_stop_rgb(1, *rgb(darken(color, 0.22)))
            cr.set_source(g)
        elif st.grad == "vert" and not flat:
            g = cairo.LinearGradient(0, y1, 0, y2)
            g.add_color_stop_rgb(0, *rgb(lighten(color, 0.30)))
            g.add_color_stop_rgb(1, *rgb(darken(color, 0.06)))
            cr.set_source(g)
        else:
            cr.set_source_rgb(*rgb(color))
        if edge and st.outline:
            cr.fill_preserve()
            ink = darken(color, 0.48) if st.outline == "self" else st.outline
            w = st.width * self.unit if st.outline == "self" else max(st.width * (0.7 if self.px < 32 else 1), self.unit)
            cr.set_source_rgb(*rgb(ink))
            cr.set_line_width(w)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.stroke()
        else:
            cr.fill()

    def _shine(self, x, y, w, h, r):
        """Gloss on the top part (Classic/Friendly) or a shine stroke (Cartoon)."""
        cr = self.cr
        if self.st.gloss:
            cr.save()
            self._rr(x + w * 0.08, y + h * 0.06, w * 0.84, h * 0.46, r * 0.8)
            g = cairo.LinearGradient(0, y, 0, y + h * 0.5)
            g.add_color_stop_rgba(0, 1, 1, 1, 0.65)
            g.add_color_stop_rgba(1, 1, 1, 1, 0.05)
            cr.set_source(g)
            cr.fill()
            cr.restore()
        elif self.px >= 24:
            cr.save()
            cr.set_source_rgba(1, 1, 1, 0.9)
            cr.set_line_width(2.2)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(x + w * 0.2, y + h * 0.22)
            cr.line_to(x + w * 0.34, y + h * 0.16)
            cr.stroke()
            cr.restore()

    def _rr(self, x, y, w, h, r):
        cr = self.cr
        r = max(0, min(r, w / 2, h / 2))
        cr.new_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
        cr.close_path()

    # ------------------------------------------------------------ shapes
    def rect(self, x, y, w, h, r, color, flat=False, shine=False, edge=True):
        r *= self.st.round_k
        self._rr(x, y, w, h, r)
        self._fill(color, flat, edge)
        if shine:
            self._shine(x, y, w, h, r)

    def circle(self, x, y, r, color, flat=False, shine=False, edge=True):
        self.cr.new_path()
        self.cr.arc(x, y, r, 0, 2 * math.pi)
        self._fill(color, flat, edge)
        if shine:
            cr = self.cr
            if self.st.gloss:
                cr.save()
                cr.translate(x, y - r * 0.42)
                cr.scale(r * 0.72, r * 0.48)
                cr.arc(0, 0, 1, 0, 2 * math.pi)
                cr.restore()
                g = cairo.LinearGradient(0, y - r, 0, y)
                g.add_color_stop_rgba(0, 1, 1, 1, 0.7)
                g.add_color_stop_rgba(1, 1, 1, 1, 0.05)
                cr.set_source(g)
                cr.fill()
            elif self.px >= 24:
                cr.save()
                cr.set_source_rgba(1, 1, 1, 0.9)
                cr.set_line_width(2.2)
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
                cr.arc(x, y, r * 0.66, math.pi * 1.1, math.pi * 1.4)
                cr.stroke()
                cr.restore()

    def ellipse(self, x, y, rx, ry, color, flat=False, edge=True):
        cr = self.cr
        cr.new_path()
        cr.save()
        cr.translate(x, y)
        cr.scale(rx, ry)
        cr.arc(0, 0, 1, 0, 2 * math.pi)
        cr.restore()
        self._fill(color, flat, edge)

    def poly(self, pts, color, flat=False, edge=True):
        cr = self.cr
        cr.new_path()
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        cr.close_path()
        self._fill(color, flat, edge)

    def path(self, fn, color, flat=False, edge=True):
        self.cr.new_path()
        fn(self.cr)
        self.cr.close_path()
        self._fill(color, flat, edge)

    def line(self, pts, color, w, cap=cairo.LINE_CAP_ROUND):
        cr = self.cr
        cr.new_path()
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        cr.set_source_rgb(*rgb(color))
        cr.set_line_width(w)
        cr.set_line_cap(cap)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke()

    def arc(self, x, y, r, a0, a1, color, w):
        cr = self.cr
        cr.new_path()
        cr.arc(x, y, r, a0, a1)
        cr.set_source_rgb(*rgb(color))
        cr.set_line_width(w)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.stroke()

    @property
    def cartoon(self):
        return self.st.ink


# ================================================================== drawings
def laptop(p):
    p.rect(8, 7, 32, 23, 2.5, "#4A5872")                     # lid
    p.rect(10.5, 9.5, 27, 18, 1, "#3F8FEA", flat=True, edge=False)
    cr = p.cr                                                  # a tiny sky + hill wallpaper
    cr.save()
    cr.rectangle(10.5, 9.5, 27, 18)
    cr.clip()
    g = cairo.LinearGradient(0, 9.5, 0, 27.5)
    g.add_color_stop_rgb(0, *rgb("#2F7BE6"))
    g.add_color_stop_rgb(1, *rgb("#9FD0FF"))
    cr.set_source(g)
    cr.paint()
    cr.move_to(10, 24)
    cr.curve_to(18, 19, 28, 20, 38, 23)
    cr.line_to(38, 28)
    cr.line_to(10, 28)
    cr.close_path()
    cr.set_source_rgb(*rgb("#4FB548"))
    cr.fill()
    cr.restore()
    p.path(lambda c: (c.move_to(3, 32), c.line_to(45, 32), c.line_to(42, 39), c.line_to(6, 39)), "#C3CCDA")
    p.rect(19, 33.4, 10, 1.8, 0.9, "#8C99B0", flat=True, edge=False)


def folder(p, color="#F5C342", paper=False):
    back = darken(color, 0.14)
    p.path(lambda c: (c.move_to(4, 12), c.line_to(17, 12), c.line_to(20, 15), c.line_to(44, 15),
                      c.line_to(44, 39), c.line_to(4, 39)), back)
    if paper:
        p.rect(9, 10, 26, 22, 1, "#FFFFFF", flat=True)
        for y in (15, 19, 23):
            p.line([(13, y), (30, y)], "#9AA8C0", 1.4)
    # the front flap leans out a little, like XP's folders
    p.path(lambda c: (c.move_to(4, 19), c.line_to(44, 19), c.line_to(42, 40), c.line_to(6, 40)), color)
    if not p.cartoon:
        p.line([(5.5, 20.4), (42.5, 20.4)], lighten(color, 0.55), 1.0)


def my_files(p):
    folder(p, "#F5C342", paper=True)
    p.circle(33, 31, 6.5, "#3F8FEA", shine=True)
    p.line([(30.5, 31), (33, 33.5), (36.5, 28.5)], "#FFFFFF", 2.0)


def folder_open(p):
    p.path(lambda c: (c.move_to(4, 12), c.line_to(17, 12), c.line_to(20, 15), c.line_to(40, 15),
                      c.line_to(40, 39), c.line_to(4, 39)), "#D9A52A")
    p.rect(8, 12, 26, 20, 1, "#FFFFFF", flat=True)
    p.path(lambda c: (c.move_to(9, 22), c.line_to(46, 22), c.line_to(40, 40), c.line_to(4, 40)), "#F7CF5C")


def bin_shape(c):
    c.move_to(10, 14)
    c.line_to(38, 14)
    c.line_to(35, 42)
    c.curve_to(30, 44, 18, 44, 13, 42)


def trash(p, full=False):
    if full:
        p.poly([(13, 4), (24, 2), (25, 14), (14, 15)], "#FFFFFF")
        p.line([(16, 7), (22, 6)], "#9AA8C0", 1.2)
        p.poly([(24, 5), (35, 7), (33, 15), (24, 14)], "#FFE27A")
        p.circle(19, 12, 4, "#9FD0FF", flat=True)
    p.path(bin_shape, "#6FB2EE")
    for x0, x1 in ((17, 18), (24, 24), (31, 30)):
        p.line([(x0, 19), (x1, 39)], darken("#6FB2EE", 0.3), 1.6)
    p.ellipse(24, 14, 15, 3.4, "#A8D4FA")
    p.ellipse(24, 14, 11.5, 2, darken("#6FB2EE", 0.25), flat=True, edge=False)
    if not p.cartoon:      # glassy streak
        p.cr.save()
        p.cr.new_path()
        bin_shape(p.cr)
        p.cr.close_path()
        p.cr.clip()
        p.cr.set_source_rgba(1, 1, 1, 0.35)
        p.cr.rectangle(13, 16, 3, 28)
        p.cr.fill()
        p.cr.restore()


def globe(p):
    cr = p.cr
    p.circle(24, 24, 18.5, "#2C7FE0", flat=True)
    cr.save()
    cr.arc(24, 24, 18, 0, 2 * math.pi)
    cr.clip()
    if not p.cartoon:     # sphere shading
        g = cairo.RadialGradient(18, 17, 2, 24, 24, 22)
        g.add_color_stop_rgba(0, 1, 1, 1, 0.35)
        g.add_color_stop_rgba(0.6, 1, 1, 1, 0)
        g.add_color_stop_rgba(1, 0, 0, 0.3, 0.35)
        cr.set_source(g)
        cr.paint()
    green = "#4CB848"
    p.path(lambda c: (c.move_to(8, 13), c.curve_to(13, 7, 22, 7, 24, 11), c.curve_to(26, 15, 21, 16, 22, 21),
                      c.curve_to(23, 26, 15, 28, 12, 24), c.curve_to(9, 21, 5, 18, 8, 13)), green)
    p.path(lambda c: (c.move_to(27, 25), c.curve_to(32, 21, 39, 22, 42, 27), c.curve_to(42, 34, 36, 40, 31, 41),
                      c.curve_to(30, 36, 26, 31, 27, 25)), green)
    p.path(lambda c: (c.move_to(30, 9), c.curve_to(34, 8, 38, 11, 38, 15), c.curve_to(35, 16, 31, 13, 30, 9)), green)
    cr.restore()
    if p.st.outline:
        cr.new_path()
        cr.arc(24, 24, 18.5, 0, 2 * math.pi)
        cr.set_source_rgb(*rgb(INK if p.cartoon else "#174E96"))
        cr.set_line_width(p.st.width if p.cartoon else p.unit)
        cr.stroke()
    if p.st.gloss:
        cr.save()
        cr.translate(24, 15)
        cr.scale(12.5, 7.5)
        cr.arc(0, 0, 1, 0, 2 * math.pi)
        cr.restore()
        g = cairo.LinearGradient(0, 7, 0, 22)
        g.add_color_stop_rgba(0, 1, 1, 1, 0.6)
        g.add_color_stop_rgba(1, 1, 1, 1, 0)
        cr.set_source(g)
        cr.fill()


def web(p):
    globe(p)
    # a little arrow cursor: "go"
    p.poly([(30, 26), (44, 32), (38, 34), (41, 40), (38.5, 41.5), (35.5, 35.5), (31, 39)], "#FFFFFF")


def games(p):
    def pad(c):
        c.move_to(13, 14)
        c.line_to(35, 14)
        c.curve_to(42, 14, 45, 22, 45, 30)
        c.curve_to(45, 37, 39, 39, 35, 33)
        c.line_to(32, 29)
        c.line_to(16, 29)
        c.line_to(13, 33)
        c.curve_to(9, 39, 3, 37, 3, 30)
        c.curve_to(3, 22, 6, 14, 13, 14)
    p.path(pad, "#7A5CF0")
    if p.st.gloss:
        p.cr.save()
        p.cr.new_path()
        pad(p.cr)
        p.cr.clip()
        g = cairo.LinearGradient(0, 14, 0, 24)
        g.add_color_stop_rgba(0, 1, 1, 1, 0.5)
        g.add_color_stop_rgba(1, 1, 1, 1, 0)
        p.cr.set_source(g)
        p.cr.rectangle(0, 14, 48, 10)
        p.cr.fill()
        p.cr.restore()
    p.rect(10, 20.2, 10, 3.6, 1.2, "#FFFFFF", flat=True)
    p.rect(13.2, 17, 3.6, 10, 1.2, "#FFFFFF", flat=True)
    p.circle(32, 19.5, 2.6, "#FFD93B", flat=True)
    p.circle(37.5, 23.5, 2.6, "#FF4D6D", flat=True)
    p.circle(32, 26, 2.2, "#4ADE80", flat=True)


def paint(p):
    def pal(c):
        c.move_to(24, 6)
        c.curve_to(36, 6, 44, 14, 44, 23)
        c.curve_to(44, 30, 38, 31, 34, 30)
        c.curve_to(30, 29, 28, 33, 30, 37)
        c.curve_to(32, 42, 27, 44, 23, 44)
        c.curve_to(12, 44, 4, 35, 4, 25)
        c.curve_to(4, 14, 12, 6, 24, 6)
    p.path(pal, "#F3DDB0")
    for x, y, c in ((13, 24, "#F25C3B"), (17, 15, "#FFC20E"), (26, 12, "#43B649"), (35, 16, "#2B8CEB"), (14, 33, "#B35CE0")):
        p.circle(x, y, 3.4, c, flat=p.cartoon)
    p.line([(26, 41), (44, 24)], "#8B5A2B", 3.4)
    p.poly([(41, 23), (45, 19), (47, 21), (43, 26)], "#C0C8D6")
    p.path(lambda c: (c.move_to(26, 41), c.curve_to(22, 44, 21, 47, 19, 46), c.curve_to(20, 42, 23, 39, 26, 38.5)), "#2B8CEB")


def music(p):
    p.circle(24, 24, 19, "#F5F7FB", shine=False)
    p.circle(24, 24, 15, "#E0E6F0", flat=True, edge=False)
    if not p.cartoon:
        cr = p.cr
        g = cairo.LinearGradient(8, 8, 40, 40)
        for t, c in ((0, "#FFD6F0"), (0.3, "#C7E9FF"), (0.6, "#D9FFD6"), (1, "#FFF3B8")):
            g.add_color_stop_rgba(t, *rgb(c), 0.75)
        cr.arc(24, 24, 17, 0, 2 * math.pi)
        cr.set_source(g)
        cr.fill()
    p.circle(24, 24, 4, "#B8C2D3", flat=True)
    p.circle(24, 24, 1.6, "#FFFFFF", flat=True, edge=False)
    # two notes over the disc
    col = "#E5487A"
    p.rect(26, 8, 3.2, 24, 1, col, flat=True)
    p.rect(38, 6, 3.2, 24, 1, col, flat=True)
    p.poly([(26, 8), (41.2, 4.5), (41.2, 10), (26, 13.5)], col)
    p.ellipse(23.5, 32, 5, 4, col)
    p.ellipse(35.5, 30, 5, 4, col)


def helper(p):
    def bubble(c):
        c.move_to(10, 6)
        c.line_to(38, 6)
        c.curve_to(42, 6, 44, 8, 44, 12)
        c.line_to(44, 28)
        c.curve_to(44, 32, 42, 34, 38, 34)
        c.line_to(22, 34)
        c.line_to(12, 43)
        c.line_to(14, 34)
        c.line_to(10, 34)
        c.curve_to(6, 34, 4, 32, 4, 28)
        c.line_to(4, 12)
        c.curve_to(4, 8, 6, 6, 10, 6)
    p.path(bubble, "#2F7DF0")
    if p.st.gloss:
        p.cr.save()
        p.cr.new_path()
        bubble(p.cr)
        p.cr.clip()
        g = cairo.LinearGradient(0, 6, 0, 20)
        g.add_color_stop_rgba(0, 1, 1, 1, 0.5)
        g.add_color_stop_rgba(1, 1, 1, 1, 0)
        p.cr.set_source(g)
        p.cr.rectangle(0, 6, 48, 14)
        p.cr.fill()
        p.cr.restore()
    # a friendly face
    p.circle(17, 18, 2.4, "#FFFFFF", flat=True, edge=False)
    p.circle(31, 18, 2.4, "#FFFFFF", flat=True, edge=False)
    p.arc(24, 21, 7, math.pi * 0.2, math.pi * 0.8, "#FFFFFF", 2.6)
    # sparkle
    p.path(lambda c: (c.move_to(40, 2), c.curve_to(41, 6, 42, 7, 46, 8), c.curve_to(42, 9, 41, 10, 40, 14),
                      c.curve_to(39, 10, 38, 9, 34, 8), c.curve_to(38, 7, 39, 6, 40, 2)), "#FFD23F")


def control_panel(p):
    p.rect(5, 6, 38, 34, 3, "#EEF3FB")
    p.rect(5, 6, 38, 7, 3, "#2F7DF0", shine=True)
    for y, x, c in ((20, 30, "#F25C3B"), (27, 16, "#43B649"), (34, 25, "#FFC20E")):
        p.line([(10, y), (38, y)], "#8C99B0", 2.2)
        p.circle(x, y, 3.6, c, shine=True)
    p.circle(39, 36, 8, "#9AA7BD")
    for i in range(8):
        a = i * math.pi / 4
        p.cr.new_path()
        p.cr.arc(39 + 8.6 * math.cos(a), 36 + 8.6 * math.sin(a), 2, 0, 2 * math.pi)
        p._fill("#9AA7BD")
    p.circle(39, 36, 6.5, "#B6C1D3", edge=False)
    p.circle(39, 36, 2.6, "#EEF3FB")


def themes(p):
    p.rect(5, 6, 38, 27, 3, "#3A4A66")
    p.rect(8, 9, 32, 21, 1, "#FFFFFF", flat=True, edge=False)
    for i, c in enumerate(("#2F7DF0", "#2DB84F", "#FF8A3D", "#E5487A")):
        p.rect(9.5 + i * 7.6, 10.5, 6.4, 18, 1.2, c, flat=p.cartoon)
    p.rect(19, 33, 10, 4, 0, "#8C99B0")
    p.rect(13, 37, 22, 4, 1.5, "#B6C1D3")


def wifi(p):
    for r in (19, 13, 7):
        p.arc(24, 38, r, math.pi * 1.25, math.pi * 1.75, INK if p.cartoon else darken("#2F7DF0", 0.3), 5.6 if p.cartoon else 4.6)
        p.arc(24, 38, r, math.pi * 1.25, math.pi * 1.75, "#2F7DF0", 3.6)
    p.circle(24, 38, 3.6, "#2F7DF0")


def sound(p):
    p.poly([(6, 18), (15, 18), (26, 8), (26, 40), (15, 30), (6, 30)], "#4A5872")
    for r in (8, 14):
        p.arc(26, 24, r, -math.pi / 3.6, math.pi / 3.6, "#2F7DF0", 3.4)


def terminal(p):
    p.rect(4, 7, 40, 34, 4, "#1C2A45")
    p.rect(4, 7, 40, 7, 4, "#9AA7BD", shine=True)
    p.line([(10, 21), (16, 26), (10, 31)], "#7CF0A0", 2.8)
    p.line([(19, 33), (30, 33)], "#E6EDF7", 2.8)


def log_off(p):
    # XP's is a key; ours is a door with a green arrow
    p.rect(8, 5, 22, 38, 2, "#F0B62E")
    p.rect(11, 8, 16, 32, 1, "#FFD86B", flat=True, edge=False)
    p.circle(23, 25, 1.6, "#8B5A2B", flat=True)
    p.poly([(25, 18), (34, 18), (34, 12), (46, 24), (34, 36), (34, 30), (25, 30)], "#43B649")


def turn_off(p):
    p.rect(5, 5, 38, 38, 8, "#E5483B", shine=True)
    p.arc(24, 25.5, 10, -math.pi * 0.28, math.pi * 1.28, "#FFFFFF", 3.6)
    p.line([(24, 12), (24, 24)], "#FFFFFF", 3.6)


def restart(p):
    p.rect(5, 5, 38, 38, 8, "#3BAA3B", shine=True)
    p.arc(24, 25, 10, -math.pi * 0.9, math.pi * 0.6, "#FFFFFF", 3.6)
    p.poly([(11, 13), (19, 15), (12, 21)], "#FFFFFF", flat=True, edge=False)


def standby(p):
    p.rect(5, 5, 38, 38, 8, "#F0B62E", shine=True)
    p.path(lambda c: (c.move_to(28, 12), c.curve_to(19, 13, 15, 20, 15, 25), c.curve_to(15, 32, 21, 37, 28, 37),
                      c.curve_to(32, 37, 35, 35, 37, 33), c.curve_to(27, 33, 22, 22, 28, 12)), "#FFFFFF", flat=True, edge=False)


def apps(p):
    p.circle(24, 24, 19, "#2DB84F", shine=True)
    p.poly([(17, 17), (24, 17), (32, 24), (24, 31), (17, 31), (25, 24)], "#FFFFFF", flat=True, edge=False)


def document(p):
    p.poly([(10, 4), (30, 4), (39, 13), (39, 44), (10, 44)], "#FFFFFF")
    p.poly([(30, 4), (39, 13), (30, 13)], "#C9D3E3")
    for y in (19, 24, 29, 34):
        p.line([(15, y), (34, y)], "#8FA0BD", 1.8)


def pictures(p):
    p.rect(4, 8, 40, 32, 2, "#FFFFFF")
    cr = p.cr
    cr.save()
    cr.rectangle(8, 12, 32, 24)
    cr.clip()
    g = cairo.LinearGradient(0, 12, 0, 36)
    g.add_color_stop_rgb(0, *rgb("#3A8DF0"))
    g.add_color_stop_rgb(1, *rgb("#AEDBFF"))
    cr.set_source(g)
    cr.paint()
    cr.restore()
    p.circle(32, 18, 3.4, "#FFD23F", flat=True)
    p.path(lambda c: (c.move_to(8, 36), c.line_to(8, 30), c.curve_to(15, 24, 22, 26, 28, 30), c.curve_to(33, 28, 37, 28, 40, 29),
                      c.line_to(40, 36)), "#4FB548", flat=p.cartoon)


def download(p):
    folder(p, "#7FB8F5")
    p.poly([(20, 21), (28, 21), (28, 28), (33, 28), (24, 37), (15, 28), (20, 28)], "#2DB84F")


def update(p):
    def shield(c):
        c.move_to(24, 3)
        c.curve_to(30, 7, 36, 8, 42, 8)
        c.curve_to(42, 26, 36, 38, 24, 45)
        c.curve_to(12, 38, 6, 26, 6, 8)
        c.curve_to(12, 8, 18, 7, 24, 3)
    p.path(shield, "#2F7DF0")
    p.path(lambda c: (c.move_to(24, 3), c.curve_to(30, 7, 36, 8, 42, 8), c.curve_to(42, 26, 36, 38, 24, 45)), "#1E63DA", edge=False)
    p.poly([(24, 13), (33, 23), (28, 23), (28, 34), (20, 34), (20, 23), (15, 23)], "#FFFFFF", flat=True)


def xp_update(p):
    """Update Alakai XP: a green "get the new one" arrow going round a blue disc."""
    p.circle(24, 24, 19, "#2F7DF0", shine=True)
    cr = p.cr
    # the round arrow (two thick arcs with heads), white so it reads at 16 px
    for a0, a1, tip in ((math.pi * 1.15, math.pi * 1.85, (math.pi * 1.85, 1)), (math.pi * 0.15, math.pi * 0.85, (math.pi * 0.85, 1))):
        p.arc(24, 24, 11, a0, a1, "#FFFFFF", 4.2)
        ang = tip[0]
        x, y = 24 + 11 * math.cos(ang), 24 + 11 * math.sin(ang)
        dx, dy = -math.sin(ang), math.cos(ang)          # along the arc
        nx, ny = math.cos(ang), math.sin(ang)           # across it
        p.poly([(x + dx * 5.5, y + dy * 5.5), (x + nx * 5, y + ny * 5), (x - nx * 5, y - ny * 5)], "#FFFFFF", flat=True, edge=False)
    p.circle(24, 24, 4.2, "#4CC63A", flat=True)
    _ = cr


def bluetooth(p):
    p.rect(11, 4, 26, 40, 13, "#2B6FE0", shine=True)
    p.line([(18, 16), (30, 29), (24, 35), (24, 12), (30, 18), (18, 31)], "#FFFFFF", 2.6)


def users(p):
    p.circle(24, 24, 20, "#BFE0FF", flat=False)
    p.cr.save()
    p.cr.arc(24, 24, 19.5, 0, 2 * math.pi)
    p.cr.clip()
    p.path(lambda c: (c.move_to(6, 48), c.curve_to(7, 34, 15, 30, 24, 30), c.curve_to(33, 30, 41, 34, 42, 48)), "#2F7DF0")
    p.circle(24, 19, 8.5, "#FFCC99")
    p.path(lambda c: (c.move_to(15.5, 18), c.curve_to(15, 10, 21, 8.5, 24, 8.5), c.curve_to(30, 8.5, 33, 12, 32.5, 18),
                      c.curve_to(29, 14, 21, 13, 15.5, 18)), "#6B4425")
    p.cr.restore()


def game_mode(p):
    games(p)
    p.path(lambda c: (c.move_to(33, 1), c.line_to(26, 15), c.line_to(32, 15), c.line_to(28, 25), c.line_to(41, 9),
                      c.line_to(35, 9), c.line_to(39, 1)), "#FFD23F")


def drive(p):
    p.rect(4, 15, 40, 20, 3, "#C3CCDA", shine=True)
    p.rect(8, 27, 22, 3, 1.2, "#8C99B0", flat=True, edge=False)
    p.circle(37, 28.5, 2.2, "#4ADE80", flat=True)


def usb(p):
    p.rect(10, 16, 28, 26, 4, "#3A4A66", shine=True)
    p.rect(15, 5, 18, 12, 1, "#C3CCDA")
    p.rect(19, 8, 3, 3, 0.5, "#3A4A66", flat=True, edge=False)
    p.rect(26, 8, 3, 3, 0.5, "#3A4A66", flat=True, edge=False)
    p.circle(24, 31, 3, "#2F7DF0", flat=True)


def videos(p):
    folder(p, "#F5C342")
    p.rect(15, 22, 18, 13, 2, "#3A4A66")
    p.poly([(22, 25), (28, 28.5), (22, 32)], "#FFFFFF", flat=True, edge=False)


def desktop_icon(p):
    p.rect(5, 7, 38, 28, 3, "#3A4A66")
    cr = p.cr
    cr.save()
    cr.rectangle(8, 10, 32, 22)
    cr.clip()
    g = cairo.LinearGradient(0, 10, 0, 32)
    g.add_color_stop_rgb(0, *rgb("#2F7BE6"))
    g.add_color_stop_rgb(1, *rgb("#9FD0FF"))
    cr.set_source(g)
    cr.paint()
    cr.move_to(8, 28)
    cr.curve_to(18, 22, 30, 23, 40, 27)
    cr.line_to(40, 32)
    cr.line_to(8, 32)
    cr.set_source_rgb(*rgb("#4FB548"))
    cr.fill()
    cr.restore()
    p.rect(19, 35, 10, 3, 0, "#8C99B0")
    p.rect(13, 38, 22, 4, 1.5, "#B6C1D3")


ICONS = {
    # name: (painter, other names that should use it)
    "alakai-this-laptop": (laptop, ["computer", "computer-laptop"]),
    "alakai-my-files": (my_files, ["user-home", "folder-documents", "folder_home"]),
    "folder": (folder, ["inode-directory", "folder-remote", "folder-templates", "folder-publicshare"]),
    "folder-open": (folder_open, ["folder-drag-accept", "folder-visiting"]),
    "user-trash": (trash, ["alakai-trash", "trashcan_empty", "user-trash-symbolic"]),
    "user-trash-full": (lambda p: trash(p, True), ["trashcan_full"]),
    "alakai-web": (web, ["web-browser", "firefox", "applications-internet", "internet-web-browser"]),
    "alakai-globe": (globe, ["network-workgroup", "preferences-system-network"]),
    "alakai-games": (games, ["applications-games", "folder-games", "input-gaming"]),
    "alakai-paint": (paint, ["applications-graphics", "drawing", "com.github.maoschanz.drawing"]),
    "alakai-music": (music, ["multimedia-audio-player", "folder-music", "audio-x-generic", "applications-multimedia",
                             "org.xfce.Parole", "parole"]),
    "alakai-helper": (helper, ["help-browser", "opencode", "help-contents"]),
    "alakai-control-panel": (control_panel, ["preferences-system", "preferences-desktop", "applications-system",
                                             "org.xfce.settings.manager"]),
    "alakai-themes": (themes, ["preferences-desktop-theme", "preferences-desktop-wallpaper", "preferences-desktop-display",
                               "video-display"]),
    "alakai-wifi": (wifi, ["network-wireless", "nm-device-wireless"]),
    "alakai-sound": (sound, ["multimedia-volume-control", "preferences-desktop-sound", "audio-card"]),
    "alakai-terminal": (terminal, ["utilities-terminal", "org.xfce.terminal", "terminal"]),
    "alakai-log-off": (log_off, ["system-log-out", "application-exit"]),
    "alakai-turn-off": (turn_off, ["system-shutdown", "system-shutdown-panel"]),
    "alakai-restart": (restart, ["system-reboot"]),
    "alakai-stand-by": (standby, ["system-suspend"]),
    "alakai-all-programs": (apps, ["applications-other", "view-app-grid", "start-here"]),
    "text-x-generic": (document, ["accessories-text-editor", "x-office-document", "text-plain", "org.xfce.mousepad"]),
    "folder-pictures": (pictures, ["image-x-generic", "alakai-pictures", "org.xfce.ristretto"]),
    "folder-download": (download, ["alakai-downloads", "folder-downloads"]),
    "folder-videos": (videos, ["alakai-videos"]),
    "alakai-update": (update, ["system-software-update", "system-software-install", "software-update-available"]),
    "alakai-xp-update": (xp_update, []),
    "alakai-bluetooth": (bluetooth, ["bluetooth", "preferences-system-bluetooth", "blueman"]),
    "alakai-users": (users, ["system-users", "preferences-desktop-personal", "avatar-default", "user-info"]),
    "alakai-game-mode": (game_mode, []),
    "drive-harddisk": (drive, ["drive-harddisk-system", "drive-multidisk"]),
    "drive-removable-media": (usb, ["drive-removable-media-usb", "media-removable"]),
    "user-desktop": (desktop_icon, ["folder-desktop"]),
}


# ================================================================== render
def shadow_from(icon, st, px):
    """Return a surface with the icon's shadow (from its alpha) for this style."""
    kind, dx, dy, alpha, blur = st.shadow
    s = px / 48
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
    cr = cairo.Context(out)
    if kind == "none":
        return out
    if kind == "hard":
        cr.set_source_rgb(*rgb(INK))
        cr.mask_surface(icon, max(1, round(dx * s * (0.7 if px < 32 else 1))), max(1, round(dy * s * (0.7 if px < 32 else 1))))
        return out
    n = 0
    taps = []
    r = blur * s
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            taps.append((ox * r * 0.7, oy * r * 0.7))
    taps.append((0, 0))
    for ox, oy in taps:
        cr.set_source_rgba(0, 0, 0.12, alpha / len(taps))
        cr.mask_surface(icon, dx * s + ox, dy * s + oy)
        n += 1
    return out


def rim_from(icon, color, width, px):
    """A thin outline all round the icon, from its alpha (drawn under it)."""
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
    cr = cairo.Context(out)
    w = max(1.0, width * px / 48)
    cr.set_source_rgb(*rgb(color))
    for i in range(16):
        a = i * math.pi / 8
        cr.mask_surface(icon, w * math.cos(a), w * math.sin(a))
    return out


def render(fn, st, px, path, rim=None):
    icon = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
    cr = cairo.Context(icon)
    m = 1.0 if px >= 32 else 0.5          # leave room for the shadow
    if rim:
        m += 2 * max(1.0, rim[1] * px / 48)     # room for the rim
    k = (px - (2.2 * px / 48 if st.ink else m)) / 48
    cr.scale(k, k)
    fn(Pen(cr, st, 48 * k))
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
    oc = cairo.Context(out)
    if rim:     # centre the smaller drawing so the rim fits on every side
        moved = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
        mc = cairo.Context(moved)
        mc.set_source_surface(icon, (px - 48 * k) / 2, (px - 48 * k) / 2)
        mc.paint()
        icon = moved
    if px >= 22 or st.ink:
        oc.set_source_surface(shadow_from(icon, st, px), 0, 0)
        oc.paint()
    if rim:
        oc.set_source_surface(rim_from(icon, rim[0], rim[1], px), 0, 0)
        oc.paint()
    oc.set_source_surface(icon, 0, 0)
    oc.paint()
    out.write_to_png(path)
    return out


def themes(d):
    found = []
    for fn in os.listdir(d):
        if fn.endswith(".toml"):
            with open(os.path.join(d, fn), "rb") as fh:
                t = tomllib.load(fh)
            found.append((t.get("order", 99), t["id"], t))
    return [t for _o, _i, t in sorted(found)]


def main():
    out = sys.argv[1]
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tdir = sys.argv[sys.argv.index("--themes") + 1] if "--themes" in sys.argv else os.path.join(here, "themes")
    sheet = sys.argv[sys.argv.index("--sheet") + 1] if "--sheet" in sys.argv else None
    rendered = {}
    rows = []
    for t in themes(tdir):
        sname, ic = t["name"], t["icons"]
        st = STYLES[ic["set"]]
        rim = (ic["rim"], ic.get("rim_width", 1.2)) if ic.get("rim") else None
        base = os.path.join(out, "usr/share/icons", "AlakaiXP-" + sname)
        dirs = []
        for px in SIZES:
            d = os.path.join(base, str(px))
            os.makedirs(d, exist_ok=True)
            dirs.append(str(px))
            for name, (fn, aliases) in ICONS.items():
                path = os.path.join(d, name + ".png")
                surf = render(fn, st, px, path, rim)
                if px == 48:
                    rendered[(sname, name)] = surf
                for a in aliases:
                    lp = os.path.join(d, a + ".png")
                    if os.path.lexists(lp):
                        os.remove(lp)
                    os.symlink(name + ".png", lp)
        with open(os.path.join(base, "index.theme"), "w") as fh:
            fh.write(f"[Icon Theme]\nName=AlakaiXP-{sname}\nComment=Alakai XP {sname} icons\n"
                     f"Inherits=Adwaita,hicolor\nDirectories={','.join(dirs)}\n\n")
            for dname in dirs:
                fh.write(f"[{dname}]\nSize={dname}\nType=Fixed\nContext=Applications\n\n")
        rows.append((sname, t["window"]["body"]))
        print("icons", sname, "->", base)
    if sheet:     # contact sheet: one row per theme, 48 px icons on the theme's window colour
        names = list(ICONS)
        sh = cairo.ImageSurface(cairo.FORMAT_RGB24, 16 + 58 * len(names), 16 + 70 * len(rows))
        cr = cairo.Context(sh)
        for i, (sname, bg) in enumerate(rows):
            cr.set_source_rgb(*rgb(bg))
            cr.rectangle(0, i * 70, sh.get_width(), 70)
            cr.fill()
            for j, n in enumerate(names):
                cr.set_source_surface(rendered[(sname, n)], 12 + 58 * j, 12 + i * 70)
                cr.paint()
        sh.write_to_png(sheet)


if __name__ == "__main__":
    main()
