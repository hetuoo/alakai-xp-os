#!/usr/bin/env python3
"""Alakai XP desktop: wallpaper + icons in a left column, Trash bottom right.

One window per monitor (icons on the primary one). Double-click opens.
Reads the current theme's tokens for icon size and label style; `alakai-desktop
--reload` (or SIGHUP) re-reads them after a theme change.
"""
import os
import signal
import sys

for p in (os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"), "/usr/lib/alakai-xp"):
    if os.path.isdir(p):
        sys.path.insert(0, p)

import alakai_ui as ui  # noqa: E402
from alakai_ui import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402
from gi.repository import Gio, Pango, PangoCairo  # noqa: E402

HOME = os.path.expanduser("~")
DESK = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.join(HOME, "Desktop")
TRASH = os.path.join(GLib.get_user_data_dir(), "Trash", "files")
PIDFILE = os.path.join(ui.RUNTIME, "alakai-desktop.pid")

FIXED = [
    ("This Laptop", "alakai-this-laptop", "alakai-control-panel laptop"),
    ("My Files", "alakai-my-files", f"thunar {HOME}"),
    ("Web", "alakai-web", "firefox"),
    ("Games", "alakai-games", "alakai-games"),
    ("Paint", "alakai-paint", "drawing"),
    ("Music", "alakai-music", "parole"),
    ("Helper", "alakai-helper", "alakai-helper"),
]


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


class Icon:
    def __init__(self, label, icon, cmd):
        self.label, self.icon, self.cmd = label, icon, cmd
        self.rect = (0, 0, 0, 0)


class Desktop(Gtk.Window):
    def __init__(self, monitor, primary):
        super().__init__()
        self.monitor, self.primary = monitor, primary
        self.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_below(True)
        self.set_accept_focus(True)
        self.area = Gtk.DrawingArea()
        self.area.set_can_focus(True)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.area.connect("draw", self.draw)
        self.area.connect("size-allocate", lambda *_a: self.area.queue_draw())
        self.area.connect("button-press-event", self.click)
        self.add(self.area)
        self.selected = None
        self.icons = []
        self.wall = None
        self.reload()
        self.watch_trash()

    def reload(self):
        self.t = ui.tokens()
        self.s = ui.scale()
        geo = self.monitor.get_geometry()
        self.geo = geo
        self.move(geo.x, geo.y)
        self.set_default_size(geo.width, geo.height)
        self.resize(geo.width, geo.height)
        wp = os.path.join(ui.SHARE, "wallpapers", self.t["wallpaper"]["file"])
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(wp)
            # fill the screen, keep the aspect ratio
            sc = max(geo.width / pb.get_width(), geo.height / pb.get_height())
            w, h = round(pb.get_width() * sc), round(pb.get_height() * sc)
            self.wall = pb.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
        except GLib.Error:
            self.wall = None
        self.icons = []
        if self.primary:
            self.icons = [Icon(*f) for f in FIXED]
            self.icons += self.user_launchers()
            self.trash = Icon("Trash", "user-trash", "thunar trash:///")
        else:
            self.trash = None
        self.isz = ui.px(self.t["icons"]["size"], self.s)
        self.pix = {}
        self.queue_draw()

    def user_launchers(self):
        out = []
        try:
            names = sorted(os.listdir(DESK))
        except OSError:
            return out
        for n in names:
            if not n.endswith(".desktop"):
                continue
            try:
                kf = GLib.KeyFile()
                kf.load_from_file(os.path.join(DESK, n), GLib.KeyFileFlags.NONE)
                name = kf.get_locale_string("Desktop Entry", "Name", None)
                ic = kf.get_string("Desktop Entry", "Icon")
                ex = kf.get_string("Desktop Entry", "Exec")
            except GLib.Error:
                continue
            ex = " ".join(w for w in ex.split() if not w.startswith("%"))
            out.append(Icon(name, ic, ex))
        return out

    def watch_trash(self):
        os.makedirs(TRASH, exist_ok=True)
        self._mon = Gio.File.new_for_path(TRASH).monitor_directory(Gio.FileMonitorFlags.NONE, None)
        self._mon.connect("changed", lambda *a: self.queue_draw())
        self._dmon = Gio.File.new_for_path(DESK).monitor_directory(Gio.FileMonitorFlags.NONE, None) if os.path.isdir(DESK) else None
        if self._dmon:
            self._dmon.connect("changed", lambda *a: GLib.timeout_add(300, lambda: (self.reload(), False)[1]))

    def trash_icon(self):
        try:
            return "user-trash-full" if os.listdir(TRASH) else "user-trash"
        except OSError:
            return "user-trash"

    def pixbuf(self, name):
        if name not in self.pix:
            self.pix[name] = ui.icon([name, "application-x-executable"], self.isz)
        return self.pix[name]

    # ---------------------------------------------------------------- drawing
    def draw(self, widget, cr):
        # lay out from the size the window really has: the monitor size read at start-up can be stale
        # (the screen resolution or scale changes after login), and Trash must sit in the bottom right
        geo = Gdk.Rectangle()
        geo.width, geo.height = widget.get_allocated_width(), widget.get_allocated_height()
        if geo.width < 2 or geo.height < 2:
            geo = self.geo
        if self.wall:
            Gdk.cairo_set_source_pixbuf(cr, self.wall, (geo.width - self.wall.get_width()) / 2,
                                        (geo.height - self.wall.get_height()) / 2)
        else:
            cr.set_source_rgb(*rgb(self.t["login"]["bg"]))
        cr.paint()
        if not self.primary:
            return
        s, t = self.s, self.t
        cell_w = max(self.isz + ui.px(40, s), ui.px(96, s))
        cell_h = self.isz + ui.px(52, s)
        taskbar = ui.px(t["taskbar"]["height"], s)
        margin = ui.px(10, s)
        rows = max(1, (geo.height - taskbar - 2 * margin) // cell_h)
        x, y = margin, margin
        for i, ic in enumerate(self.icons):
            col, row = divmod(i, rows)
            self.paint_icon(cr, ic, margin + col * cell_w, margin + row * cell_h, cell_w, cell_h)
        if self.trash:
            self.trash.icon = self.trash_icon()
            self.paint_icon(cr, self.trash, geo.width - margin - cell_w,
                            geo.height - taskbar - margin - cell_h, cell_w, cell_h)

    def paint_icon(self, cr, ic, x, y, w, h):
        s, t = self.s, self.t
        ic.rect = (x, y, w, h)
        sel = ic is self.selected
        pb = self.pixbuf(ic.icon)
        ix = x + (w - pb.get_width()) / 2
        iy = y + ui.px(4, s)
        select = t["icons"].get("select", "box")        # box: tinted box behind; tint: XP's blue icon tint
        if sel and select == "box":
            cr.save()
            cr.set_source_rgba(*rgb(t["menu"]["selection"]), 0.45)
            rr = ui.px(t["radius"]["button"], s)
            self.round_rect(cr, ix - ui.px(4, s), iy - ui.px(4, s), pb.get_width() + ui.px(8, s),
                            pb.get_height() + ui.px(8, s), rr)
            cr.fill()
            cr.restore()
        Gdk.cairo_set_source_pixbuf(cr, pb, ix, iy)
        cr.paint()
        if sel and select == "tint":                # XP tints the selected icon blue
            cr.save()
            Gdk.cairo_set_source_pixbuf(cr, pb, ix, iy)
            pat = cr.get_source()
            cr.set_source_rgba(*rgb("#316AC5"), 0.5)
            cr.mask(pat)
            cr.restore()
        # label
        layout = PangoCairo.create_layout(cr)
        fd = Pango.FontDescription(t["font"]["family"])
        fd.set_absolute_size(t["font"]["size"] * s * Pango.SCALE)
        weight = t["icons"].get("label_weight", "semibold")
        if weight != "normal":
            fd.set_weight(Pango.Weight.BOLD if weight == "bold" else Pango.Weight.SEMIBOLD)
        layout.set_font_description(fd)
        layout.set_width(int((w - ui.px(6, s)) * Pango.SCALE))
        layout.set_alignment(Pango.Alignment.CENTER)
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        layout.set_text(ic.label, -1)
        _ink, logical = layout.get_pixel_extents()
        tw, th = logical.width, logical.height
        lx = x + ui.px(3, s)
        ly = iy + pb.get_height() + ui.px(5, s)
        style = t["icons"]["label"]
        left = x + (w - tw) / 2
        if style == "pill":                         # Friendly: glass pill
            pad = ui.px(7, s)
            cr.save()
            if sel:
                cr.set_source_rgb(*rgb(t["menu"]["selection"]))
            else:
                cr.set_source_rgba(*rgb(t["icons"]["label_bg"]), t["icons"].get("label_bg_alpha", 0.55))
            self.round_rect(cr, left - pad, ly - ui.px(1, s), tw + 2 * pad, th + ui.px(3, s), (th + ui.px(3, s)) / 2)
            if t["icons"].get("label_edge"):        # Future: a thin cyan edge
                cr.fill_preserve()
                cr.set_source_rgb(*rgb(t["icons"]["label_edge"]))
                cr.set_line_width(max(1, ui.px(1, s)))
                cr.stroke()
            else:
                cr.fill()
            cr.restore()
            fg = t["menu"]["selection_fg"] if sel else t["icons"].get("label_fg", "#FFFFFF")
        elif style == "sticker":                    # Cartoon: white sticker, ink rim, hard shadow
            pad, lw, sh = ui.px(7, s), max(2, ui.px(2.5, s)), ui.px(3, s)
            bx, by, bw, bh = left - pad, ly - ui.px(2, s), tw + 2 * pad, th + ui.px(4, s)
            cr.save()
            cr.set_source_rgb(*rgb("#1E1E2E"))
            self.round_rect(cr, bx + sh, by + sh, bw, bh, ui.px(9, s))
            cr.fill()
            self.round_rect(cr, bx, by, bw, bh, ui.px(9, s))
            cr.set_source_rgb(*rgb("#FFD93B" if sel else "#FFFFFF"))
            cr.fill_preserve()
            cr.set_source_rgb(*rgb("#1E1E2E"))
            cr.set_line_width(lw)
            cr.stroke()
            cr.restore()
            fg = "#1E1E2E"
        else:                                        # Classic: XP's white text with a soft shadow
            if sel:
                cr.save()
                cr.set_source_rgb(*rgb("#316AC5"))
                cr.rectangle(left - ui.px(2, s), ly, tw + ui.px(4, s), th)
                cr.fill()
                cr.restore()
            else:
                for dx, dy, a in ((1, 1, 0.85), (2, 2, 0.35), (1, 2, 0.35), (2, 1, 0.3), (0, 1, 0.2)):
                    cr.set_source_rgba(0, 0, 0, a)
                    cr.move_to(lx + dx, ly + dy)
                    PangoCairo.show_layout(cr, layout)
            fg = "#FFFFFF"
        cr.set_source_rgb(*rgb(fg))
        cr.move_to(lx, ly)
        PangoCairo.show_layout(cr, layout)

    @staticmethod
    def round_rect(cr, x, y, w, h, r):
        import math
        r = min(r, w / 2, h / 2)
        cr.new_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
        cr.close_path()

    # ---------------------------------------------------------------- input
    def hit(self, ex, ey):
        for ic in self.icons + ([self.trash] if self.trash else []):
            x, y, w, h = ic.rect
            if x <= ex < x + w and y <= ey < y + h:
                return ic
        return None

    def click(self, _w, ev):
        ic = self.hit(ev.x, ev.y)
        if ev.button == 1:
            self.selected = ic
            self.queue_draw()
            if ic and ev.type == Gdk.EventType._2BUTTON_PRESS:
                ui.launch(ic.cmd)
                self.selected = None
        elif ev.button == 3:
            self.context_menu(ic, ev)
        return True

    def context_menu(self, ic, ev):
        m = Gtk.Menu()

        def add(label, fn):
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda _i: fn())
            m.append(mi)
        if ic is not None and ic is self.trash:
            add("Open", lambda: ui.launch(ic.cmd))
            add("Empty Trash", lambda: ui.launch(["gio", "trash", "--empty"]))
        elif ic is not None:
            add("Open", lambda: ui.launch(ic.cmd))
        else:
            add("Change theme...", lambda: ui.launch("alakai-control-panel themes"))
            add("Control Panel", lambda: ui.launch("alakai-control-panel"))
            add("Refresh", self.reload)
        m.show_all()
        self._menu = m
        m.popup_at_pointer(ev)


def main():
    disp = Gdk.Display.get_default()
    wins = []

    def build(*_a):
        """One desktop window per monitor; rebuilt when monitors or the screen size change."""
        for w in wins:
            w.destroy()
        wins.clear()
        prim = disp.get_primary_monitor() or disp.get_monitor(0)
        for i in range(disp.get_n_monitors()):
            mon = disp.get_monitor(i)
            w = Desktop(mon, mon == prim)
            w.show_all()
            wins.append(w)
        return False

    pending = []

    def later(*_a):
        # xrandr sends several events in a row; rebuild once they settle
        if not pending:
            pending.append(GLib.timeout_add(400, lambda: (pending.clear(), build())[1]))

    build()
    disp.connect("monitor-added", later)
    disp.connect("monitor-removed", later)
    Gdk.Screen.get_default().connect("size-changed", later)
    Gdk.Screen.get_default().connect("monitors-changed", later)
    with open(PIDFILE, "w") as fh:
        fh.write(str(os.getpid()))

    def reload_all(*_a):
        for w in wins:
            w.reload()
        return GLib.SOURCE_CONTINUE
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGHUP, reload_all)
    Gtk.main()


if __name__ == "__main__":
    main()
