#!/usr/bin/env python3
"""Turn Alakai XP theme token files into installable themes.

    python3 tools/make-theme.py <themes dir> <out root>

For every themes/<id>.toml it writes, under <out root>:

  usr/share/themes/AlakaiXP-<Name>/            scale 1.25 (Xft.dpi 120, the laptop)
  usr/share/themes/AlakaiXP-<Name>-100/        scale 1.0  (other laptops)
      index.theme
      gtk-3.0/gtk.css     Adwaita (built in) + this theme's own look
      gtk-2.0/gtkrc       minimal colours for old GTK2 programs
      xfwm4/themerc + PNG pieces   window frames, drawn once and sliced
  usr/share/alakai-xp/themes/<id>/
      start*.png          taskbar Start button (normal/hover/pressed, both scales)
      tokens.toml         (a copy, read by the shell, greeter and Helper)

Each theme has its own painter (frame, title buttons, Start button) and its own
CSS; the token file holds the colours and sizes they share with the shell.
  classic   the XP "Luna" blue look, as close to the real thing as we can draw it
  friendly  glossy sky-blue glass, round jelly buttons
  cartoon   comic stickers: ink outlines, hard shadows, halftone dots
  neon      a neon city at night: dark glass, thin cyan edges, hot pink close
A theme picks its painter with the painter token, so a new theme can reuse one
(Galaxy and Ocean reuse friendly with their own [palette] colours).
No compositor is needed: corners are shaped from the PNG alpha by xfwm4 and the
Cartoon hard shadow is opaque pixels in the frame.
"""
import math
import os
import re
import shutil
import sys
import tomllib

import cairo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from artlib import (bright, darken, gloss, halftone, hexc, lighten, mix, pill, radial,  # noqa: E402
                    rgb, rgba_css, rounded, rrect, src, text_size, vgrad)

SCALES = {"": 1.25, "-100": 1.0}
VW, VH = 360, 260          # virtual window drawn before slicing (unscaled px)
INK = "#1E1E2E"

# XP Luna colours (title gradient stops, frame rings), from the real theme's look
XP_TITLE = [(0, "#0997FF"), (0.08, "#0053EE"), (0.40, "#0050EE"), (0.88, "#0066FF"),
            (0.93, "#0066FF"), (0.95, "#005BFF"), (0.96, "#003DD7"), (1, "#003DD7")]
XP_RING_L = ["#0831D9", "#166AEE", "#0855DD", "#0855DD"]     # left/top, outside -> in
XP_RING_R = ["#00138C", "#001EA0", "#003BDA", "#0855DD"]     # right/bottom
XP_INACTIVE = "#C3D2F5"


def xp_inactive(c, t=0.62):
    return mix(c, XP_INACTIVE, t)


class Geo:
    """Sizes of one theme at one scale."""

    def __init__(self, t, s):
        self.t, self.s = t, s
        self.id = t["id"]
        self.painter = t.get("painter", t["id"])     # which painter draws this theme
        self.T = self.p(t["titlebar"]["height"])
        self.B = self.p(t["window"]["frame_width"])
        self.R = self.p(t["radius"]["window_top"])
        self.Rb = self.p(t["radius"]["window_bottom"])
        self.sh = self.p(t["window"].get("shadow_offset", 0)) if t["window"].get("shadow") == "hard" else 0
        self.W, self.H = self.p(VW), self.p(VH)
        self.CL = max(self.R, self.B) + 2
        self.CB = max(self.Rb, self.B)
        # title buttons: (size, gap before it, right margin)
        self.btn = {"classic": (21, 2, 5), "friendly": (24, 6, 8), "cartoon": (28, 6, 8), "neon": (26, 5, 8)}[self.painter]
        self.btn = tuple(self.p(v) for v in self.btn)

    def p(self, v):
        return max(1, round(v * self.s)) if v else 0


FRIENDLY_PALETTE = {
    # window frame and title buttons (frame_friendly, button_friendly, themerc)
    "frame_top": "#5CB3FF",
    "frame_bot": "#2A6FE6",
    "frame_edge": "#1B54C4",
    "frame_top_inactive": "#C9D8EE",
    "frame_bot_inactive": "#A9BEDF",
    "frame_edge_inactive": "#93A9CC",
    "close": "#FF6A5E",
    "close_inactive": "#E8A6A6",
    "glyph": "#FFFFFF",
    "title_shadow": "#1446A8",
    "title_shadow_inactive": "#9FB3D6",
    "title_fg_inactive": "#FFFFFF",
    # GTK CSS (FRIENDLY_CSS)
    "on_bar": "#FFFFFF",        # text on the taskbar, Start menu header/footer, dialog head
    "hover": "#2F7DF0",         # menu and Start menu hover
    "hover_fg": "#FFFFFF",
    "focus": "rgba(47,125,240,0.6)",
    "text": "#1F2D46",
    "btn_border": "#BCD0EE",
    "surface": "#FFFFFF",
    "btn_bot": "#EEF4FF",
    "btn_shadow": "rgba(30,70,140,0.12)",
    "tile_bot": "#F1F6FF",
    "field_border": "#C9DAF2",
    "go_light": "#5BD36E",
    "go": "#2DB84F",
    "go_dark": "#22A447",
    "btn_hover_bot": "#DDEBFF",
    "btn_hover_border": "#8FB4EE",
    "btn_active": "#CFE2FF",
    "soft": "#E3EEFF",
    "btn_active_shadow": "rgba(30,70,140,0.2)",
    "disabled_fg": "#9AA6BA",
    "disabled_bg": "#F3F6FB",
    "on_accent": "#FFFFFF",
    "go_border": "#1F9A41",
    "go_text_shadow": "rgba(0,0,0,0.2)",
    "go_hover": "#6FE281",
    "go_hover2": "#36C65A",
    "danger_border": "#C73030",
    "danger_light": "#FF7A7A",
    "danger": "#E04444",
    "accent": "#2F7DF0",
    "check_border": "#9FBDE8",
    "trough": "#E3EAF5",
    "slider_shadow": "rgba(0,0,0,0.25)",
    "scale_trough": "#DCE6F5",
    "scroll": "#B9CBE8",
    "scroll_hover": "#8FAEDD",
    "pane": "#EAF2FF",
    "line": "#D3E1F7",
    "tooltip_bg": "#1F2D46",
    "tooltip_fg": "#FFFFFF",
    "bar0": "#8EC5FF",
    "bar1": "#4D97F5",
    "bar2": "#3A86F0",
    "bar3": "#2C75E8",
    "bar4": "#1E63DA",
    "bar5": "#1D5ED2",
    "bar6": "#1A55C2",
    "task_top": "rgba(255,255,255,0.32)",
    "task_bot": "rgba(255,255,255,0.12)",
    "task_border": "rgba(255,255,255,0.35)",
    "task_hover_top": "rgba(255,255,255,0.45)",
    "task_hover_bot": "rgba(255,255,255,0.22)",
    "task_on_top": "rgba(10,40,120,0.45)",
    "task_on_bot": "rgba(10,40,120,0.25)",
    "task_on_border": "rgba(255,255,255,0.25)",
    "gold": "#FFD23F",
    "tray": "rgba(0,30,90,0.22)",
    "menu_border": "#1B54C4",
    "head0": "#7CC2FF",
    "head1": "#3D8CF3",
    "head2": "#2F7DF0",
    "head3": "#2A6FE6",
    "head_shadow": "rgba(10,40,120,0.5)",
    "rule0": "#FFD23F",
    "rule1": "#FF9F43",
    "rule2": "#FF6A5E",
    "menu_right": "#E6F0FF",
    "menu_right_fg": "#18407F",
    "menu_sep": "#D8E5F8",
    "foot0": "#2F7DF0",
    "foot1": "#1E63DA",
    "glass_hover": "rgba(255,255,255,0.22)",
    "dialog_body": "#F4F8FF",
    "tile_shadow": "rgba(30,70,140,0.10)",
    "heading": "#1E63DA",
    "taskpane_top": "#DDEBFF",
    "taskpane_bot": "#C7DCFB",
}


def palette(t):
    """Colours of the glossy (friendly) painter: Friendly's own, with the theme's
    [palette] table on top (unknown roles are refused, to catch typos)."""
    p = dict(FRIENDLY_PALETTE)
    for k, v in t.get("palette", {}).items():
        if k not in p:
            raise SystemExit(f"{t['id']}: unknown palette role {k}")
        p[k] = v
    return p


# ------------------------------------------------------------------ frames
def frame_classic(g, cr, active):
    W, H, T, B, R = g.W, g.H, g.T, g.B, g.R
    f = (lambda c: c) if active else xp_inactive
    edges = [round(k * B / 4) for k in range(5)]
    # rings below the title bar: nested outlines, light left/top, dark right/bottom
    for i in range(4):
        a, b = edges[i], edges[i + 1]
        if b <= a:
            continue
        src(cr, f(XP_RING_L[i]))
        cr.rectangle(a, T, b - a, H - T - a)
        cr.fill()
        src(cr, f(XP_RING_R[i]))
        cr.rectangle(W - b, T, b - a, H - T - a)
        cr.rectangle(a, H - b, W - 2 * a, b - a)
        cr.fill()
    src(cr, g.t["window"]["body"])
    cr.rectangle(B, T, W - 2 * B, H - T - B)
    cr.fill()
    # title bar
    cr.save()
    rounded(cr, 0, 0, W, T + 1, R, 0)
    cr.clip()
    cr.set_source(vgrad(0, T, [(st, f(c)) for st, c in XP_TITLE]))
    cr.paint()
    # outer edge: light on the left, dark on the right (the arc follows the corner)
    cr.set_line_width(1)
    for side, col in ((0, f("#0831D9")), (1, f("#001EA0"))):
        cr.save()
        cr.rectangle(side * W / 2, 0, W / 2, T)
        cr.clip()
        rounded(cr, 0.5, 0.5, W - 1, T + 4, R - 0.5, 0)
        src(cr, col)
        cr.stroke()
        cr.restore()
    cr.restore()


def frame_friendly(g, cr, active):
    W, H, T, B, R, Rb, P = g.W, g.H, g.T, g.B, g.R, g.Rb, palette(g.t)
    top, bot = (P["frame_top"], P["frame_bot"]) if active else (P["frame_top_inactive"], P["frame_bot_inactive"])
    edge = P["frame_edge"] if active else P["frame_edge_inactive"]
    rounded(cr, 0, 0, W, H, R, Rb)
    src(cr, edge)
    cr.fill()
    rounded(cr, 1, 1, W - 2, H - 2, R - 1, Rb - 1)
    stop = g.t["titlebar"].get("gradient_stop", 1.0)       # where the title reaches its bottom colour
    cr.set_source(vgrad(0, H, [(0, top), (T * stop / H, bot), (1, bot)]))
    cr.fill()
    # glass shine over the top half of the title
    cr.save()
    rounded(cr, 1, 1, W - 2, H - 2, R - 1, Rb - 1)
    cr.clip()
    cr.set_source(vgrad(1, T * 0.55, [(0, "#FFFFFF", 0.55 if active else 0.4), (1, "#FFFFFF", 0.10)]))
    rounded(cr, 2, 2, W - 4, T * 0.5, R - 2, g.p(6))
    cr.fill()
    cr.restore()
    # body with a thin inner line
    src(cr, mix(bot, "#000000", 0.12))
    cr.rectangle(B - 1, T - 1, W - 2 * B + 2, H - T - B + 2)
    cr.fill()
    src(cr, g.t["window"]["body"])
    cr.rectangle(B, T, W - 2 * B, H - T - B)
    cr.fill()
    if g.t["titlebar"].get("rivets"):      # a spaceship panel: two small rivet dots at each end
        rv = g.t["titlebar"]["rivets"]
        rr = max(1.5, g.p(2.2))
        for x in (R + g.p(2), R + g.p(10), W - R - g.p(2), W - R - g.p(10)):
            cr.arc(x, T - g.p(7), rr, 0, 2 * math.pi)
            src(cr, rv if active else mix(rv, bot, 0.6))
            cr.fill()
            cr.arc(x - rr * 0.3, T - g.p(7) - rr * 0.3, rr * 0.4, 0, 2 * math.pi)
            src(cr, "#FFFFFF", 0.7 if active else 0.3)
            cr.fill()


def frame_cartoon(g, cr, active):
    W, H, T, B, R, Rb, sh = g.W, g.H, g.T, g.B, g.R, g.Rb, g.sh
    title = g.t["titlebar"]["bg"] if active else "#E9DFC8"
    if sh:
        rounded(cr, sh, sh, W, H, R, Rb)
        src(cr, INK if active else "#8C8698")
        cr.fill()
    rounded(cr, 0, 0, W, H, R, Rb)
    src(cr, INK)
    cr.fill()
    cr.save()
    rounded(cr, B, B, W - 2 * B, H - 2 * B, max(0, R - B), max(0, Rb - B))
    cr.clip()
    src(cr, title)
    cr.paint()
    src(cr, g.t["window"]["body"])
    cr.rectangle(0, T, W, H)
    cr.fill()
    src(cr, INK)    # ink line under the title
    cr.rectangle(0, T - g.p(3), W, g.p(3))
    cr.fill()
    cr.restore()
    # shine: a short white stroke near the top-left corner
    if active:
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_width(g.p(3))
        src(cr, "#FFFFFF", 0.85)
        cr.arc(R + g.p(2), R + g.p(2), R - g.p(1), math.pi * 1.08, math.pi * 1.42)
        cr.stroke()
        cr.arc(R + g.p(2), R + g.p(2), R - g.p(1), math.pi * 1.5, math.pi * 1.56)
        cr.stroke()


def frame_neon(g, cr, active):
    """Dark glass with a thin electric edge; a cyan line under the title."""
    W, H, T, B, R, Rb, t = g.W, g.H, g.T, g.B, g.R, g.Rb, g.t
    edge = t["window"]["frame"] if active else t["window"].get("frame_inactive", "#2B3A6B")
    rounded(cr, 0, 0, W, H, R, Rb)
    src(cr, edge)
    cr.fill()
    rounded(cr, 1, 1, W - 2, H - 2, R - 1, max(0, Rb - 1))
    src(cr, t["titlebar"]["bg"] if active else t["titlebar"].get("bg_inactive", "#0F1630"))
    cr.fill()
    # a faint lighter band on the top of the title: static, no glow effect
    cr.save()
    rounded(cr, 1, 1, W - 2, H - 2, R - 1, max(0, Rb - 1))
    cr.clip()
    cr.set_source(vgrad(1, T, [(0, "#FFFFFF", 0.10 if active else 0.04), (0.5, "#FFFFFF", 0.0)]))
    cr.rectangle(0, 0, W, T)
    cr.fill()
    cr.restore()
    src(cr, t["titlebar"].get("line", edge) if active else edge)
    cr.rectangle(B - 1, T - max(1, g.p(1)), W - 2 * B + 2, max(1, g.p(1)))
    cr.fill()
    src(cr, t["window"]["body"])
    cr.rectangle(B, T, W - 2 * B, H - T - B)
    cr.fill()


FRAMES = {"classic": frame_classic, "friendly": frame_friendly, "cartoon": frame_cartoon, "neon": frame_neon}


def draw_window(g, active):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, g.W + g.sh, g.H + g.sh)
    cr = cairo.Context(surf)
    FRAMES[g.painter](g, cr, active)
    return surf


def slices(g):
    W, H, T, sh, CL, CB = g.W, g.H, g.T, g.sh, g.CL, g.CB
    mid = W // 2
    midy = (T + H) // 2
    bh = CB + sh
    return {
        "top-left": (0, 0, CL, T),
        "title-1": (CL, 0, 2, T),
        "title-2": (mid - 4, 0, 2, T),
        "title-3": (mid - 2, 0, 4, T),
        "title-4": (mid + 2, 0, 2, T),
        "title-5": (mid + 4, 0, 2, T),
        "top-right": (W - CL, 0, CL + sh, T),
        "left": (0, midy, g.B, 4),
        "right": (W - g.B, midy, g.B + sh, 4),
        "bottom-left": (0, H - CB, CL, bh),
        "bottom": (mid, H - CB, 4, bh),
        "bottom-right": (W - CL, H - CB, CL + sh, bh),
    }


def crop(surf, x, y, w, h, path):
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(out)
    cr.set_source_surface(surf, -x, -y)
    cr.paint()
    out.write_to_png(path)


# ------------------------------------------------------------------ title buttons
def glyph(cr, kind, x, y, n, lw, color, cap=cairo.LINE_CAP_SQUARE):
    """Draw a min/max/restore/close glyph in an n x n box at x, y."""
    src(cr, color)
    cr.set_line_width(lw)
    cr.set_line_cap(cap)
    cr.set_line_join(cairo.LINE_JOIN_ROUND if cap == cairo.LINE_CAP_ROUND else cairo.LINE_JOIN_MITER)
    if kind == "close":
        cr.move_to(x, y); cr.line_to(x + n, y + n)
        cr.move_to(x + n, y); cr.line_to(x, y + n)
        cr.stroke()
    elif kind == "hide":
        cr.move_to(x, y + n - lw / 2); cr.line_to(x + n * 0.62, y + n - lw / 2)
        cr.stroke()
    elif kind == "maximize":
        cr.rectangle(x, y, n, n)
        cr.stroke()
        cr.rectangle(x - lw / 2, y - lw / 2, n + lw, lw * 1.6)
        cr.fill()
    elif kind == "maximize-toggled":
        d = n * 0.32
        cr.rectangle(x + d, y, n - d, n - d)
        cr.stroke()
        cr.rectangle(x + d - lw / 2, y - lw / 2, n - d + lw, lw * 1.5)
        cr.fill()
        cr.rectangle(x, y + d, n - d, n - d)
        cr.stroke()
        cr.rectangle(x - lw / 2, y + d - lw / 2, n - d + lw, lw * 1.5)
        cr.fill()


def button_classic(g, cr, kind, state, active, x, y, n):
    """XP Luna: 21px rounded square, white rim, radial 'gel' fill."""
    stops = ([(0, "#CC4600"), (0.55, "#DC6527"), (0.70, "#CD7546"), (0.90, "#FFCCB2"), (1, "#FFFFFF")]
             if kind == "close" else
             [(0, "#0054E9"), (0.55, "#2263D5"), (0.70, "#4479E4"), (0.90, "#A3BBEC"), (1, "#FFFFFF")])
    k = {"normal": 1.0, "prelight": 1.2, "pressed": 0.88}[state]
    stops = [(t, bright(c, k)) for t, c in stops]
    rrect(cr, x + 0.5, y + 0.5, n - 1, n - 1, g.p(3))
    cr.set_source(radial(x + n * 0.9, y + n * 0.9, n * 1.27, stops))
    cr.fill_preserve()
    src(cr, "#FFFFFF")
    cr.set_line_width(1)
    cr.stroke()
    u = n / 21
    if kind == "hide":
        src(cr, "#FFFFFF")
        cr.rectangle(x + round(5 * u), y + round(12 * u), round(7 * u), max(2, round(3 * u)))
        cr.fill()
    elif kind == "close":
        glyph(cr, kind, x + 6.5 * u, y + 6.5 * u, 8 * u, max(2, 2.2 * u), "#FFFFFF", cairo.LINE_CAP_SQUARE)
    elif kind == "maximize":
        lw = max(1, round(u))
        bx, by, bw = x + round(5 * u), y + round(5 * u), round(10 * u)
        src(cr, "#FFFFFF")
        cr.rectangle(bx, by, bw, max(2, round(3 * u)))
        cr.fill()
        cr.set_line_width(lw)
        cr.rectangle(bx + lw / 2, by + lw / 2, bw - lw, bw - lw)
        cr.stroke()
    elif kind == "maximize-toggled":
        lw = max(1, round(u))
        src(cr, "#FFFFFF")
        cr.set_line_width(lw)
        for bx, by in ((x + round(8 * u), y + round(4 * u)), (x + round(4 * u), y + round(8 * u))):
            bw = round(8 * u)
            if bx < x + 6 * u:   # front window: clear what is behind it first
                rrect(cr, bx, by, bw, bw, 0)
                cr.set_source(radial(x + n * 0.9, y + n * 0.9, n * 1.27, stops))
                cr.fill()
                src(cr, "#FFFFFF")
            cr.rectangle(bx, by, bw, max(2, round(2 * u)))
            cr.fill()
            cr.rectangle(bx + lw / 2, by + lw / 2, bw - lw, bw - lw)
            cr.stroke()
    if not active:   # Luna washes inactive buttons out
        rrect(cr, x, y, n, n, g.p(3))
        src(cr, XP_INACTIVE, 0.55)
        cr.fill()


def button_friendly(g, cr, kind, state, active, x, y, n):
    """Round jelly buttons: coral close, glassy white min/max."""
    P = palette(g.t)
    bubble = g.t["titlebar"].get("buttons") == "bubble"
    cx, cy, r = x + n / 2, y + n / 2, n / 2 - 0.5
    if kind == "close":
        base = P["close"] if active else P["close_inactive"]
        k = {"normal": 1.0, "prelight": 1.12, "pressed": 0.85}[state]
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.set_source(vgrad(y, y + n, [(0, bright(lighten(base, 0.2), k)), (1, bright(darken(base, 0.15), k))]))
        cr.fill_preserve()
        src(cr, darken(base, 0.35), 0.7)
        cr.set_line_width(1)
        cr.stroke()
    else:
        a = {"normal": 0.22, "prelight": 0.38, "pressed": 0.12}[state]
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        src(cr, "#FFFFFF", a if active else a * 0.8)
        cr.fill_preserve()
        src(cr, "#FFFFFF", 0.65)
        cr.set_line_width(1)
        cr.stroke()
    # shine
    cr.save()
    cr.translate(cx, y + n * 0.32)
    cr.scale(r * 0.72, r * 0.38)
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()
    src(cr, "#FFFFFF", 0.35)
    cr.fill()
    if bubble:      # bubble glass: a bright rim and a small second glint low on the right
        cr.arc(cx, cy, r - 1, 0, 2 * math.pi)
        src(cr, "#FFFFFF", 0.55 if active else 0.3)
        cr.set_line_width(max(1, g.p(1.2)))
        cr.stroke()
        cr.arc(cx + r * 0.42, cy + r * 0.42, max(1, r * 0.13), 0, 2 * math.pi)
        src(cr, "#FFFFFF", 0.75 if active else 0.35)
        cr.fill()
    gs = n * 0.34
    glyph(cr, kind, cx - gs / 2, cy - gs / 2, gs, max(2, g.p(2.2)), P["glyph"], cairo.LINE_CAP_ROUND)


def button_cartoon(g, cr, kind, state, active, x, y, n):
    """Sticker squares: ink outline, hard shadow, bright fill."""
    fill = {"close": "#FF4D6D", "hide": "#FFD93B", "maximize": "#4ADE80", "maximize-toggled": "#4ADE80"}[kind]
    if not active:
        fill = mix(fill, "#F2EAD8", 0.65)
    if state == "prelight":
        fill = lighten(fill, 0.25)
    lw = g.p(3)
    sh = g.p(3)
    r = g.p(8)
    off = sh if state == "pressed" else 0
    bw = n - sh - lw
    bx, by = x + lw / 2 + off, y + lw / 2 + off
    if state != "pressed":
        rrect(cr, bx + sh, by + sh, bw, bw, r)
        src(cr, INK)
        cr.fill()
    rrect(cr, bx, by, bw, bw, r)
    src(cr, fill)
    cr.fill_preserve()
    src(cr, INK)
    cr.set_line_width(lw)
    cr.stroke()
    src(cr, "#FFFFFF", 0.9)          # shine dot
    cr.arc(bx + bw * 0.27, by + bw * 0.25, max(1.2, bw * 0.07), 0, 2 * math.pi)
    cr.fill()
    gs = bw * 0.4
    glyph(cr, kind, bx + (bw - gs) / 2, by + (bw - gs) / 2 + g.p(1), gs, g.p(3), INK, cairo.LINE_CAP_ROUND)


def button_neon(g, cr, kind, state, active, x, y, n):
    """Rounded squares: dark glass with a cyan edge; the close button is hot pink."""
    t = g.t
    cyan, navy = t["window"]["frame"], t["window"].get("base", "#0B1020")
    r = g.p(5)
    if kind == "close":
        fill = t["titlebar"]["close"] if active else mix(t["titlebar"]["close"], "#121A33", 0.6)
        fill = {"normal": fill, "prelight": lighten(fill, 0.2), "pressed": darken(fill, 0.2)}[state]
        rrect(cr, x + 0.5, y + 0.5, n - 1, n - 1, r)
        src(cr, fill)
        cr.fill()
        ink = navy
    else:
        rrect(cr, x + 0.5, y + 0.5, n - 1, n - 1, r)
        src(cr, {"normal": "#182346", "prelight": "#22305E", "pressed": "#0F1630"}[state])
        cr.fill_preserve()
        src(cr, cyan if active else "#2B3A6B")
        cr.set_line_width(1)
        cr.stroke()
        ink = cyan if active else "#6B7AA8"
    gs = n * 0.36
    glyph(cr, kind, x + (n - gs) / 2, y + (n - gs) / 2, gs, max(1.6, g.p(1.8)), ink, cairo.LINE_CAP_ROUND)


BUTTONS = {"classic": button_classic, "friendly": button_friendly, "cartoon": button_cartoon, "neon": button_neon}


def write_buttons(g, d, suf, active, title_bg):
    size, gap, _margin = g.btn
    w, T = size + gap, g.T
    y = (T - size) // 2 - (g.p(1) if g.painter == "cartoon" else 0)
    if g.painter == "classic":
        y = round(5 * g.s)
    for kind in ("close", "hide", "maximize", "maximize-toggled", "menu"):
        for state in ("normal", "prelight", "pressed"):
            if state != "normal" and not active:
                continue
            tag = suf if state == "normal" else state
            bw = w if kind != "menu" else g.p(26 if g.painter == "classic" else 30)
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, bw, T)
            cr = cairo.Context(surf)
            pat = cairo.SurfacePattern(title_bg)
            pat.set_extend(cairo.EXTEND_REPEAT)
            cr.set_source(pat)
            cr.paint()
            if kind != "menu":
                BUTTONS[g.painter](g, cr, kind, state, active, gap, y, size)
            surf.write_to_png(os.path.join(d, f"{kind}-{tag}.png"))


def write_xfwm4(t, s, d):
    os.makedirs(d, exist_ok=True)
    g = Geo(t, s)
    for active in (True, False):
        suf = "active" if active else "inactive"
        surf = draw_window(g, active)
        for name, box in slices(g).items():
            crop(surf, *box, os.path.join(d, f"{name}-{suf}.png"))
        title_bg = cairo.ImageSurface.create_from_png(os.path.join(d, f"title-3-{suf}.png"))
        write_buttons(g, d, suf, active, title_bg)
    fg = t["titlebar"]["fg"]
    P = palette(t)
    shadow = {"classic": ("true", "#0F1089", "#7F97D6"), "friendly": ("true", P["title_shadow"], P["title_shadow_inactive"]),
              "cartoon": ("false", INK, INK), "neon": ("false", "#0B1020", "#0B1020")}[g.painter]
    inactive_fg = {"classic": "#D8E4F8", "friendly": P["title_fg_inactive"], "cartoon": "#6B6578",
                   "neon": t["titlebar"].get("fg_inactive", "#8EA0C8")}[g.painter]
    with open(os.path.join(d, "themerc"), "w") as fh:
        fh.write(f"""# Alakai XP {t['name']} (generated by tools/make-theme.py; do not edit)
active_text_color={fg}
inactive_text_color={inactive_fg}
active_text_shadow_color={shadow[1]}
inactive_text_shadow_color={shadow[2]}
title_shadow_active={shadow[0]}
title_shadow_inactive=false
title_alignment=left
title_horizontal_offset={g.p(3)}
title_vertical_offset_active={g.p(1) if g.painter == 'classic' else 0}
title_vertical_offset_inactive={g.p(1) if g.painter == 'classic' else 0}
full_width_title=true
button_offset={g.CL - g.btn[1] + (g.p(2) if g.painter == 'classic' else 0)}
button_spacing=0
show_app_icon=true
maximized_offset=0
shadow_delta_height=0
shadow_delta_width=0
shadow_delta_x=0
shadow_delta_y=0
shadow_opacity=0
""")


# ------------------------------------------------------------------ Start button
def start_button(t, s, path, state, logo_png):
    g = Geo(t, s)
    h = g.p(t["taskbar"]["height"])
    f = t["font"]
    italic = "italic" in f["start_label_style"]
    px = g.p({"classic": 18, "friendly": 17, "cartoon": 19, "neon": 17}[g.painter])
    ext = text_size(f["family"] if g.painter != "classic" else "PT Sans", px, "start", True, italic)
    logo = g.p({"classic": 20, "friendly": 22, "cartoon": 24, "neon": 22}[g.painter])
    pad, gap = g.p(9), g.p(6)
    tail = {"classic": g.p(20), "friendly": g.p(14), "cartoon": g.p(16), "neon": g.p(14)}[g.painter]
    w = pad + logo + gap + math.ceil(ext.x_advance) + tail
    sh = g.p(3) if g.painter == "cartoon" else 0
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w + sh, h)
    cr = cairo.Context(surf)
    k = {"normal": 1.0, "hover": 1.12, "pressed": 0.85}[state]
    dy = g.p(1) if state == "pressed" else 0
    family = "PT Sans" if g.painter == "classic" else f["family"]

    if g.painter == "classic":
        rr = g.p(14)

        def shape():
            cr.new_path()
            cr.move_to(0, 0)
            cr.line_to(w - rr, 0)
            cr.curve_to(w - rr * 0.2, 0, w, h * 0.22, w, h / 2)
            cr.curve_to(w, h * 0.78, w - rr * 0.2, h, w - rr, h)
            cr.line_to(0, h)
            cr.close_path()
        shape()
        cr.set_source(vgrad(0, h, [(0, bright("#3E8E3E", k)), (0.06, bright("#77C777", k)),
                                   (0.16, bright("#53B053", k)), (0.45, bright("#3D9E3D", k)),
                                   (0.85, bright("#33913A", k)), (1, bright("#2A7A2A", k))]))
        cr.fill()
        # darker rim on the curved right edge, light line on the left
        cr.save()
        shape()
        cr.clip()
        src(cr, "#1C5E1C", 0.7)
        cr.set_line_width(g.p(2))
        shape()
        cr.stroke()
        src(cr, "#9EE09E", 0.55)
        cr.rectangle(0, 0, 1, h)
        cr.fill()
        cr.restore()
    elif g.painter == "friendly":
        m = g.p(5)
        bh = h - 2 * m
        base = t["start"]["bg"]
        pill(cr, 1, m, w - 2, bh)
        cr.set_source(vgrad(m, m + bh, [(0, bright(lighten(base, 0.28), k)), (1, bright(darken(base, 0.12), k))]))
        cr.fill_preserve()
        src(cr, darken(base, 0.35))
        cr.set_line_width(1)
        cr.stroke()
        gloss(cr, 3, m + 1, w - 6, bh - 2, (bh - 2) / 2, 0.55, 0.1, 0.5)
    elif g.painter == "neon":   # cyan-to-purple glass with a crisp light outline
        m = g.p(5)
        bh = h - 2 * m
        a, b = t["start"]["bg"], t["start"].get("bg2", t["start"]["bg"])
        rrect(cr, 1.5, m + 0.5, w - 3, bh - 1, g.p(8))
        lg = cairo.LinearGradient(0, 0, w, 0)
        lg.add_color_stop_rgb(0, *rgb(bright(a, k)))
        lg.add_color_stop_rgb(1, *rgb(bright(b, k)))
        cr.set_source(lg)
        cr.fill_preserve()
        src(cr, t["start"].get("outline", "#E6FBFF"))
        cr.set_line_width(max(1.5, g.p(1.5)))
        cr.stroke()
        src(cr, "#FFFFFF", 0.22)
        rrect(cr, 4, m + 3, w - 8, bh * 0.38, g.p(5))
        cr.fill()
    else:  # cartoon sticker
        m = g.p(6)
        bh = h - 2 * m - sh
        base = t["start"]["bg"] if state != "hover" else lighten(t["start"]["bg"], 0.25)
        lw = g.p(3)
        off = sh if state == "pressed" else 0
        if state != "pressed":
            pill(cr, lw / 2 + sh, m + sh, w - lw, bh)
            src(cr, INK)
            cr.fill()
        pill(cr, lw / 2 + off, m + off, w - lw, bh)
        src(cr, base)
        cr.fill_preserve()
        src(cr, INK)
        cr.set_line_width(lw)
        cr.stroke()
        dy = off
    # logo
    lg = cairo.ImageSurface.create_from_png(logo_png)
    cr.save()
    sc = logo / lg.get_width()
    cr.translate(pad + (dy if g.painter == "cartoon" else 0), (h - sh - logo) / 2 + dy)
    cr.scale(sc, sc)
    cr.set_source_surface(lg, 0, 0)
    cr.paint()
    cr.restore()
    # label
    cr.select_font_face(family, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                        cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(px)
    x = pad + logo + gap + (dy if g.painter == "cartoon" else 0)
    y = (h - sh) / 2 - (ext.y_bearing + ext.height / 2) + dy
    if g.painter not in ("cartoon", "neon"):
        src(cr, "#000000", 0.5 if g.painter == "classic" else 0.3)
        cr.move_to(x + 1, y + 1)
        cr.show_text("start")
    src(cr, t["start"]["fg"])
    cr.move_to(x, y)
    cr.show_text("start")
    surf.write_to_png(path)


# ------------------------------------------------------------------ GTK CSS
def tray_rules(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for block in css.split("}"):
        if "{" in block and re.search(r"power-manager-plugin", block.split("{")[0]):
            out.append(block.strip() + " }")
    return "\n".join(out) + "\n"


def css_common(t):
    """Structure shared by every theme; colours come from the tokens."""
    w, m, r = t["window"], t["menu"], t["radius"]
    text, body, base = w["text"], w["body"], w.get("base", "#FFFFFF")
    sel, sel_fg = m["selection"], m["selection_fg"]
    return f"""/* Alakai XP {t['name']}: generated by tools/make-theme.py from themes/{t['id']}.toml.
   Built on GTK's own Adwaita; this file gives it the theme's look. */
@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained.css");

@define-color theme_bg_color {body};
@define-color theme_fg_color {text};
@define-color theme_base_color {base};
@define-color theme_text_color {text};
@define-color theme_selected_bg_color {sel};
@define-color theme_selected_fg_color {sel_fg};
@define-color insensitive_fg_color {mix(text, body, 0.55)};
@define-color borders {mix(body, text, 0.3)};
@define-color alakai_title {t['titlebar']['bg']};
@define-color alakai_title_fg {t['titlebar']['fg']};
@define-color alakai_menu_header {m['header']};
@define-color alakai_menu_right {m['right_column']};
@define-color alakai_close {t['titlebar']['close']};
@define-color alakai_taskbar {t['taskbar']['bg']};
@define-color alakai_start {t['start']['bg']};

window, .background, dialog {{ background-color: {body}; color: {text}; }}
label {{ color: inherit; }}
label:disabled {{ color: {mix(text, body, 0.55)}; }}
textview text, treeview.view, iconview, list, .view, placessidebar list {{ background-color: {base}; color: {text}; }}
treeview.view:selected, list row:selected, iconview:selected, .view:selected, flowboxchild:selected,
textview text selection, entry selection, label selection {{ background-color: {sel}; color: {sel_fg}; }}
row:hover {{ background-color: {mix(base, sel, 0.18)}; }}
button {{ min-height: 24px; min-width: 24px; text-shadow: none; -gtk-icon-shadow: none; }}
button.titlebutton {{ min-height: 22px; min-width: 22px; padding: 0; }}
entry, spinbutton:not(.vertical) {{ min-height: 26px; }}
menu menuitem, .menu menuitem {{ min-height: 26px; padding: 2px 12px; }}
tooltip * {{ color: inherit; }}
.xfce4-panel button, .xfce4-panel label {{ text-shadow: none; }}
.genmon_imagebutton, .genmon_imagebutton:hover, .genmon_imagebutton:active, .genmon_imagebutton:checked {{
  padding: 0; margin: 0; border: none; background: none; box-shadow: none; min-height: 0; min-width: 0; outline: none;
}}
.alakai-terminal-panel {{ background: #14213D; padding: 6px; }}
/* windows in the background keep their look (no washed-out "backdrop" state) */
window:backdrop, .background:backdrop, dialog:backdrop {{ color: {text}; }}
label:backdrop:not(.alakai-heading), button:backdrop label, entry:backdrop, menuitem:backdrop {{ color: inherit; }}
image:backdrop, button:backdrop image, .view:backdrop {{ -gtk-icon-effect: none; opacity: 1; }}
.alakai-start .alakai-sub {{ opacity: 0.75; }}
"""


def css_classic(t):
    """XP Luna. Values follow the real look (Tahoma 8pt, #ECE9D8 face, #316AC5
    highlight, Luna buttons, green progress blocks, orange hot-track)."""
    return """
* { outline-color: rgba(0,0,0,0.6); outline-style: dotted; outline-width: 1px; -gtk-outline-radius: 0; }

/* ---------------- push buttons: white-to-beige, dark blue rim, orange glow on hover */
button {
  padding: 2px 10px; min-height: 21px; min-width: 21px; border-radius: 3px;
  border: 1px solid #003C74; color: #000000;
  background-image: linear-gradient(to bottom, #FFFFFF, #ECEBE6 86%, #D6D0C5);
  box-shadow: none;
}
button:backdrop { background-image: linear-gradient(to bottom, #FFFFFF, #ECEBE6 86%, #D6D0C5); border-color: #003C74; color: #000000; }
button.alakai-tile:backdrop { background-image: linear-gradient(to bottom, #FFFFFF, #F4F3EE); border-color: #C7C5B2; }
button:hover {
  box-shadow: inset -1px 1px #FFF0CF, inset 1px 2px #FDD889, inset -2px 2px #FBC761, inset 2px -2px #E5A01A;
}
button:active, button:checked {
  background-image: linear-gradient(to bottom, #CDCAC3, #E3E3DB 8%, #E5E5DE 94%, #F2F2F1);
  box-shadow: none;
}
button:focus { box-shadow: inset -1px 1px #CEE7FF, inset 1px 2px #98B8EA, inset -2px 2px #BCD4F6, inset 1px -1px #89ADE4, inset 2px -2px #89ADE4; }
button:disabled { color: #A1A192; border-color: #C9C7BA; background-image: linear-gradient(#F5F4EA, #F5F4EA); }
button.flat { border-color: transparent; background-image: none; background: transparent; }
button.flat:hover { border-color: #ACA899; background-image: linear-gradient(to bottom, #FFFFFF, #ECEBE6); box-shadow: none; }
button.suggested-action { font-weight: bold; }
button.titlebutton { border: none; background: none; box-shadow: none; }

/* ---------------- text boxes, lists */
entry, spinbutton:not(.vertical), textview.view {
  background: #FFFFFF; color: #000000; border: 1px solid #7F9DB9; border-radius: 0; box-shadow: none; padding: 2px 4px;
}
entry:focus { border-color: #7F9DB9; box-shadow: none; }
entry:disabled { background: #EBEBE4; }
treeview.view header button { border-radius: 0; border: none; border-bottom: 3px solid #E2DED6;
  border-right: 1px solid #C7C5B2; background-image: linear-gradient(#EBEADB, #EBEADB); padding: 2px 6px; }
treeview.view header button:hover { border-bottom-color: #F9B119; }

/* ---------------- check boxes and radio buttons: green tick, blue rim */
check, radio {
  min-width: 13px; min-height: 13px; border: 1px solid #1D5281; color: #21A121; -gtk-icon-shadow: none;
  background-image: linear-gradient(135deg, #DCDCD7, #FFFFFF);
}
check { border-radius: 0; }
check:hover, radio:hover { box-shadow: inset -2px -2px #F8B636, inset 2px 2px #FEDF9C; }
check:checked, radio:checked { background-image: linear-gradient(135deg, #DCDCD7, #FFFFFF); color: #21A121; }
radio:checked { -gtk-icon-source: -gtk-recolor(url("resource:///org/gtk/libgtk/theme/Adwaita/assets/bullet-symbolic.svg")); }

/* ---------------- menus: white, grey rim, blue hot-track */
menubar, .menubar { background: #ECE9D8; border-bottom: 1px solid #D4D0C8; padding: 0; }
menubar > menuitem { padding: 3px 8px; min-height: 18px; }
menubar > menuitem:hover { background: #316AC5; color: #FFFFFF; }
menu, .menu, .context-menu {
  background: #FFFFFF; color: #000000; border: 1px solid #ACA899; border-radius: 0; padding: 2px;
}
menu menuitem, .menu menuitem { min-height: 20px; padding: 2px 18px; border-radius: 0; }
menu menuitem:hover, .menu menuitem:hover { background: #316AC5; color: #FFFFFF; }
menu separator { background: #ACA899; min-height: 1px; margin: 3px 2px; }
popover, popover.background { background: #FFFFFF; border: 1px solid #ACA899; border-radius: 0; box-shadow: none; }

/* ---------------- toolbars, sidebars, status bars */
toolbar, .toolbar, headerbar, .titlebar, actionbar, statusbar, .primary-toolbar {
  background: #ECE9D8; color: #000000; border-color: #D4D0C8; box-shadow: none;
}
headerbar { background-image: linear-gradient(#F7F6F0, #ECE9D8); border-bottom: 1px solid #D4D0C8; }
.sidebar, placessidebar, placessidebar list, .sidebar list {
  background-image: linear-gradient(to bottom, #7BA2E7, #6375D6); color: #FFFFFF;
}
placessidebar row label, .sidebar row label { color: #FFFFFF; }
placessidebar row:selected, .sidebar row:selected { background: #316AC5; }

/* ---------------- tabs: white pages, orange line on the open tab */
notebook > header { background: #ECE9D8; border-color: #919B9C; }
notebook > header tab { padding: 3px 10px; min-height: 18px; border: 1px solid #919B9C; border-bottom: none;
  border-radius: 3px 3px 0 0; background-image: linear-gradient(#FFFFFF, #ECEBE5 86%, #D8D0C4); margin: 2px 0 0 0; }
notebook > header tab:hover { box-shadow: inset 0 2px #FFC83C; }
notebook > header tab:checked { background-image: linear-gradient(#FFFFFF, #FCFCFE); box-shadow: inset 0 2px #E68B2C, inset 0 3px #FFC83C; margin-top: 0; }
notebook > stack:not(:only-child) { background: #FCFCFE; border: 1px solid #919B9C; }

/* ---------------- progress: green blocks; scales; scroll bars in Luna blue */
progressbar trough { min-height: 14px; background: #FFFFFF; border: 1px solid #686868; border-radius: 3px; padding: 1px; }
progressbar progress { min-height: 12px; border-radius: 0;
  background-image: repeating-linear-gradient(to right, transparent 0, transparent 8px, #FFFFFF 8px, #FFFFFF 10px),
                    linear-gradient(to bottom, #ACEDAD, #7BE47D 14%, #4CDA50 28%, #2ED330 42%, #42D845 57%, #76E275 71%, #8FE791 85%, #FFFFFF); }
scale trough { background: #ECEBE6; border: 1px solid #9D9C99; border-radius: 2px; min-height: 3px; }
scale highlight { background: #2FB12F; }
scale slider { min-width: 11px; min-height: 21px; border-radius: 2px; border: 1px solid #1C5180;
  background-image: linear-gradient(#FFFFFF, #E2E1DC); box-shadow: inset 0 -3px #21A121; }
scrollbar { background: #F7F7F1; border: none; }
scrollbar slider { min-width: 15px; min-height: 15px; border-radius: 3px; border: 1px solid #FFFFFF;
  background-image: linear-gradient(to right, #C8D6FB, #BDCEFE 40%, #B4C8FB); box-shadow: 0 0 0 1px #9CB4ED; margin: 1px; }
scrollbar slider:hover { background-image: linear-gradient(to right, #DAE4FF, #CCDCFF); }
switch { border-radius: 3px; border: 1px solid #003C74; background: #FFFFFF; }
switch:checked { background: #2FB12F; }
switch slider { border-radius: 2px; background-image: linear-gradient(#FFFFFF, #ECEBE6 86%, #D6D0C5); border: 1px solid #003C74; }

frame > border, .frame { border: 1px solid #D0D0BF; border-radius: 3px; }
frame > label { color: #0046D5; }
tooltip, tooltip.background { background: #FFFFE1; color: #000000; border: 1px solid #000000; border-radius: 0; padding: 2px; }
separator { background: #D0D0BF; min-width: 1px; min-height: 1px; }

/* ---------------- taskbar: the Luna blue bar, light blue tray, blue task buttons */
.xfce4-panel.background, #XfcePanelWindow {
  background-image: linear-gradient(to bottom, #1F2F86 0, #3165C4 3%, #3682E5 6%, #4490E6 10%, #3883E5 12%,
    #2B71E0 15%, #2663DA 18%, #235BD6 20%, #2258D5 23%, #2157D6 38%, #245DDB 54%, #2562DF 86%, #245FDC 89%,
    #2158D4 92%, #1D4EC0 95%, #1941A5 98%);
  border: none; color: #FFFFFF;
}
.xfce4-panel button, .xfce4-panel label { color: #FFFFFF; }
.xfce4-panel button { min-height: 0; min-width: 0; box-shadow: none; border: none; background: transparent; background-image: none; }
#tasklist-2 button {
  margin: 2px 1px 1px 2px; padding: 0 8px 0 6px; min-width: 150px; border-radius: 3px;
  background-image: none; background-color: #3C81F3; border: 1px solid #1D50C6;
  box-shadow: inset -1px 0 rgba(0,0,0,0.3), inset 1px 1px 1px rgba(255,255,255,0.25);
}
#tasklist-2 button:hover { background-color: #53A3FF; }
#tasklist-2 button:checked { background-color: #1E52B7; border-color: #1A3F94;
  box-shadow: inset 0 0 1px 1px rgba(0,0,0,0.25), inset 1px 1px 1px rgba(0,0,0,0.6); }
#tasklist-2 button label { color: #FFFFFF; }
#systray-4 > *, #pulseaudio-5 > *, #power-manager-plugin-6 button, #clock-7 > * {
  background-image: linear-gradient(to bottom, #0C59B9 1%, #139EE9 6%, #18B5F2 10%, #139BEB 14%, #1290E8 19%,
    #0D8DEA 63%, #0D9FF1 81%, #0F9EED 88%, #119BE9 91%, #1392E2 94%, #137ED7 97%, #095BC9 100%);
}
#power-manager-plugin-6 button { border-radius: 0; padding: 0 3px; }
#systray-4 > * { border-left: 1px solid #1042AF; box-shadow: inset 1px 0 1px #18BBFF; padding-left: 8px; }
#clock-7 > * { padding-right: 6px; }
#clock-7 label, #clock-7 button { color: #FFFFFF; padding: 0 6px; font-weight: normal; }

/* ---------------- the Start menu (Alakai XP shell): XP's two columns */
.alakai-start { background: #FFFFFF; border: 1px solid #1854C6; border-radius: 7px 7px 0 0; }
.alakai-start-header {
  border-radius: 6px 6px 0 0; padding: 6px 8px;
  background-image: linear-gradient(to bottom, #1868CE 0%, #0E60CB 12%, #0E60CB 20%, #1164CF 32%, #1667CF 33%,
    #1B6CD3 47%, #1E70D9 54%, #2476DC 60%, #297AE0 65%, #3482E3 77%, #3786E5 79%, #428EE9 90%, #4791EB 100%);
  box-shadow: inset 0 1px #3C8AE8;
}
.alakai-start-header label { color: #FFFFFF; font-weight: bold; font-size: 14px; text-shadow: 1px 1px #0B3D9E; }
.alakai-start-picture { border: 2px solid #FFFFFF; border-radius: 3px; background: #FFFFFF; box-shadow: 0 0 0 1px #6A9BE5; }
.alakai-start-rule { min-height: 2px;
  background-image: linear-gradient(to right, rgba(218,136,74,0), #DA884A 30%, #DA884A 70%, rgba(218,136,74,0)); }
.alakai-start-left { background: #FFFFFF; padding: 6px 2px 2px 2px; }
.alakai-start-right { background: #D3E5FA; border-left: 1px solid #95BDEE; padding: 6px 2px 2px 2px; }
.alakai-start button { border: none; background: transparent; background-image: none; box-shadow: none;
  padding: 3px 6px; border-radius: 0; min-height: 0; }
.alakai-start-left button label { color: #000000; }
.alakai-start-right button label { color: #00136B; font-weight: normal; }
.alakai-start-right button.alakai-strong label { font-weight: bold; }
.alakai-start-left button:hover, .alakai-start-right button:hover { background: #2F71CD; }
.alakai-start-left button:hover label, .alakai-start-right button:hover label { color: #FFFFFF; }
.alakai-start .alakai-sep { min-height: 1px; margin: 4px 10px;
  background-image: linear-gradient(to right, rgba(0,0,0,0), rgba(0,0,0,0.13) 20%, rgba(0,0,0,0.13) 80%, rgba(0,0,0,0)); }
.alakai-start-right .alakai-sep { background-image: linear-gradient(to right, rgba(135,179,226,0), #87B3E2 20%, #87B3E2 80%, rgba(135,179,226,0)); }
.alakai-start .alakai-allprograms label { font-weight: bold; }
.alakai-start-footer {
  padding: 4px 8px;
  background-image: linear-gradient(to bottom, #4282D6 0%, #3B85E0 3%, #418AE3 5%, #418AE3 17%, #3C87E2 21%,
    #3786E4 26%, #3482E3 29%, #2E7EE1 39%, #2374DF 49%, #2072DB 57%, #196EDB 62%, #176BD8 72%, #1468D5 75%,
    #1165D2 83%, #0F61CB 88%);
}
.alakai-start-footer button { background: transparent; background-image: none; border: none; box-shadow: none; padding: 2px 6px; }
.alakai-start-footer button:hover { background: rgba(60,80,210,0.5); }
.alakai-start-footer button label { color: #FFFFFF; text-shadow: 1px 1px rgba(0,0,0,0.3); }

/* ---------------- Turn off / Log off dialogs (XP's dark blue box) */
.alakai-xpdialog { background: #5A7EDC; }
.alakai-xpdialog-head { background: #00309C; padding: 10px 14px; }
.alakai-xpdialog-head label { color: #FFFFFF; font-size: 18px; }
.alakai-xpdialog-body { background-image: linear-gradient(to bottom, #6F8CE0, #5A7EDC 30%, #5A7EDC 70%, #4D6FD0);
  box-shadow: inset 0 2px #8DA7EA; padding: 22px 18px; }
.alakai-xpdialog-body label { color: #FFFFFF; }
.alakai-xpdialog-foot { background: #00309C; padding: 8px 14px; }
.alakai-xpdialog-body button { background: transparent; background-image: none; border: none; box-shadow: none; }
.alakai-xpdialog-body button:hover, .alakai-xpdialog-body button:focus, .alakai-xpdialog-body button:active { background: transparent; background-image: none; box-shadow: none; border: none; }
.alakai-xpdialog-body button:hover label { text-decoration: underline; }

/* ---------------- Alakai XP's own windows */
.alakai-tile { background-image: linear-gradient(to bottom, #FFFFFF, #F4F3EE); border: 1px solid #C7C5B2; border-radius: 3px; padding: 10px; }
button.alakai-tile:hover { box-shadow: inset -1px 1px #FFF0CF, inset 1px 2px #FDD889, inset -2px 2px #FBC761, inset 2px -2px #E5A01A; }
.alakai-heading, .alakai-heading:backdrop { font-size: 18px; font-weight: bold; color: #0046D5; }
.alakai-taskpane { background-image: linear-gradient(to bottom, #7BA2E7, #6375D6); padding: 10px; }
.alakai-taskbox { background: #D6DFF7; border-radius: 3px 3px 0 0; padding: 0; }
.alakai-taskbox-head { background-image: linear-gradient(to right, #FFFFFF, #C6D3F7); border-radius: 3px 3px 0 0; padding: 5px 10px; }
.alakai-taskbox-head label { color: #215DC6; font-weight: bold; }
.alakai-taskbox button { background: transparent; background-image: none; border: none; box-shadow: none; padding: 2px 10px; }
.alakai-taskbox button label { color: #215DC6; }
.alakai-taskbox button:hover label { color: #428EFF; text-decoration: underline; }
"""


FRIENDLY_CSS = """
* { outline-color: @@focus@@; outline-width: 2px; -gtk-outline-radius: 10px; }

button {
  padding: 4px 16px; min-height: 32px; min-width: 32px; border-radius: 10px; color: @@text@@;
  border: 1px solid @@btn_border@@; background-image: linear-gradient(to bottom, @@surface@@, @@btn_bot@@);
  box-shadow: 0 1px @@btn_shadow@@;
}
button:backdrop { background-image: linear-gradient(to bottom, @@surface@@, @@btn_bot@@); border-color: @@btn_border@@; color: @@text@@; }
button.alakai-tile:backdrop { background-image: linear-gradient(to bottom, @@surface@@, @@tile_bot@@); border-color: @@field_border@@; }
button.suggested-action:backdrop { background-image: linear-gradient(to bottom, @@go_light@@, @@go@@ 55%, @@go_dark@@); }
button:hover { background-image: linear-gradient(to bottom, @@surface@@, @@btn_hover_bot@@); border-color: @@btn_hover_border@@; }
button:active, button:checked { background-image: linear-gradient(to bottom, @@btn_active@@, @@soft@@); box-shadow: inset 0 1px 2px @@btn_active_shadow@@; }
button:disabled { color: @@disabled_fg@@; background-image: linear-gradient(@@disabled_bg@@, @@disabled_bg@@); }
button.flat { border-color: transparent; background-image: none; background: transparent; box-shadow: none; }
button.flat:hover { background: @@soft@@; }
button.suggested-action { color: @@on_accent@@; border-color: @@go_border@@;
  background-image: linear-gradient(to bottom, @@go_light@@, @@go@@ 55%, @@go_dark@@); text-shadow: 0 1px @@go_text_shadow@@; }
button.suggested-action:hover { background-image: linear-gradient(to bottom, @@go_hover@@, @@go_hover2@@); }
button.suggested-action label { color: @@on_accent@@; }
button.destructive-action { color: @@on_accent@@; border-color: @@danger_border@@; background-image: linear-gradient(@@danger_light@@, @@danger@@); }
button.titlebutton { border: none; background: none; box-shadow: none; }

entry, spinbutton:not(.vertical) {
  min-height: 34px; background: @@surface@@; color: @@text@@; border-radius: 10px; border: 2px solid @@field_border@@; box-shadow: none; padding: 0 10px;
}
entry:focus { border-color: @@accent@@; }
check, radio { min-width: 20px; min-height: 20px; border: 2px solid @@check_border@@; background: @@surface@@; color: @@on_accent@@; }
check { border-radius: 6px; }
check:checked, radio:checked { background: @@go@@; border-color: @@go_dark@@; color: @@on_accent@@; }
switch { border-radius: 999px; border: 2px solid @@field_border@@; background: @@trough@@; min-width: 46px; }
switch:checked { background: @@go@@; border-color: @@go_dark@@; }
switch slider { border-radius: 999px; background: @@surface@@; border: none; box-shadow: 0 1px 3px @@slider_shadow@@; }
progressbar trough { min-height: 14px; border-radius: 999px; background: @@trough@@; border: none; }
progressbar progress { min-height: 14px; border-radius: 999px; border: none;
  background-image: linear-gradient(to bottom, @@go_hover@@, @@go@@); }
scale trough { background: @@scale_trough@@; border-radius: 999px; min-height: 6px; }
scale highlight { background: @@accent@@; border-radius: 999px; }
scale slider { min-width: 22px; min-height: 22px; border-radius: 999px; background: @@surface@@; border: 2px solid @@accent@@; }
scrollbar { background: transparent; border: none; }
scrollbar slider { min-width: 10px; min-height: 10px; border-radius: 999px; background: @@scroll@@; border: 2px solid transparent; }
scrollbar slider:hover { background: @@scroll_hover@@; }

menubar, .menubar { background: @@pane@@; padding: 2px; }
menubar > menuitem { padding: 4px 12px; border-radius: 8px; }
menubar > menuitem:hover { background: @@hover@@; color: @@hover_fg@@; }
menu, .menu, .context-menu { background: @@surface@@; color: @@text@@; border: 1px solid @@btn_border@@; border-radius: 12px; padding: 6px; }
menu menuitem, .menu menuitem { min-height: 30px; padding: 2px 14px; border-radius: 8px; }
menu menuitem:hover, .menu menuitem:hover { background: @@hover@@; color: @@hover_fg@@; }
popover, popover.background { background: @@surface@@; border: 1px solid @@btn_border@@; border-radius: 14px; }
toolbar, .toolbar, headerbar, .titlebar, actionbar, statusbar, .primary-toolbar {
  background: @@pane@@; color: @@text@@; border-color: @@line@@; box-shadow: none;
}
.sidebar, placessidebar, placessidebar list, .sidebar list { background: @@pane@@; }
placessidebar row { border-radius: 8px; margin: 1px 4px; }
notebook > header { background: @@pane@@; border: none; }
notebook > header tab { padding: 6px 14px; border-radius: 10px 10px 0 0; }
notebook > header tab:checked { background: @@surface@@; box-shadow: inset 0 -3px @@accent@@; }
tooltip, tooltip.background { background: @@tooltip_bg@@; color: @@tooltip_fg@@; border-radius: 8px; border: none; padding: 4px 8px; }
frame > border { border: 1px solid @@line@@; border-radius: 12px; }

/* ---------------- taskbar: glossy blue glass */
.xfce4-panel.background, #XfcePanelWindow {
  background-image: linear-gradient(to bottom, @@bar0@@ 0, @@bar1@@ 3%, @@bar2@@ 12%, @@bar3@@ 48%, @@bar4@@ 52%, @@bar5@@ 90%, @@bar6@@);
  border: none; color: @@on_bar@@;
}
.xfce4-panel button { min-height: 0; min-width: 0; box-shadow: none; border: none; background: transparent; background-image: none; }
.xfce4-panel button, .xfce4-panel label { color: @@on_bar@@; }
#tasklist-2 button {
  margin: 5px 3px; padding: 0 12px; min-width: 170px; border-radius: 10px;
  background-image: linear-gradient(to bottom, @@task_top@@, @@task_bot@@);
  border: 1px solid @@task_border@@;
}
#tasklist-2 button:hover { background-image: linear-gradient(to bottom, @@task_hover_top@@, @@task_hover_bot@@); }
#tasklist-2 button:checked { background-image: linear-gradient(to bottom, @@task_on_top@@, @@task_on_bot@@);
  border-color: @@task_on_border@@; box-shadow: inset 0 -3px @@gold@@; }
#tasklist-2 button label { color: @@on_bar@@; font-weight: bold; }
#systray-4 > *, #pulseaudio-5 > *, #power-manager-plugin-6 button, #clock-7 > * { background: @@tray@@; }
#systray-4 > * { border-radius: 12px 0 0 12px; padding-left: 10px; margin: 5px 0 5px 6px; }
#pulseaudio-5 > *, #power-manager-plugin-6 button { margin: 5px 0; border-radius: 0; padding: 0 4px; }
#clock-7 > * { border-radius: 0 12px 12px 0; margin: 5px 6px 5px 0; }
#clock-7 label, #clock-7 button { color: @@on_bar@@; padding: 0 10px; font-weight: bold; }

/* ---------------- Start menu */
.alakai-start { background: @@surface@@; border: 1px solid @@menu_border@@; border-radius: 18px 18px 0 0; }
.alakai-start-header { padding: 12px 14px; border-radius: 17px 17px 0 0;
  background-image: linear-gradient(to bottom, @@head0@@, @@head1@@ 45%, @@head2@@ 55%, @@head3@@); }
.alakai-start-header label { color: @@on_bar@@; font-weight: 800; font-size: 19px; text-shadow: 0 1px @@head_shadow@@; }
.alakai-start-picture { border: 3px solid @@on_accent@@; border-radius: 999px; background: @@surface@@; }
.alakai-start-rule { min-height: 3px; background-image: linear-gradient(to right, @@rule0@@, @@rule1@@, @@rule2@@); }
.alakai-start-left { background: @@surface@@; padding: 8px 4px; }
.alakai-start-right { background: @@menu_right@@; padding: 8px 4px; }
.alakai-start button { border: none; background: transparent; background-image: none; box-shadow: none; padding: 5px 10px; border-radius: 12px; min-height: 0; }
.alakai-start button label { color: @@text@@; }
.alakai-start-right button label { color: @@menu_right_fg@@; font-weight: bold; }
.alakai-start-left button:hover, .alakai-start-right button:hover { background: @@hover@@; }
.alakai-start-left button:hover label, .alakai-start-right button:hover label { color: @@hover_fg@@; }
.alakai-start .alakai-sep { background: @@menu_sep@@; min-height: 2px; margin: 6px 12px; border-radius: 2px; }
.alakai-start .alakai-allprograms { background: @@pane@@; }
.alakai-start .alakai-allprograms label { font-weight: bold; }
.alakai-start-footer { padding: 8px 10px; background-image: linear-gradient(to bottom, @@foot0@@, @@foot1@@); }
.alakai-start-footer button { background: transparent; background-image: none; border: none; box-shadow: none; border-radius: 12px; padding: 4px 10px; }
.alakai-start-footer button:hover { background: @@glass_hover@@; }
.alakai-start-footer button label { color: @@on_bar@@; font-weight: bold; }

.alakai-xpdialog { background: @@surface@@; border: 2px solid @@accent@@; border-radius: 16px; }
.alakai-xpdialog-head { border-radius: 14px 14px 0 0; padding: 14px 18px; background-image: linear-gradient(to bottom, @@head0@@, @@head2@@); }
.alakai-xpdialog-head label { color: @@on_bar@@; font-size: 20px; font-weight: 800; }
.alakai-xpdialog-body { padding: 24px 20px; background: @@dialog_body@@; }
.alakai-xpdialog-body button { border-radius: 18px; background-image: linear-gradient(@@surface@@, @@btn_bot@@); }
.alakai-xpdialog-foot { padding: 10px 18px; background: @@pane@@; border-radius: 0 0 14px 14px; }

.alakai-tile { background-image: linear-gradient(to bottom, @@surface@@, @@tile_bot@@); border: 1px solid @@field_border@@; border-radius: 18px; padding: 14px;
  box-shadow: 0 2px @@tile_shadow@@; }
button.alakai-tile:hover { border-color: @@accent@@; background-image: linear-gradient(to bottom, @@surface@@, @@soft@@); }
.alakai-heading, .alakai-heading:backdrop { font-size: 22px; font-weight: 800; color: @@heading@@; }
.alakai-taskpane { background-image: linear-gradient(to bottom, @@taskpane_top@@, @@taskpane_bot@@); padding: 12px; }
.alakai-taskbox { background: @@surface@@; border-radius: 14px; }
.alakai-taskbox-head { padding: 8px 12px; }
.alakai-taskbox-head label { color: @@heading@@; font-weight: 800; }
.alakai-taskbox button { background: transparent; background-image: none; border: none; box-shadow: none; border-radius: 10px; }
.alakai-taskbox button:hover { background: @@soft@@; }
"""


def css_friendly(t):
    """Glossy glass. Every colour is a palette role (FRIENDLY_PALETTE), so a theme
    with painter = "friendly" can reuse it with its own [palette] colours."""
    css = FRIENDLY_CSS
    P = palette(t)
    for role, value in P.items():
        css = css.replace(f"@@{role}@@", value)
    if t.get("dark"):   # Adwaita's own hover/active text is dark grey: keep light text on dark buttons
        css += f"""
/* ---------------- dark theme: light text in every button state */
button:hover, button:active, button:checked, button:focus, button:backdrop,
button:hover label, button:active label, button:checked label, button:focus label,
notebook > header tab, notebook > header tab:hover, notebook > header tab:checked {{ color: {P['text']}; text-shadow: none; }}
button.suggested-action:hover, button.suggested-action:hover label, button.destructive-action:hover {{ color: {P['on_accent']}; }}
entry, entry:focus, spinbutton:not(.vertical) {{ caret-color: {P['text']}; }}
entry placeholder, entry .dim-label, .dim-label {{ color: {mix(P['text'], t['window']['body'], 0.35)}; }}
"""
    return css


def css_cartoon(t):
    return f"""
* {{ outline-color: {INK}; outline-width: 2px; -gtk-outline-radius: 10px; }}

button {{
  padding: 4px 16px; min-height: 34px; min-width: 34px; border-radius: 12px; color: {INK}; font-weight: 600;
  border: 3px solid {INK}; background: #FFFFFF; background-image: none; box-shadow: 3px 3px 0 {INK};
}}
button:backdrop {{ background: #FFFFFF; border-color: {INK}; color: {INK}; box-shadow: 3px 3px 0 {INK}; }}
button.alakai-tile:backdrop {{ box-shadow: 4px 4px 0 {INK}; }}
button.suggested-action:backdrop {{ background: #4ADE80; }}
button:hover {{ background: #FFF3C4; }}
button:active, button:checked {{ background: #FFD93B; box-shadow: none; margin: 0; }}
button:disabled {{ color: #9C97A8; border-color: #9C97A8; box-shadow: 3px 3px 0 #9C97A8; }}
button.flat {{ border-color: transparent; background: transparent; box-shadow: none; }}
button.flat:hover {{ background: #FFF3C4; border-color: {INK}; }}
button.suggested-action {{ background: #4ADE80; color: {INK}; }}
button.suggested-action:hover {{ background: #7BEAA3; }}
button.destructive-action {{ background: #FF4D6D; color: {INK}; }}
button.titlebutton {{ border: none; background: none; box-shadow: none; }}

entry, spinbutton:not(.vertical) {{
  min-height: 36px; background: #FFFFFF; color: {INK}; border-radius: 12px; border: 3px solid {INK}; box-shadow: inset 0 3px rgba(30,30,46,0.08); padding: 0 10px;
}}
entry:focus {{ background: #FFFDF5; border-color: #6C5CE7; }}
check, radio {{ min-width: 20px; min-height: 20px; border: 3px solid {INK}; background: #FFFFFF; color: {INK}; }}
check {{ border-radius: 6px; }}
check:checked, radio:checked {{ background: #FFD93B; color: {INK}; }}
switch {{ border-radius: 999px; border: 3px solid {INK}; background: #FFFFFF; min-width: 48px; }}
switch:checked {{ background: #4ADE80; }}
switch slider {{ border-radius: 999px; background: #FFFFFF; border: 3px solid {INK}; }}
progressbar trough {{ min-height: 18px; border-radius: 999px; background: #FFFFFF; border: 3px solid {INK}; }}
progressbar progress {{ min-height: 12px; border-radius: 999px; border: none;
  background-image: repeating-linear-gradient(135deg, #FF8A3D 0, #FF8A3D 8px, #FFB067 8px, #FFB067 16px); }}
scale trough {{ background: #FFFFFF; border: 3px solid {INK}; border-radius: 999px; min-height: 8px; }}
scale highlight {{ background: #6C5CE7; border-radius: 999px; }}
scale slider {{ min-width: 24px; min-height: 24px; border-radius: 999px; background: #FFD93B; border: 3px solid {INK}; }}
scrollbar {{ background: transparent; border: none; }}
scrollbar slider {{ min-width: 12px; min-height: 12px; border-radius: 999px; background: #6C5CE7; border: 2px solid {INK}; }}

menubar, .menubar {{ background: #FFF0C2; border-bottom: 3px solid {INK}; padding: 2px; }}
menubar > menuitem {{ padding: 4px 12px; border-radius: 10px; }}
menubar > menuitem:hover {{ background: #FFD93B; }}
menu, .menu, .context-menu {{ background: #FFFBEF; color: {INK}; border: 3px solid {INK}; border-radius: 14px; padding: 6px; }}
menu menuitem, .menu menuitem {{ min-height: 30px; padding: 2px 14px; border-radius: 10px; }}
menu menuitem:hover, .menu menuitem:hover {{ background: #FFD93B; color: {INK}; }}
popover, popover.background {{ background: #FFFBEF; border: 3px solid {INK}; border-radius: 16px; }}
toolbar, .toolbar, headerbar, .titlebar, actionbar, statusbar, .primary-toolbar {{
  background: #FFF0C2; color: {INK}; border-color: {INK}; box-shadow: none;
}}
.sidebar, placessidebar, placessidebar list, .sidebar list {{ background: #FFF3C4; }}
placessidebar row {{ border-radius: 10px; margin: 2px 4px; }}
notebook > header {{ background: #FFF0C2; border-bottom: 3px solid {INK}; }}
notebook > header tab {{ padding: 6px 14px; border-radius: 12px 12px 0 0; }}
notebook > header tab:checked {{ background: #FFD93B; box-shadow: inset 0 0 0 3px {INK}; }}
tooltip, tooltip.background {{ background: {INK}; color: #FFFFFF; border-radius: 10px; border: none; padding: 4px 8px; }}
frame > border {{ border: 3px solid {INK}; border-radius: 14px; }}
row:hover {{ background-color: #FFF3C4; }}
treeview.view:selected, list row:selected, iconview:selected, .view:selected {{ background-color: #FFD93B; color: {INK}; }}

/* ---------------- taskbar: purple with dots and an ink top line */
.xfce4-panel.background, #XfcePanelWindow {{
  background-color: #6C5CE7;
  background-image: radial-gradient(circle, rgba(255,255,255,0.13) 18%, transparent 22%);
  background-size: 12px 12px;
  border: none; box-shadow: inset 0 3px {INK}; color: #FFFFFF;
}}
.xfce4-panel button {{ min-height: 0; min-width: 0; box-shadow: none; border: none; background: transparent; background-image: none; }}
.xfce4-panel button, .xfce4-panel label {{ color: #FFFFFF; }}
#tasklist-2 button {{
  margin: 8px 4px 6px 4px; padding: 0 12px; min-width: 170px; border-radius: 12px;
  background: #FFFFFF; border: 3px solid {INK}; box-shadow: 3px 3px 0 {INK};
}}
#tasklist-2 button label {{ color: {INK}; font-weight: 600; }}
#tasklist-2 button:hover {{ background: #FFF3C4; }}
#tasklist-2 button:checked {{ background: #FFD93B; box-shadow: none; }}
#pulseaudio-5 > *, #power-manager-plugin-6 button, #clock-7 > * {{ background: #FFFFFF; border-top: 3px solid {INK}; border-bottom: 3px solid {INK}; margin: 7px 0; }}
#power-manager-plugin-6 button {{ border-radius: 0; padding: 0 4px; border-left: none; border-right: none; box-shadow: none; }}
#pulseaudio-5 > * {{ border-left: 3px solid {INK}; border-radius: 14px 0 0 14px; padding: 0 4px 0 10px; margin-left: 4px; box-shadow: none; }}
#power-manager-plugin-6 button, #pulseaudio-5 button {{ min-height: 0; padding-top: 0; padding-bottom: 0; }}
#systray-4 > * {{ padding: 0 4px; }}
#clock-7 > * {{ border-right: 3px solid {INK}; border-radius: 0 14px 14px 0; margin-right: 8px; }}
#pulseaudio-5 button, #power-manager-plugin-6 button {{ color: {INK}; -gtk-icon-style: symbolic; }}
#clock-7 label, #clock-7 button, #systray-4 label {{ color: {INK}; padding: 0 10px; font-weight: bold; }}

/* ---------------- Start menu */
.alakai-start {{ background: #FFFBEF; border: 3px solid {INK}; border-radius: 20px 20px 0 0; }}
.alakai-start-header {{ padding: 12px 14px; border-radius: 17px 17px 0 0; background-color: #6C5CE7;
  background-image: radial-gradient(circle, rgba(255,255,255,0.18) 18%, transparent 22%); background-size: 12px 12px;
  border-bottom: 3px solid {INK}; }}
.alakai-start-header label {{ color: #FFFFFF; font-weight: bold; font-size: 20px; text-shadow: 2px 2px {INK}; }}
.alakai-start-picture {{ border: 3px solid {INK}; border-radius: 999px; background: #FFD93B; }}
.alakai-start-rule {{ min-height: 0; }}
.alakai-start-left {{ background: #FFFBEF; padding: 8px 4px; }}
.alakai-start-right {{ background: #FFF3C4; border-left: 3px solid {INK}; padding: 8px 4px; }}
.alakai-start button {{ border: 3px solid transparent; background: transparent; box-shadow: none; padding: 4px 10px; border-radius: 12px; min-height: 0; }}
.alakai-start button label {{ color: {INK}; }}
.alakai-start-right button label {{ font-weight: 600; }}
.alakai-start-left button:hover, .alakai-start-right button:hover {{ background: #FFD93B; border-color: {INK}; }}
.alakai-start .alakai-sep {{ min-height: 3px; margin: 6px 12px; border-radius: 3px;
  background-image: repeating-linear-gradient(to right, {INK} 0, {INK} 6px, transparent 6px, transparent 12px); }}
.alakai-start .alakai-allprograms label {{ font-weight: bold; }}
.alakai-start-footer {{ padding: 8px 10px; background: #6C5CE7; border-top: 3px solid {INK}; }}
.alakai-start-footer button {{ background: #FFFFFF; border: 3px solid {INK}; box-shadow: 3px 3px 0 {INK}; border-radius: 12px; padding: 2px 10px; }}
.alakai-start-footer button:hover {{ background: #FFD93B; }}
.alakai-start-footer button label {{ color: {INK}; font-weight: bold; }}

.alakai-xpdialog {{ background: #FFFBEF; border: 3px solid {INK}; border-radius: 16px; }}
.alakai-xpdialog-head {{ border-radius: 13px 13px 0 0; padding: 14px 18px; background: #6C5CE7; border-bottom: 3px solid {INK}; }}
.alakai-xpdialog-head label {{ color: #FFFFFF; font-size: 22px; font-weight: bold; text-shadow: 2px 2px {INK}; }}
.alakai-xpdialog-body {{ padding: 24px 20px; background: #FFFBEF; }}
.alakai-xpdialog-foot {{ padding: 10px 18px; background: #FFF0C2; border-top: 3px solid {INK}; border-radius: 0 0 13px 13px; }}
.alakai-xpdialog-foot button, .alakai-xpdialog-foot button:backdrop {{ background: #FFFFFF; border: 3px solid {INK}; border-radius: 12px; box-shadow: 3px 3px 0 {INK}; color: {INK}; }}
.alakai-xpdialog-foot button:hover {{ background: #FFD93B; }}
.alakai-xpdialog-foot button label {{ color: {INK}; font-weight: bold; }}

.alakai-tile {{ background: #FFFFFF; border: 3px solid {INK}; border-radius: 18px; padding: 14px; box-shadow: 4px 4px 0 {INK}; }}
button.alakai-tile:hover {{ background: #FFF3C4; }}
button.alakai-tile:active {{ box-shadow: none; }}
.alakai-heading, .alakai-heading:backdrop {{ font-size: 24px; font-weight: bold; color: {INK}; }}
.alakai-taskpane {{ background: #FFF0C2; border-right: 3px solid {INK}; padding: 12px; }}
.alakai-taskbox {{ background: #FFFFFF; border: 3px solid {INK}; border-radius: 14px; }}
.alakai-taskbox-head {{ padding: 8px 12px; background: #FFD93B; border-radius: 11px 11px 0 0; border-bottom: 3px solid {INK}; }}
.alakai-taskbox-head label {{ color: {INK}; font-weight: bold; }}
.alakai-taskbox button {{ background: transparent; border: none; box-shadow: none; border-radius: 10px; }}
.alakai-taskbox button:hover {{ background: #FFF3C4; }}
"""


def css_neon(t):
    """Future: the glossy template with the theme's dark palette, then flatter,
    squarer shapes and thin electric lines. Every line is a static colour."""
    line = t["taskbar"].get("line", "#22E4FF")
    bg = t["taskbar"]["bg"]
    edge = t["window"]["frame"]
    r = t["radius"]
    return css_friendly(t) + f"""
/* ---------------- Future: flat dark glass, thin electric edges */
* {{ -gtk-outline-radius: {r['button']}px; }}
button, entry, spinbutton:not(.vertical) {{ border-radius: {r['button']}px; }}
button:hover {{ border-color: {edge}; }}
menu, .menu, .context-menu {{ border-radius: {r['button'] + 2}px; border-color: {edge}; }}
menu menuitem, .menu menuitem, menubar > menuitem, placessidebar row {{ border-radius: {r['button']}px; }}
popover, popover.background {{ border-radius: {r['button'] + 2}px; border-color: {edge}; }}
notebook > header tab {{ border-radius: {r['button']}px {r['button']}px 0 0; }}
frame > border {{ border-radius: {r['button']}px; }}
.xfce4-panel.background, #XfcePanelWindow {{
  background-image: linear-gradient(to bottom, {line} 0px, {line} 2px, {bg} 2px, {bg} 100%);
}}
#tasklist-2 button {{ border-radius: {r['button']}px; background-image: none; background-color: #121A33; border: 1px solid #2B3A6B; }}
#tasklist-2 button:hover {{ background-image: none; background-color: #182346; border-color: {edge}; }}
#tasklist-2 button:checked {{ background-image: none; background-color: #182346; border-color: {edge}; box-shadow: inset 0 -2px {edge}; }}
#systray-4 > * {{ border-radius: {r['button']}px 0 0 {r['button']}px; }}
#clock-7 > * {{ border-radius: 0 {r['button']}px {r['button']}px 0; }}
.alakai-start {{ border-color: {edge}; border-radius: {r['menu_top']}px {r['menu_top']}px 0 0; }}
.alakai-start-header {{ border-radius: {r['menu_top'] - 1}px {r['menu_top'] - 1}px 0 0; background-image: none; background-color: {t['menu']['header']}; }}
.alakai-start-footer {{ background-image: none; background-color: {t['menu']['footer']}; border-top: 1px solid {edge}; }}
.alakai-start button {{ border-radius: {r['button']}px; }}
.alakai-start .alakai-sep {{ min-height: 1px; background: #2B3A6B; }}
.alakai-xpdialog {{ border-radius: {r['tile']}px; border: 1px solid {edge}; }}
.alakai-xpdialog-head {{ border-radius: {r['tile'] - 1}px {r['tile'] - 1}px 0 0; background-image: none; background-color: {t['menu']['header']}; border-bottom: 1px solid {edge}; }}
.alakai-xpdialog-foot {{ border-radius: 0 0 {r['tile'] - 1}px {r['tile'] - 1}px; }}
.alakai-xpdialog-body button {{ border-radius: {r['tile']}px; }}
.alakai-tile {{ border-radius: {r['tile']}px; border-color: #2B3A6B; }}
.alakai-taskbox {{ border-radius: {r['tile']}px; border: 1px solid #2B3A6B; }}
progressbar trough, progressbar progress {{ border-radius: 3px; }}
"""


CSS = {"classic": css_classic, "friendly": css_friendly, "cartoon": css_cartoon, "neon": css_neon}


def gtk2rc(t):
    w, m = t["window"], t["menu"]
    return f"""# Alakai XP {t['name']} (minimal GTK2 colours)
gtk-color-scheme = "bg_color:{w['body']}\\nfg_color:{w['text']}\\nbase_color:#FFFFFF\\ntext_color:{w['text']}\\nselected_bg_color:{m['selection']}\\nselected_fg_color:{m['selection_fg']}"
include "/usr/share/themes/Adwaita/gtk-2.0/gtkrc"
"""


# ------------------------------------------------------------------ main
def main():
    themes_dir, out = sys.argv[1], sys.argv[2]
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    logo_dir = os.environ.get("ALAKAI_LOGO_DIR") or os.path.join(root, "assets", "logo")
    for fn in sorted(os.listdir(themes_dir)):
        if not fn.endswith(".toml"):
            continue
        with open(os.path.join(themes_dir, fn), "rb") as fh:
            t = tomllib.load(fh)
        name = "AlakaiXP-" + t["name"]
        for suffix, s in SCALES.items():
            d = os.path.join(out, "usr/share/themes", name + suffix)
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(os.path.join(d, "gtk-3.0"))
            os.makedirs(os.path.join(d, "gtk-2.0"))
            with open(os.path.join(d, "index.theme"), "w") as fh:
                fh.write(f"[Desktop Entry]\nType=X-GNOME-Metatheme\nName={name}{suffix}\n"
                         f"Comment=Alakai XP {t['name']}\n\n[X-GNOME-Metatheme]\n"
                         f"GtkTheme={name}{suffix}\nMetacityTheme={name}{suffix}\n"
                         f"IconTheme=AlakaiXP-{t['name']}\n")
            css = css_common(t) + CSS[t.get("painter", t["id"])](t)
            with open(os.path.join(d, "gtk-3.0", "gtk.css"), "w") as fh:
                fh.write(css)
            # The battery plugin loads its own CSS above theme priority, so its rules
            # go again into a file that alakai-theme imports from the user gtk.css.
            with open(os.path.join(d, "gtk-3.0", "panel-tray.css"), "w") as fh:
                fh.write(tray_rules(css))
            with open(os.path.join(d, "gtk-2.0", "gtkrc"), "w") as fh:
                fh.write(gtk2rc(t))
            write_xfwm4(t, s, os.path.join(d, "xfwm4"))
        td = os.path.join(out, "usr/share/alakai-xp/themes", t["id"])
        os.makedirs(td, exist_ok=True)
        shutil.copy(os.path.join(themes_dir, fn), os.path.join(td, "tokens.toml"))
        logo = os.path.join(logo_dir, t.get("logo", "alakai-logo") + "-64.png")
        for suffix, s in SCALES.items():
            for state in ("normal", "hover", "pressed"):
                nm = "start" + ("" if state == "normal" else "-" + state) + suffix + ".png"
                start_button(t, s, os.path.join(td, nm), state, logo)
        print("theme", t["id"], "->", name)


if __name__ == "__main__":
    main()
