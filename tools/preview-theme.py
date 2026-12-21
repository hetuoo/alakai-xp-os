#!/usr/bin/env python3
"""Preview generated themes without booting: a small desktop per theme (its
wallpaper, desktop icons, a window built from the xfwm4 pieces the way xfwm4
tiles them, the taskbar with Start button and tray). Writes one PNG.

    python3 tools/preview-theme.py <theme-out root> <out.png> [--split DIR]

--split DIR also saves each theme's picture as DIR/<id>/preview.png (Control
Panel > Themes shows those). Uses the 100% pieces so it matches a small screen.
"""
import importlib.util
import math
import os
import sys
import tomllib

import cairo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from artlib import rgb, rrect, vgrad  # noqa: E402

root, outpng = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PW, PH = 640, 400
WX, WY, WW, WH = 150, 40, 400, 250
_spec = importlib.util.spec_from_file_location("make_theme", os.path.join(here, "tools", "make-theme.py"))
make_theme = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_theme)


def taskbar_stops(t):
    """The taskbar's look, per painter (the friendly one from the theme's palette)."""
    pn = t.get("painter", t["id"])
    if pn == "classic":
        return [(0, "#1F2F86"), (0.06, "#3682E5"), (0.12, "#3883E5"), (0.2, "#235BD6"), (0.9, "#245FDC"), (1, "#1941A5")]
    if pn == "cartoon":
        return [(0, "#1E1E2E"), (0.07, "#1E1E2E"), (0.08, "#6C5CE7"), (1, "#6C5CE7")]
    if pn == "neon":
        line = t["taskbar"].get("line", "#22E4FF")
        return [(0, line), (0.03, line), (0.031, t["taskbar"]["bg"]), (1, t["taskbar"]["bg"])]
    P = make_theme.palette(t)
    return [(0, P["bar0"]), (0.05, P["bar1"]), (0.5, P["bar3"]), (0.52, P["bar4"]), (1, P["bar6"])]


def img(p):
    return cairo.ImageSurface.create_from_png(p)


def tile(cr, s, x, y, w, h):
    if w <= 0 or h <= 0:
        return
    pat = cairo.SurfacePattern(s)
    pat.set_extend(cairo.EXTEND_REPEAT)
    m = cairo.Matrix()
    m.translate(-x, -y)
    pat.set_matrix(m)
    cr.save()
    cr.rectangle(x, y, w, h)
    cr.clip()
    cr.set_source(pat)
    cr.paint()
    cr.restore()


def put(cr, s, x, y):
    cr.set_source_surface(s, x, y)
    cr.paint()


def icon(tname, name, size):
    p = os.path.join(root, "usr/share/icons", f"AlakaiXP-{tname}", str(size), name + ".png")
    return img(p) if os.path.exists(p) else None


def text(cr, family, size, s, x, y, color, bold=False):
    cr.select_font_face(family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    cr.set_source_rgb(*rgb(color))
    cr.move_to(x, y)
    cr.show_text(s)


def panel(t):
    tid = t["id"]
    pn = t.get("painter", tid)
    label = t["icons"].get("label", "pill")
    label_fg = t["icons"].get("label_fg", "#FFFFFF")
    bold = t["icons"].get("label_weight", "semibold") != "normal"
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, PW, PH)
    cr = cairo.Context(surf)
    wp = img(os.path.join(here, "assets/wallpapers", t["wallpaper"]["file"]))
    cr.save()
    sc = max(PW / wp.get_width(), PH / wp.get_height())
    cr.scale(sc, sc)
    cr.set_source_surface(wp, 0, 0)
    cr.paint()
    cr.restore()
    fam = t["font"]["family"]
    # desktop icons
    for i, (n, lab) in enumerate((("alakai-this-laptop", "This Laptop"), ("alakai-my-files", "My Files"),
                                  ("alakai-web", "Web"), ("alakai-games", "Games"))):
        ic = icon(t["name"], n, 32)
        y = 12 + i * 66
        if ic:
            put(cr, ic, 26, y)
        cr.select_font_face(fam, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10)
        e = cr.text_extents(lab)
        lx, ly = 42 - e.x_advance / 2, y + 48
        if label == "pill":
            rrect(cr, lx - 5, ly - 10, e.x_advance + 10, 14, 7)
            cr.set_source_rgba(*rgb(t["icons"]["label_bg"]), t["icons"].get("label_bg_alpha", 0.55))
            cr.fill()
            if t["icons"].get("label_edge"):
                rrect(cr, lx - 5, ly - 10, e.x_advance + 10, 14, 7)
                cr.set_source_rgb(*rgb(t["icons"]["label_edge"]))
                cr.set_line_width(1)
                cr.stroke()
        elif label == "sticker":
            rrect(cr, lx - 5, ly - 10, e.x_advance + 10, 14, 5)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            cr.set_source_rgb(*rgb("#1E1E2E"))
            cr.set_line_width(1.5)
            cr.stroke()
        else:
            text(cr, fam, 10, lab, lx + 1, ly + 1, "#000000")
        text(cr, fam, 10, lab, lx, ly, label_fg, bold)
    # window from the xfwm4 pieces
    d = os.path.join(root, "usr/share/themes", f"AlakaiXP-{t['name']}-100", "xfwm4")

    def a(n):
        return img(os.path.join(d, n + "-active.png"))
    tl, tr, l, r = a("top-left"), a("top-right"), a("left"), a("right")
    bl, b, br, t3 = a("bottom-left"), a("bottom"), a("bottom-right"), a("title-3")
    sh = tr.get_width() - tl.get_width()        # cartoon: the shadow column
    T = tl.get_height()
    x0, y0 = WX, WY
    put(cr, tl, x0, y0)
    tile(cr, t3, x0 + tl.get_width(), y0, WW - tl.get_width() - tl.get_width(), T)
    put(cr, tr, x0 + WW - tl.get_width(), y0)
    bh = b.get_height()
    tile(cr, l, x0, y0 + T, l.get_width(), WH - T - (bh - sh))
    tile(cr, r, x0 + WW - l.get_width(), y0 + T, r.get_width(), WH - T - (bh - sh))
    body = t["window"]["body"]
    cr.set_source_rgb(*rgb(body))
    cr.rectangle(x0 + l.get_width(), y0 + T, WW - 2 * l.get_width(), WH - T - (bh - sh))
    cr.fill()
    put(cr, bl, x0, y0 + WH - (bh - sh))
    tile(cr, b, x0 + bl.get_width(), y0 + WH - (bh - sh), WW - 2 * bl.get_width(), bh)
    put(cr, br, x0 + WW - bl.get_width(), y0 + WH - (bh - sh))
    bx = x0 + WW - tl.get_width() + 2
    for kind in ("close", "maximize", "hide"):
        s = a(kind)
        bx -= s.get_width()
        put(cr, s, bx, y0)
    ic = icon(t["name"], "alakai-my-files", 16)
    if ic:
        put(cr, ic, x0 + 8, y0 + (T - 16) / 2)
    tf = t["font"].get("title_family", fam)
    text(cr, tf, t["font"].get("title_size", 13), "My Files", x0 + 30, y0 + T * 0.66,
         t["titlebar"]["fg"], True)
    # a few folders inside the window
    for i, (n, lab) in enumerate((("folder-pictures", "Pictures"), ("alakai-music", "Music"),
                                  ("folder-download", "Downloads"), ("folder", "Homework"))):
        ic = icon(t["name"], n, 32)
        fx = x0 + 30 + i * 90
        if ic:
            put(cr, ic, fx + 12, y0 + T + 24)
        text(cr, fam, 10, lab, fx + 4, y0 + T + 72, t["window"]["text"])
    # taskbar
    th = t["taskbar"]["height"]
    ty = PH - th
    cr.set_source(vgrad(ty, PH, taskbar_stops(t)))
    cr.rectangle(0, ty, PW, th)
    cr.fill()
    if pn == "classic":    # tray block
        cr.set_source(vgrad(ty, PH, [(0, "#0C59B9"), (0.1, "#18B5F2"), (0.2, "#1290E8"), (1, "#095BC9")]))
        cr.rectangle(PW - 90, ty, 90, th)
        cr.fill()
    elif pn in ("friendly", "neon"):
        rrect(cr, PW - 96, ty + 6, 90, th - 12, (th - 12) / 2 if pn == "friendly" else 4)
        cr.set_source_rgba(0, 0.12, 0.35, 0.25)
        cr.fill()
        if pn == "neon":
            rrect(cr, PW - 96, ty + 6, 90, th - 12, 4)
            cr.set_source_rgb(*rgb(t["taskbar"].get("line", "#22E4FF")))
            cr.set_line_width(1)
            cr.stroke()
    else:
        rrect(cr, PW - 100, ty + 9, 92, th - 18, (th - 18) / 2)
        cr.set_source_rgb(1, 1, 1)
        cr.fill_preserve()
        cr.set_source_rgb(*rgb("#1E1E2E"))
        cr.set_line_width(2.5)
        cr.stroke()
    text(cr, fam, 11, "3:45 PM", PW - 58, ty + th / 2 + 4, "#1E1E2E" if pn == "cartoon" else t["taskbar"]["fg"], pn != "classic")
    sb = img(os.path.join(root, "usr/share/alakai-xp/themes", tid, "start-100.png"))
    put(cr, sb, 0, ty + (th - sb.get_height()) // 2)
    return surf


tdir = os.path.join(root, "usr/share/alakai-xp/themes")
order = [tid for _o, tid in sorted((tomllib.load(open(os.path.join(tdir, x, "tokens.toml"), "rb")).get("order", 99), x)
                                   for x in os.listdir(tdir) if os.path.isfile(os.path.join(tdir, x, "tokens.toml")))]
out = cairo.ImageSurface(cairo.FORMAT_RGB24, PW * len(order), PH)
cr = cairo.Context(out)
for i, tid in enumerate(order):
    t = tomllib.load(open(os.path.join(root, "usr/share/alakai-xp/themes", tid, "tokens.toml"), "rb"))
    p = panel(t)
    cr.set_source_surface(p, i * PW, 0)
    cr.paint()
    if "--split" in sys.argv:
        sd = sys.argv[sys.argv.index("--split") + 1]
        os.makedirs(os.path.join(sd, tid), exist_ok=True)
        p.write_to_png(os.path.join(sd, tid, "preview.png"))
out.write_to_png(outpng)
print(outpng)
_ = math
