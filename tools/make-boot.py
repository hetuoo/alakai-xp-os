#!/usr/bin/env python3
"""Plymouth boot screen art for Alakai XP (same in every theme: it lives in the
initramfs). Writes <out>/usr/share/plymouth/themes/alakai-xp/*.png.

    python3 tools/make-boot.py <out root>
"""
import math
import os
import shutil
import sys

import cairo

out = os.path.join(sys.argv[1], "usr/share/plymouth/themes/alakai-xp")
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(out, exist_ok=True)
shutil.copy(os.path.join(os.environ.get("ALAKAI_LOGO_DIR") or os.path.join(root, "assets/logo"), "alakai-logo-180.png"), os.path.join(out, "logo.png"))


def rr(cr, x, y, w, h, r):
    cr.new_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


# title: "Alakai" in white with a superscript orange "XP", like the classic wordmark
s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 460, 80)
cr = cairo.Context(s)
cr.select_font_face("PT Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
cr.set_font_size(50)
e1 = cr.text_extents("Alakai")
cr.select_font_face("PT Sans", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_BOLD)
cr.set_font_size(30)
e2 = cr.text_extents("XP")
x = (460 - e1.x_advance - 6 - e2.x_advance) / 2
cr.select_font_face("PT Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
cr.set_font_size(50)
cr.move_to(x, 60)
cr.set_source_rgb(1, 1, 1)
cr.show_text("Alakai")
cr.select_font_face("PT Sans", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_BOLD)
cr.set_font_size(30)
cr.move_to(x + e1.x_advance + 6, 36)
g = cairo.LinearGradient(0, 12, 0, 38)
g.add_color_stop_rgb(0, 1.0, 0.62, 0.25)
g.add_color_stop_rgb(1, 0.93, 0.33, 0.05)
cr.set_source(g)
cr.show_text("XP")
s.write_to_png(os.path.join(out, "title.png"))

# progress bar frame (XP-style: rounded outline, blocks move inside)
W, H = 220, 22
s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
cr = cairo.Context(s)
rr(cr, 1, 1, W - 2, H - 2, 6)
cr.set_source_rgb(0.08, 0.08, 0.1)
cr.fill_preserve()
cr.set_source_rgb(0.70, 0.70, 0.70)
cr.set_line_width(2)
cr.stroke()
s.write_to_png(os.path.join(out, "bar.png"))

# one block: glossy blue, three of them slide through the bar
s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 12, 14)
cr = cairo.Context(s)
g = cairo.LinearGradient(0, 0, 0, 14)
g.add_color_stop_rgb(0, 0.55, 0.75, 1.0)
g.add_color_stop_rgb(0.45, 0.22, 0.45, 0.95)
g.add_color_stop_rgb(0.55, 0.10, 0.32, 0.88)
g.add_color_stop_rgb(1, 0.30, 0.55, 1.0)
rr(cr, 0, 0, 12, 14, 2)
cr.set_source(g)
cr.fill()
s.write_to_png(os.path.join(out, "block.png"))
print("boot art ->", out)
