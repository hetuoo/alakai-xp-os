#!/usr/bin/env python3
"""Check text contrast of theme token files (WCAG 2 ratio, needs >= 4.5:1).

    python3 tools/check-contrast.py [theme id ...]      (default: every theme)

For each theme it pairs every text colour with the background it is drawn on:
window text, title bar, taskbar, Start button, Start menu columns, header and
footer, hover and selection, tooltips, headings, coloured buttons, desktop
icon labels (the label pill blended over white, the worst case), the login
card and tiles, and the Turn Off dialog. Exits 1 if any pair is below 4.5.
Disabled text is not checked (WCAG leaves it out).
"""
import importlib.util
import os
import re
import sys
import tomllib

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("make_theme", os.path.join(HERE, "tools", "make-theme.py"))
mt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mt)
MIN = 4.5


def parse(c, over="#FFFFFF"):
    """#RRGGBB or rgba(r,g,b,a) -> (r, g, b) in 0..255, rgba blended over `over`."""
    c = c.strip()
    if c.startswith("#"):
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    m = re.match(r"rgba\(([^)]*)\)", c)
    r, g, b, a = (float(x) for x in m.group(1).split(","))
    o = parse(over)
    return tuple(round(x * a + y * (1 - a)) for x, y in zip((r, g, b), o))


def lum(rgb):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(fg, bg):
    a, b = sorted((lum(fg), lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def blend(c, a, over="#FFFFFF"):
    x, o = parse(c), parse(over)
    return "#%02X%02X%02X" % tuple(round(p * a + q * (1 - a)) for p, q in zip(x, o))


def pairs(t):
    """(what, text colour, background colour) for one theme."""
    pn = t.get("painter", t["id"])
    w, m, tb, st, ic, L = t["window"], t["menu"], t["taskbar"], t["start"], t["icons"], t["login"]
    out = [("window text on window", w["text"], w["body"]),
           ("window text on text boxes", w["text"], w.get("base", "#FFFFFF")),
           ("selected text", m["selection_fg"], m["selection"]),
           ("Start button label", st["fg"], st["bg"])]
    if st.get("bg2"):
        out.append(("Start button label (other end)", st["fg"], st["bg2"]))
    if pn in ("friendly", "neon"):
        P = mt.palette(t)
        title = P["frame_bot"] if pn == "friendly" else t["titlebar"]["bg"]
        out += [("title bar text", t["titlebar"]["fg"], title),
                ("taskbar text", P["on_bar"], tb["bg"] if pn == "neon" else P["bar4"]),
                ("Start menu left column", P["text"], P["surface"]),
                ("Start menu right column", P["menu_right_fg"], P["menu_right"]),
                ("Start menu header", P["on_bar"], P["head2"]),
                ("Start menu footer", P["on_bar"], P["foot1"]),
                ("menu and Start menu hover", P["hover_fg"], P["hover"]),
                ("buttons", P["text"], P["surface"]),
                ("buttons (bottom)", P["text"], P["btn_bot"]),
                ("menu bar and toolbars", P["text"], P["pane"]),
                ("tooltips", P["tooltip_fg"], P["tooltip_bg"]),
                ("headings", P["heading"], w["body"]),
                ("Control Panel task pane headings", P["heading"], P["surface"]),
                ("OK buttons", P["on_accent"], P["go"]),
                ("Turn Off dialog title", P["on_bar"], P["head2"]),
                ("Turn Off dialog choices", P["text"], P["dialog_body"])]
    else:
        out += [("title bar text", t["titlebar"]["fg"], t["titlebar"]["bg"]),
                ("taskbar text", tb["fg"], tb["bg"])]
    if ic.get("label") == "pill":
        out.append(("desktop icon labels (pill over white)", ic.get("label_fg", "#FFFFFF"),
                    blend(ic["label_bg"], ic.get("label_bg_alpha", 0.55))))
    if L.get("style") == "card":
        out += [("login card", L["fg"], L["card_bg"]),
                ("login name tiles", L["fg"], L["tile_bg"]),
                ("login selected tile", L["fg"], L["tile_selected"]),
                ("login Turn off button", L.get("off_fg", "#FFFFFF"), L.get("off_bg", "#0B1020"))]
    return out


def main():
    d = os.path.join(HERE, "themes")
    themes = {}
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".toml"):
            with open(os.path.join(d, fn), "rb") as fh:
                t = tomllib.load(fh)
            themes[t["id"]] = t
    ids = sys.argv[1:] or sorted(themes, key=lambda i: themes[i].get("order", 99))
    bad = 0
    for tid in ids:
        t = themes[tid]
        print(f"{t['name']} (body text {t['font']['size']} px)")
        for what, fg, bg in pairs(t):
            r = ratio(parse(fg, bg if bg.startswith("#") else "#FFFFFF"), parse(bg))
            ok = r >= MIN
            bad += not ok
            print(f"  {'ok  ' if ok else 'LOW '} {r:5.2f}  {what}: {fg} on {bg}")
        if t["font"]["size"] < 14:
            print("  note: body text is under 14 px")
    print("all pairs pass" if not bad else f"{bad} pair(s) below {MIN}:1")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
