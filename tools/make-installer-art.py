#!/usr/bin/env python3
"""Setup (Calamares) branding art for Alakai XP.

    python3 tools/make-installer-art.py <branding dir>
"""
import math
import os
import shutil
import sys

import cairo

out = sys.argv[1]
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(out, exist_ok=True)
shutil.copy(os.path.join(root, "assets/logo/alakai-logo-256.png"), os.path.join(out, "logo.png"))
shutil.copy(os.path.join(root, "assets/logo/alakai-logo-64.png"), os.path.join(out, "icon.png"))


def card(path, w, h, title, lines, icon=None):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    cr = cairo.Context(s)
    wp = cairo.ImageSurface.create_from_png(os.path.join(root, "assets/wallpapers/sunny-meadow.png"))
    sc = max(w / wp.get_width(), h / wp.get_height())
    cr.save()
    cr.scale(sc, sc)
    cr.set_source_surface(wp, 0, 0)
    cr.paint()
    cr.restore()
    # white rounded panel
    x, y, pw, ph, r = w * 0.08, h * 0.14, w * 0.84, h * 0.66, 22
    cr.new_path()
    cr.arc(x + pw - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + pw - r, y + ph - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + ph - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()
    cr.set_source_rgba(1, 1, 1, 0.94)
    cr.fill()
    lg = cairo.ImageSurface.create_from_png(os.path.join(root, "assets/logo/alakai-logo-128.png"))
    cr.set_source_surface(lg, x + 30, y + (ph - 128) / 2)
    cr.paint()
    cr.set_source_rgb(0x24 / 255, 0x32 / 255, 0x4A / 255)
    cr.select_font_face("Nunito", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(34)
    tx = x + 190
    cr.move_to(tx, y + 70)
    cr.show_text(title)
    cr.select_font_face("Nunito", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(21)
    for i, line in enumerate(lines):
        cr.move_to(tx, y + 116 + i * 34)
        cr.show_text(line)
    s.write_to_png(path)


card(os.path.join(out, "welcome.png"), 820, 420, "Welcome to Alakai XP",
     ["A fast, friendly laptop for games,", "drawing, music and the web."])
card(os.path.join(out, "slide1.png"), 820, 420, "Three looks",
     ["Classic (the real XP look), Friendly", "or Cartoon. Change it in Control Panel."])
card(os.path.join(out, "slide2.png"), 820, 420, "Game mode",
     ["Steam and Epic Games are ready.", "Game mode keeps games smooth."])
card(os.path.join(out, "slide3.png"), 820, 420, "Meet the Helper",
     ["After Setup the Helper opens.", "Ask it for Wi-Fi, games and apps."])
print("installer art ->", out)
