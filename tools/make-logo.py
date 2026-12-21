#!/usr/bin/env python3
"""Alakai XP logo: four wavy panes shaped like an A, in a 100x100 box.

Points come from the design spec. Every edge is split into 6 steps and each
point is moved down by 3.4 * sin(x / 100 * 2 * pi). The right panes mirror the
left ones (x -> 100 - x). The cartoon variant adds a 3 unit #1E1E2E outline.

Writes assets/logo/alakai-logo.svg, alakai-logo-cartoon.svg and PNGs at the
sizes the system needs (16..256, plus boot 180, login 64, Start 18).

    python3 tools/make-logo.py [outdir]
"""
import math
import os
import sys

import cairo

TOP_LEFT = [(42, 6), (48.5, 6), (48.5, 34.8), (41.875, 56), (48.5, 56),
            (48.5, 60.5), (20.94, 60.5)]
BOTTOM_LEFT = [(19.8, 63.5), (48.5, 63.5), (48.5, 68), (38.125, 68), (30, 94), (8, 94)]
PANES = [  # (points, colour)
    (TOP_LEFT, "#F25C3B"),
    (BOTTOM_LEFT, "#2B8CEB"),
    ([(100 - x, y) for x, y in TOP_LEFT], "#43B649"),
    ([(100 - x, y) for x, y in BOTTOM_LEFT], "#FFC20E"),
]
OUTLINE = "#1E1E2E"
STEPS = 6
AMP = 3.4


def wave(points):
    """Split each closed-polygon edge into STEPS pieces and apply the wave."""
    out = []
    n = len(points)
    for i in range(n):
        (x0, y0), (x1, y1) = points[i], points[(i + 1) % n]
        for s in range(STEPS):
            t = s / STEPS
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t
            out.append((x, y + AMP * math.sin(x / 100 * 2 * math.pi)))
    return out


SHAPES = [(wave(p), c) for p, c in PANES]


def svg(cartoon):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" '
             'width="100" height="100">']
    for pts, col in SHAPES:
        d = "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts) + " Z"
        stroke = (f' stroke="{OUTLINE}" stroke-width="3" stroke-linejoin="round"'
                  if cartoon else "")
        parts.append(f'  <path d="{d}" fill="{col}"{stroke}/>')
    parts.append("</svg>\n")
    return "\n".join(parts)


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def png(path, size, cartoon):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surf)
    # cartoon outline would be clipped at the box edge: shrink slightly
    pad = 1.5 if cartoon else 0
    s = size / (100 + 2 * pad)
    cr.scale(s, s)
    cr.translate(pad, pad)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    for pts, col in SHAPES:
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        cr.close_path()
        cr.set_source_rgb(*hexrgb(col))
        if cartoon:
            cr.fill_preserve()
            cr.set_source_rgb(*hexrgb(OUTLINE))
            cr.set_line_width(3)
            cr.stroke()
        else:
            cr.fill()
    surf.write_to_png(path)


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(root, "assets", "logo")
    os.makedirs(out, exist_ok=True)
    for cartoon, name in ((False, "alakai-logo"), (True, "alakai-logo-cartoon")):
        with open(os.path.join(out, name + ".svg"), "w") as f:
            f.write(svg(cartoon))
        for size in (16, 18, 22, 24, 32, 48, 64, 128, 180, 256):
            png(os.path.join(out, f"{name}-{size}.png"), size, cartoon)
    print("logo written to", out)


if __name__ == "__main__":
    main()
