#!/usr/bin/env python3
"""Alakai XP shell: the two-column Start menu, All programs, Turn off and Log off.

Stays resident (started by alakai-session) so the Start menu opens instantly.
Other programs talk to it through a FIFO; /usr/local/bin/alakai does that:

    alakai start      toggle the Start menu (taskbar Start button, Super key)
    alakai turnoff    the Turn off computer dialog
    alakai logoff     the Log off dialog
    alakai reload     re-read the theme (after Control Panel > Themes)
"""
import math
import os
import sys

import cairo

for p in (os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"), "/usr/lib/alakai-xp"):
    if os.path.isdir(p):
        sys.path.insert(0, p)

import alakai_ui as ui  # noqa: E402
from alakai_ui import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402
from gi.repository import Gio  # noqa: E402

try:  # GLib >= 2.86 moved DesktopAppInfo to GioUnix
    ui.gi.require_version("GioUnix", "2.0")
    from gi.repository import GioUnix
    DesktopAppInfo = GioUnix.DesktopAppInfo
except (ValueError, ImportError):
    DesktopAppInfo = Gio.DesktopAppInfo

FIFO = os.path.join(ui.RUNTIME, "alakai-shell.fifo")
PIDFILE = os.path.join(ui.RUNTIME, "alakai-shell.pid")
HOME = os.path.expanduser("~")

# Left column: (label, subtitle, icon, command); the first two are the big pinned ones
PINNED = [
    ("Web", "Visit websites", "alakai-web", "firefox"),
    ("My Files", "Your pictures, music and work", "alakai-my-files", f"thunar {HOME}"),
    None,
    ("Games", None, "alakai-games", "alakai-games"),
    ("Paint", None, "alakai-paint", "drawing"),
    ("Music", None, "alakai-music", "parole"),
    ("Helper", None, "alakai-helper", "alakai-helper"),
]
# Right column: (label, icon, command, bold)
PLACES = [
    ("My Files", "alakai-my-files", f"thunar {HOME}", True),
    ("My Pictures", "folder-pictures", f"thunar {HOME}/Pictures", True),
    ("My Music", "alakai-music", f"thunar {HOME}/Music", True),
    ("Downloads", "folder-download", f"thunar {HOME}/Downloads", True),
    ("This Laptop", "alakai-this-laptop", "alakai-control-panel laptop", True),
    None,
    ("Control Panel", "alakai-control-panel", "alakai-control-panel", False),
    ("Update Alakai XP", "alakai-xp-update", "alakai-xp-update", False),
    ("Wi-Fi", "alakai-wifi", "alakai-control-panel wifi", False),
    ("Themes", "alakai-themes", "alakai-control-panel themes", False),
    ("Game mode", "alakai-game-mode", "alakai-games --game-mode", False),
    None,
    ("Help and Helper", "alakai-helper", "alakai-helper", False),
]
CATEGORIES = [
    ("Games", "alakai-games", ("Game",)),
    ("Web and chat", "alakai-web", ("Network", "WebBrowser", "Email", "Chat")),
    ("Art and music", "alakai-paint", ("Graphics", "AudioVideo", "Audio", "Video")),
    ("Office", "text-x-generic", ("Office", "TextEditor", "Education")),
    ("Tools", "alakai-terminal", ("Utility", "Development", "System", "Settings")),
]
HIDE = {"xfce4-session-logout", "xfce-settings-manager", "lightdm-gtk-greeter-settings",
        "calamares", "nm-applet", "blueman-adapters", "xfce4-about", "avahi-discover",
        "alakai-fortnite"}


def shape_top(win, r):
    """Round the window's top corners with the X SHAPE extension (no compositor needed)."""
    w, h = win.get_size()
    rects = []
    for y in range(r):
        dy = r - y - 0.5
        inset = int(math.ceil(r - math.sqrt(max(0, r * r - dy * dy))))
        rects.append(cairo.RectangleInt(inset, y, max(1, w - 2 * inset), 1))
    rects.append(cairo.RectangleInt(0, r, w, max(1, h - r)))
    win.shape_combine_region(cairo.Region(rects))


def shape_round(win, r):
    """Round all four corners (X SHAPE)."""
    w, h = win.get_size()
    rects = []
    for y in range(r):
        dy = r - y - 0.5
        inset = int(math.ceil(r - math.sqrt(max(0, r * r - dy * dy))))
        rects.append(cairo.RectangleInt(inset, y, max(1, w - 2 * inset), 1))
        rects.append(cairo.RectangleInt(inset, h - 1 - y, max(1, w - 2 * inset), 1))
    rects.append(cairo.RectangleInt(0, r, w, max(1, h - 2 * r)))
    win.shape_combine_region(cairo.Region(rects))


def user_picture(size):
    face = os.path.expanduser("~/.face")
    if os.path.exists(face):
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(face, size, size, False)
            return Gtk.Image.new_from_pixbuf(pb)
        except GLib.Error:
            pass
    return ui.image("alakai-users", size)


def sep():
    b = Gtk.Box()
    b.get_style_context().add_class("alakai-sep")
    return b


class StartMenu(Gtk.Window):
    def __init__(self, shell):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.shell = shell
        self.set_decorated(False)
        self.set_type_hint(Gdk.WindowTypeHint.POPUP_MENU)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_resizable(False)
        self.connect("focus-out-event", lambda *a: self.hide_soon())
        self.connect("key-press-event", self.on_key)
        self.connect("button-press-event", self.on_outside)
        self.connect("hide", lambda *_a: (self.ungrab(), setattr(self, "_anchor", None)))
        self.connect("size-allocate", self.on_size)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self._seat = None
        self._anchor = None     # (left x, bottom y): the menu's bottom-left corner
        self._placed = None     # the top-left we last asked for
        self.build()

    def on_size(self, *_a):
        self.reshape()
        # the real height can arrive after the window is shown: keep the bottom
        # edge on the taskbar by moving the top, never by letting it drift
        if self._anchor and self.get_visible():
            self.place(*self.get_size())

    def reshape(self):
        if self.get_realized():
            shape_top(self, int(self.t["radius"]["menu_top"]))

    @staticmethod
    def taskbar_top(t, s):
        """Where the taskbar starts: the bottom of the monitor's work area (the
        screen minus the xfce4-panel strut), so it is the panel's real height.
        Only when no panel has reserved space yet, fall back to the tokens."""
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        geo, wa = mon.get_geometry(), mon.get_workarea()
        if (wa.x, wa.y, wa.width, wa.height) != (geo.x, geo.y, geo.width, geo.height):
            return geo.x, wa.y + wa.height
        return geo.x, geo.y + geo.height - ui.px(t["taskbar"]["height"], s)

    def place(self, w, h):
        x, bottom = self._anchor
        pos = (x, bottom - h)
        if pos != self._placed:
            self._placed = pos
            self.move(*pos)

    def build(self):
        for c in self.get_children():
            self.remove(c)
        t = ui.tokens()
        s = ui.scale()
        self.t, self.s = t, s
        m = t.get("startmenu", {})        # sizes in px at 100%; defaults = the big themes
        big = ui.px(m.get("icon_big", 40), s)
        small = ui.px(m.get("icon_small", 28), s)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("alakai-start")
        self.add(box)
        # header: picture + name
        head = Gtk.Box(spacing=ui.px(10, s))
        head.get_style_context().add_class("alakai-start-header")
        pic = Gtk.Box()
        pic.get_style_context().add_class("alakai-start-picture")
        pic.add(user_picture(ui.px(m.get("picture", 52), s)))
        pic.set_valign(Gtk.Align.CENTER)
        head.pack_start(pic, False, False, 0)
        head.pack_start(Gtk.Label(label=ui.full_name(), xalign=0), True, True, 0)
        box.pack_start(head, False, False, 0)
        rule = Gtk.Box()
        rule.get_style_context().add_class("alakai-start-rule")
        box.pack_start(rule, False, False, 0)
        body = Gtk.Box()
        box.pack_start(body, True, True, 0)
        # left: pinned programs + All programs
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(1, s))
        left.get_style_context().add_class("alakai-start-left")
        left.set_size_request(ui.px(m.get("left", 250), s), -1)
        for p in PINNED:
            if p is None:
                left.pack_start(sep(), False, False, 0)
                continue
            label, sub, ic, cmd = p
            left.pack_start(self.item(label, ic, cmd, big, sub, bold=sub is not None), False, False, 0)
        left.pack_start(Gtk.Box(), True, True, ui.px(16, s))
        left.pack_start(sep(), False, False, 0)
        allp = Gtk.Button()
        allp.get_style_context().add_class("alakai-allprograms")
        hb = Gtk.Box(spacing=ui.px(8, s))
        hb.set_halign(Gtk.Align.CENTER)
        hb.pack_start(Gtk.Label(label="All Programs"), False, False, 0)
        hb.pack_start(ui.image("alakai-all-programs", ui.px(m.get("allprograms_icon", 24), s)), False, False, 0)
        allp.add(hb)
        allp.connect("clicked", self.all_programs)
        left.pack_start(allp, False, False, ui.px(2, s))
        body.pack_start(left, True, True, 0)
        # right: places + settings
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        right.get_style_context().add_class("alakai-start-right")
        right.set_size_request(ui.px(m.get("right", 210), s), -1)
        for p in PLACES:
            if p is None:
                right.pack_start(sep(), False, False, 0)
                continue
            label, ic, cmd, bold = p
            b = self.item(label, ic, cmd, small)
            if bold:
                b.get_style_context().add_class("alakai-strong")
            right.pack_start(b, False, False, 0)
        body.pack_start(right, False, False, 0)
        # footer: Log off, Turn off
        foot = Gtk.Box(spacing=ui.px(4, s))
        foot.get_style_context().add_class("alakai-start-footer")
        for label, ic, cmd in (("Turn Off Computer", "alakai-turn-off", self.shell.turnoff),
                               ("Log Off", "alakai-log-off", self.shell.logoff)):
            b = Gtk.Button()
            hb = Gtk.Box(spacing=ui.px(6, s))
            hb.pack_start(ui.image(ic, ui.px(m.get("footer_icon", 26), s)), False, False, 0)
            hb.pack_start(Gtk.Label(label=label), False, False, 0)
            b.add(hb)
            b.connect("clicked", lambda _b, f=cmd: (self.hide(), f()))
            foot.pack_end(b, False, False, 0)
        box.pack_start(foot, False, False, 0)
        box.show_all()

    def item(self, label, ic, cmd, size, sub=None, bold=False):
        b = Gtk.Button()
        b.set_relief(Gtk.ReliefStyle.NONE)
        hb = Gtk.Box(spacing=ui.px(8))
        hb.pack_start(ui.image(ic, size), False, False, 0)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        lb = Gtk.Label(xalign=0)
        lb.set_markup(f"<b>{GLib.markup_escape_text(label)}</b>" if bold else GLib.markup_escape_text(label))
        vb.pack_start(lb, False, False, 0)
        if sub:
            sl = Gtk.Label(label=sub, xalign=0)
            sl.get_style_context().add_class("alakai-sub")
            vb.pack_start(sl, False, False, 0)
        vb.set_valign(Gtk.Align.CENTER)
        hb.pack_start(vb, True, True, 0)
        b.add(hb)
        b.connect("clicked", lambda _b: (self.hide(), ui.launch(cmd)))
        return b

    def all_programs(self, button):
        self.ungrab()   # the menu takes its own grab
        menu = Gtk.Menu()
        groups = {c[0]: [] for c in CATEGORIES}
        groups["More"] = []
        for app in Gio.AppInfo.get_all():
            if not app.should_show():
                continue
            aid = (app.get_id() or "").removesuffix(".desktop")
            if aid in HIDE:
                continue
            cats = set((DesktopAppInfo.get_categories(app) or "").split(";")) if isinstance(app, DesktopAppInfo) else set()
            for name, _ic, keys in CATEGORIES:
                if cats & set(keys):
                    groups[name].append(app)
                    break
            else:
                groups["More"].append(app)
        isz = ui.px(24)
        for name, ic, _k in CATEGORIES + [("More", "alakai-all-programs", ())]:
            apps = sorted(groups[name], key=lambda a: a.get_display_name().lower())
            if not apps:
                continue
            mi = Gtk.MenuItem()
            hb = Gtk.Box(spacing=ui.px(8))
            hb.pack_start(ui.image(ic, isz), False, False, 0)
            hb.pack_start(Gtk.Label(label=name, xalign=0), True, True, 0)
            mi.add(hb)
            sub = Gtk.Menu()
            for app in apps:
                ai = Gtk.MenuItem()
                hb2 = Gtk.Box(spacing=ui.px(8))
                gic = app.get_icon()
                img = Gtk.Image.new_from_gicon(gic, Gtk.IconSize.LARGE_TOOLBAR) if gic else ui.image("application-x-executable", isz)
                img.set_pixel_size(isz)
                hb2.pack_start(img, False, False, 0)
                hb2.pack_start(Gtk.Label(label=app.get_display_name(), xalign=0), True, True, 0)
                ai.add(hb2)
                ai.connect("activate", lambda _i, a=app: (self.hide(), a.launch([], None)))
                sub.append(ai)
            mi.set_submenu(sub)
            menu.append(mi)
        menu.show_all()
        menu.connect("deactivate", lambda m: None)
        self._menu = menu
        menu.popup_at_widget(button, Gdk.Gravity.NORTH_EAST, Gdk.Gravity.SOUTH_WEST, None)

    def on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.hide()
            return True
        return False

    def hide_soon(self):
        # a click on "All programs" opens a menu that takes focus; keep the Start menu then
        GLib.timeout_add(120, lambda: (None if (getattr(self, "_menu", None) and self._menu.get_visible()) else self.hide()) and False)
        return False

    def toggle(self):
        if self.get_visible():
            self.hide()
            return
        self.build()
        # measure the new contents before showing (get_size() would still hold
        # the last menu's size), then put it in place while it is still hidden,
        # so it maps right there in one go: bottom-left corner on the taskbar
        _min, nat = self.get_preferred_size()
        self.resize(nat.width, nat.height)
        self._anchor = self.taskbar_top(self.t, self.s)
        self._placed = None
        self.place(nat.width, nat.height)
        self.show()
        self.present()
        GLib.timeout_add(60, self.grab)

    def grab(self):
        """Like a real menu: grab pointer + keyboard, close on a click outside."""
        self.present_with_time(Gtk.get_current_event_time())
        win = self.get_window()
        if win:
            seat = Gdk.Display.get_default().get_default_seat()
            st = seat.grab(win, Gdk.SeatCapabilities.ALL, True, None, None, None)
            self._seat = seat if st == Gdk.GrabStatus.SUCCESS else None
        return False

    def ungrab(self):
        if self._seat:
            self._seat.ungrab()
            self._seat = None

    def on_outside(self, _w, ev):
        if ev.window != self.get_window() and not self.is_ancestor_window(ev.window):
            self.hide()
            return True
        w, h = self.get_size()
        if not (0 <= ev.x < w and 0 <= ev.y < h) and ev.window == self.get_window():
            self.hide()
            return True
        return False

    def is_ancestor_window(self, gw):
        top = self.get_window()
        while gw is not None:
            if gw == top:
                return True
            gw = gw.get_parent()
        return False


class Backdrop(Gtk.Window):
    """The whole screen turned grey behind Turn off / Log off, like XP did."""

    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_keep_above(True)
        root = Gdk.get_default_root_window()
        w, h = root.get_width(), root.get_height()
        pb = Gdk.pixbuf_get_from_window(root, 0, 0, w, h)
        if pb:
            grey = pb.copy()
            pb.saturate_and_pixelate(grey, 0.0, False)
            self.add(Gtk.Image.new_from_pixbuf(grey))
        self.move(0, 0)
        self.set_default_size(w, h)
        self.show_all()


class Dialog(Gtk.Window):
    """Turn off / Log off: XP's box (dark header, three big choices, Cancel)."""

    def __init__(self, title, choices):
        super().__init__(title=title)
        s = ui.scale()
        t = ui.tokens()
        dlg = t.get("dialog", {})
        self.backdrop = Backdrop()
        self.set_decorated(False)
        self.set_transient_for(self.backdrop)
        self.set_position(Gtk.WindowPosition.CENTER_ALWAYS)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.set_modal(True)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.connect("key-press-event", lambda w, e: (self.close_all(), True)[1] if e.keyval == Gdk.KEY_Escape else False)
        self.connect("destroy", lambda *_a: self.backdrop.destroy())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("alakai-xpdialog")
        head = Gtk.Box(spacing=ui.px(12, s))
        head.get_style_context().add_class("alakai-xpdialog-head")
        head.pack_start(Gtk.Label(label=title, xalign=0), True, True, 0)
        head.pack_end(ui.image("alakai-xp", ui.px(32, s)), False, False, 0)
        box.pack_start(head, False, False, 0)
        row = Gtk.Box(spacing=ui.px(28, s), homogeneous=True)
        row.get_style_context().add_class("alakai-xpdialog-body")
        for label, ic, fn in choices:
            b = Gtk.Button()
            b.set_relief(Gtk.ReliefStyle.NONE)
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(6, s))
            vb.pack_start(ui.image(ic, ui.px(dlg.get("icon", 52), s)), False, False, 0)
            vb.pack_start(Gtk.Label(label=label), False, False, 0)
            b.add(vb)
            b.connect("clicked", lambda _b, f=fn: (self.close_all(), f()))
            row.pack_start(b, True, True, 0)
        box.pack_start(row, True, True, 0)
        foot = Gtk.Box()
        foot.get_style_context().add_class("alakai-xpdialog-foot")
        cancel = Gtk.Button(label="Cancel")
        cancel.connect("clicked", lambda _b: self.close_all())
        foot.pack_end(cancel, False, False, 0)
        box.pack_start(foot, False, False, 0)
        self.add(box)
        self.set_size_request(ui.px(dlg.get("width", 420), s), -1)
        if dlg.get("round", True):
            r = ui.px(16, s)
            self.connect("size-allocate", lambda *_a: shape_round(self, r))
        self.show_all()
        cancel.grab_focus()

    def close_all(self):
        self.destroy()


class Shell:
    def __init__(self):
        self.menu = StartMenu(self)

    def turnoff(self):
        Dialog("Turn off computer", [
            ("Stand By", "alakai-stand-by", lambda: ui.launch("systemctl suspend")),
            ("Turn Off", "alakai-turn-off", lambda: ui.launch("systemctl poweroff")),
            ("Restart", "alakai-restart", lambda: ui.launch("systemctl reboot")),
        ])

    def logoff(self):
        Dialog("Log off Alakai XP", [
            ("Switch User", "alakai-users", lambda: ui.launch("dm-tool switch-to-greeter")),
            ("Log Off", "alakai-log-off", lambda: ui.launch("alakai-session --logout")),
        ])

    def command(self, cmd):
        cmd = cmd.strip()
        if cmd == "start":
            self.menu.toggle()
        elif cmd == "turnoff":
            self.turnoff()
        elif cmd == "logoff":
            self.logoff()
        elif cmd == "reload":
            Gtk.IconTheme.get_default().rescan_if_needed()
            self.menu.hide()
            self.menu.build()


def main():
    shell = Shell()
    try:
        os.unlink(FIFO)
    except FileNotFoundError:
        pass
    os.mkfifo(FIFO, 0o600)
    with open(PIDFILE, "w") as fh:
        fh.write(str(os.getpid()))
    fd = os.open(FIFO, os.O_RDWR | os.O_NONBLOCK)   # RDWR: never sees EOF

    def on_fifo(_fd, _cond):
        try:
            data = os.read(fd, 4096).decode(errors="ignore")
        except BlockingIOError:
            return True
        for line in data.splitlines():
            shell.command(line)
        return True

    GLib.io_add_watch(fd, GLib.PRIORITY_DEFAULT, GLib.IO_IN, on_fifo)
    for a in sys.argv[1:]:
        GLib.idle_add(lambda c=a: (shell.command(c), False)[1])
    Gtk.main()


if __name__ == "__main__":
    main()
