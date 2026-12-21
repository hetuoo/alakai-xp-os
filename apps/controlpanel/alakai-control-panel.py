#!/usr/bin/env python3
"""Alakai XP Control Panel.

    alakai-control-panel [home|themes|wifi|laptop]

Big tiles on the home page; Themes, Wi-Fi and This Laptop are built in, the
rest open the matching settings program.
"""
import os
import shutil
import subprocess
import sys

for p in (os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"), "/usr/lib/alakai-xp"):
    if os.path.isdir(p):
        sys.path.insert(0, p)

import alakai_ui as ui  # noqa: E402
from alakai_ui import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402
from gi.repository import Gio  # noqa: E402

TILES = [
    ("Themes", "Change how Alakai XP looks", "alakai-themes", "page:themes"),
    ("Wi-Fi", "Connect to the internet", "alakai-wifi", "page:wifi"),
    ("This Laptop", "Drives, memory and hardware", "alakai-this-laptop", "page:laptop"),
    ("Sound", "Speakers and microphone", "alakai-sound", "pavucontrol"),
    ("Bluetooth", "Headphones, mice, controllers", "alakai-bluetooth", "blueman-manager"),
    ("Display", "Screen size and brightness", "preferences-desktop-display", "xfce4-display-settings"),
    ("Mouse and touchpad", "Pointer speed, tapping", "alakai-control-panel", "xfce4-mouse-settings"),
    ("Keyboard", "Layout and shortcuts", "alakai-control-panel", "xfce4-keyboard-settings"),
    ("Power", "Battery and sleep", "alakai-turn-off", "xfce4-power-manager-settings"),
    ("Games", "Steam, Epic and Game mode", "alakai-games", "alakai-games"),
    ("Add programs", "Ask the Helper to install apps", "alakai-helper", "alakai-helper"),
    ("Updates", "Get the newest version of everything", "alakai-update", "alakai-update"),
    ("Users and password", "Your name and password", "alakai-users", "alakai-user-settings"),
]


def run(argv, timeout=20):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    except (OSError, subprocess.SubprocessError) as e:
        return 1, "", str(e)


class ControlPanel(Gtk.Window):
    def __init__(self, page):
        super().__init__(title="Control Panel")
        self.s = ui.scale()
        self.set_icon_name("alakai-control-panel")
        self.set_default_size(ui.px(900), ui.px(620))
        self.connect("destroy", Gtk.main_quit)
        outer = Gtk.Box()
        self.add(outer)
        # XP-style task pane on the left: where you are, and related places
        pane = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(12))
        pane.get_style_context().add_class("alakai-taskpane")
        pane.set_size_request(ui.px(200), -1)
        pane.pack_start(self.taskbox("Control Panel", [
            ("Home", "alakai-control-panel", lambda: self.show_page("home")),
            ("Themes", "alakai-themes", lambda: self.show_page("themes")),
            ("Wi-Fi", "alakai-wifi", lambda: self.show_page("wifi")),
            ("This Laptop", "alakai-this-laptop", lambda: self.show_page("laptop")),
        ]), False, False, 0)
        pane.pack_start(self.taskbox("See Also", [
            ("Helper", "alakai-helper", lambda: ui.launch("alakai-helper")),
            ("Games", "alakai-games", lambda: ui.launch("alakai-games")),
            ("Updates", "alakai-update", lambda: ui.launch("alakai-update")),
        ]), False, False, 0)
        outer.pack_start(pane, False, False, 0)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.pack_start(right, True, True, 0)
        self.back = Gtk.Button(label="Back")
        self.back.set_image(ui.image("go-previous", ui.px(20)))
        self.back.set_always_show_image(True)
        self.back.connect("clicked", lambda _b: self.show_page("home"))
        bb = Gtk.Box()
        bb.set_border_width(ui.px(8))
        bb.pack_start(self.back, False, False, 0)
        right.pack_start(bb, False, False, 0)
        self.where = Gtk.Label(xalign=0)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)   # instant
        right.pack_start(self.stack, True, True, 0)
        self.pages = {"home": self.home_page, "themes": self.themes_page,
                      "wifi": self.wifi_page, "laptop": self.laptop_page}
        self.show_all()
        self.show_page(page if page in self.pages else "home")

    # ------------------------------------------------------------ navigation
    def show_page(self, name):
        child = self.stack.get_child_by_name(name)
        if child:
            child.destroy()
        w = self.pages[name]()
        self.stack.add_named(w, name)
        w.show_all()
        self.stack.set_visible_child_name(name)
        self.back.get_parent().set_visible(name != "home")
        title = {"themes": "Themes", "wifi": "Wi-Fi", "laptop": "This Laptop"}.get(name)
        self.where.set_markup("<b>Control Panel</b>" + (f"  ›  {title}" if title else ""))

    def taskbox(self, title, items):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("alakai-taskbox")
        head = Gtk.Box()
        head.get_style_context().add_class("alakai-taskbox-head")
        head.pack_start(Gtk.Label(label=title, xalign=0), True, True, 0)
        box.pack_start(head, False, False, 0)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        inner.set_border_width(ui.px(6))
        for label, ic, fn in items:
            b = Gtk.Button()
            b.set_relief(Gtk.ReliefStyle.NONE)
            hb = Gtk.Box(spacing=ui.px(8))
            hb.pack_start(ui.image(ic, ui.px(20)), False, False, 0)
            hb.pack_start(Gtk.Label(label=label, xalign=0), True, True, 0)
            b.add(hb)
            b.connect("clicked", lambda _b, f=fn: f())
            inner.pack_start(b, False, False, 0)
        box.pack_start(inner, False, False, 0)
        return box

    def scroller(self, child):
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        child.set_border_width(ui.px(18))
        sw.add(child)
        return sw

    def tile(self, title, sub, icon, action, size=48):
        b = Gtk.Button()
        b.get_style_context().add_class("alakai-tile")
        hb = Gtk.Box(spacing=ui.px(12))
        hb.pack_start(ui.image(icon, ui.px(size)), False, False, 0)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        vb.set_valign(Gtk.Align.CENTER)
        t = Gtk.Label(xalign=0)
        t.set_markup(f"<b>{GLib.markup_escape_text(title)}</b>")
        vb.pack_start(t, False, False, 0)
        if sub:
            sl = Gtk.Label(label=sub, xalign=0)
            sl.set_line_wrap(True)
            sl.set_opacity(0.75)
            vb.pack_start(sl, False, False, 0)
        hb.pack_start(vb, True, True, 0)
        b.add(hb)
        b.connect("clicked", lambda _b: self.do(action))
        return b

    def do(self, action):
        if action.startswith("page:"):
            self.show_page(action[5:])
        elif not ui.launch(action):
            self.say(f"Could not open {action.split()[0]}.")

    def say(self, text):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.INFO,
                              buttons=Gtk.ButtonsType.OK, text=text)
        d.run()
        d.destroy()

    # ------------------------------------------------------------ home
    def home_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(14))
        box.pack_start(ui.big_label("Pick a category"), False, False, 0)
        fb = Gtk.FlowBox()
        fb.set_selection_mode(Gtk.SelectionMode.NONE)
        fb.set_homogeneous(True)
        fb.set_max_children_per_line(2)
        fb.set_column_spacing(ui.px(12))
        fb.set_row_spacing(ui.px(12))
        for t in TILES:
            fb.add(self.tile(*t))
        box.pack_start(fb, False, False, 0)
        return self.scroller(box)

    # ------------------------------------------------------------ themes
    def themes_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(14))
        box.pack_start(ui.big_label("Themes"), False, False, 0)
        box.pack_start(Gtk.Label(label="Click a theme to use it. The login screen changes too.", xalign=0), False, False, 0)
        box.pack_start(Gtk.Label(label="Classic is the real XP look. Friendly and Ocean are the easiest to read. Cartoon is the loudest.", xalign=0), False, False, 0)
        # three themes to a row, as many rows as there are themes
        row = Gtk.FlowBox()
        row.set_selection_mode(Gtk.SelectionMode.NONE)
        row.set_homogeneous(True)
        row.set_min_children_per_line(3)
        row.set_max_children_per_line(3)
        row.set_column_spacing(ui.px(16))
        row.set_row_spacing(ui.px(16))
        cur = ui.current_theme()
        for tid in ui.theme_ids():
            t = ui.tokens(tid)
            b = Gtk.Button()
            b.get_style_context().add_class("alakai-tile")
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(8))
            prev = os.path.join(ui.THEMES, tid, "preview.png")
            if os.path.exists(prev):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(prev, ui.px(240), -1, True)
                vb.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
            name = Gtk.Label()
            mark = "  ✓" if tid == cur else ""
            name.set_markup(f"<b>{t['name']}{mark}</b>")
            vb.pack_start(name, False, False, 0)
            desc = Gtk.Label(label=t.get("description", ""))
            desc.set_line_wrap(True)
            desc.set_max_width_chars(28)
            desc.set_justify(Gtk.Justification.CENTER)
            vb.pack_start(desc, False, False, 0)
            b.add(vb)
            b.connect("clicked", lambda _b, i=tid: self.apply_theme(i))
            row.add(b)
        box.pack_start(row, False, False, 0)
        return self.scroller(box)

    def apply_theme(self, tid):
        self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "wait"))

        def done(proc, res):
            try:
                proc.wait_finish(res)
            except GLib.Error:
                pass
            # our own window picks up the new GTK theme through xsettings
            GLib.timeout_add(400, lambda: (self.show_page("themes"), self.get_window().set_cursor(None), False)[2])
        p = Gio.Subprocess.new(["alakai-theme", "apply", tid], Gio.SubprocessFlags.NONE)
        p.wait_async(None, done)

    # ------------------------------------------------------------ Wi-Fi
    def wifi_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(12))
        top = Gtk.Box(spacing=ui.px(10))
        top.pack_start(ui.big_label("Wi-Fi"), True, True, 0)
        self.wifi_switch = Gtk.Switch()
        rc, out, _ = run(["nmcli", "radio", "wifi"])
        self.wifi_switch.set_active(out.strip() == "enabled")
        self.wifi_switch.connect("notify::active", self.toggle_wifi)
        top.pack_start(Gtk.Label(label="Wi-Fi on"), False, False, 0)
        top.pack_start(self.wifi_switch, False, False, 0)
        refresh = Gtk.Button(label="Look again")
        refresh.connect("clicked", lambda _b: self.scan())
        top.pack_start(refresh, False, False, 0)
        box.pack_start(top, False, False, 0)
        self.wifi_status = Gtk.Label(xalign=0)
        box.pack_start(self.wifi_status, False, False, 0)
        self.wifi_list = Gtk.ListBox()
        self.wifi_list.set_selection_mode(Gtk.SelectionMode.NONE)
        box.pack_start(self.wifi_list, False, False, 0)
        more = Gtk.Button(label="More network settings")
        more.connect("clicked", lambda _b: ui.launch("nm-connection-editor"))
        mb = Gtk.Box()
        mb.pack_end(more, False, False, 0)
        box.pack_start(mb, False, False, 0)
        GLib.idle_add(self.scan)
        return self.scroller(box)

    def toggle_wifi(self, sw, _p):
        run(["nmcli", "radio", "wifi", "on" if sw.get_active() else "off"])
        GLib.timeout_add(1500, self.scan)

    def scan(self):
        self.wifi_status.set_text("Looking for Wi-Fi networks...")
        argv = ["nmcli", "-t", "-e", "yes", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "yes"]
        p = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)
        p.communicate_utf8_async(None, None, self.scanned)
        return False

    def scanned(self, proc, res):
        try:
            _ok, out, _err = proc.communicate_utf8_finish(res)
        except GLib.Error:
            out = ""
        for c in self.wifi_list.get_children():
            c.destroy()
        seen = {}
        for line in (out or "").splitlines():
            parts = []
            cur, esc = "", False
            for ch in line:   # nmcli -e yes escapes ':' as '\:'
                if esc:
                    cur += ch
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == ":":
                    parts.append(cur)
                    cur = ""
                else:
                    cur += ch
            parts.append(cur)
            if len(parts) < 4 or not parts[1]:
                continue
            inuse, ssid, sig, sec = parts[0] == "*", parts[1], int(parts[2] or 0), parts[3]
            if ssid not in seen or sig > seen[ssid][1]:
                seen[ssid] = (inuse or seen.get(ssid, (False,))[0], sig, sec)
        nets = sorted(seen.items(), key=lambda kv: (not kv[1][0], -kv[1][1]))
        if not nets:
            self.wifi_status.set_text("No Wi-Fi networks found. Is Wi-Fi on?")
        else:
            conn = [n for n, v in nets if v[0]]
            self.wifi_status.set_text(f"Connected to {conn[0]}." if conn else "Pick a network to connect.")
        for ssid, (inuse, sig, sec) in nets:
            row = Gtk.Box(spacing=ui.px(10))
            row.set_border_width(ui.px(6))
            row.pack_start(ui.image("alakai-wifi", ui.px(32)), False, False, 0)
            lb = Gtk.Label(xalign=0)
            bars = "▂▄▆█"[: max(1, min(4, sig // 25 + 1))]
            lock = " 🔒" if sec and sec != "--" else ""
            lb.set_markup(f"<b>{GLib.markup_escape_text(ssid)}</b>{lock}   <span alpha='70%'>{bars}</span>")
            row.pack_start(lb, True, True, 0)
            if inuse:
                b = Gtk.Button(label="Disconnect")
                b.connect("clicked", lambda _b, n=ssid: (run(["nmcli", "con", "down", "id", n]), self.scan()))
            else:
                b = Gtk.Button(label="Connect")
                b.get_style_context().add_class("suggested-action")
                b.connect("clicked", lambda _b, n=ssid, s=sec: self.connect_wifi(n, s))
            row.pack_start(b, False, False, 0)
            self.wifi_list.add(row)
        self.wifi_list.show_all()

    def connect_wifi(self, ssid, sec):
        pw = None
        known = run(["nmcli", "-t", "-f", "NAME", "con", "show"])[1].splitlines()
        if sec and sec != "--" and ssid not in known:
            d = Gtk.Dialog(title=f"Connect to {ssid}", transient_for=self, modal=True)
            d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Connect", Gtk.ResponseType.OK)
            d.set_default_response(Gtk.ResponseType.OK)
            area = d.get_content_area()
            area.set_spacing(ui.px(10))
            area.set_border_width(ui.px(14))
            area.add(Gtk.Label(label=f"Type the Wi-Fi password for {ssid}:", xalign=0))
            e = Gtk.Entry()
            e.set_visibility(False)
            e.set_activates_default(True)
            area.add(e)
            show = Gtk.CheckButton(label="Show password")
            show.connect("toggled", lambda c: e.set_visibility(c.get_active()))
            area.add(show)
            d.show_all()
            r = d.run()
            pw = e.get_text()
            d.destroy()
            if r != Gtk.ResponseType.OK:
                return
        self.wifi_status.set_text(f"Connecting to {ssid}...")
        argv = ["nmcli", "dev", "wifi", "connect", ssid] + (["password", pw] if pw else [])
        p = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)

        def done(proc, res):
            try:
                _ok, out, _e = proc.communicate_utf8_finish(res)
            except GLib.Error as err:
                out = str(err)
            if proc.get_exit_status() == 0:
                self.wifi_status.set_text(f"Connected to {ssid}!")
            else:
                self.wifi_status.set_text("That did not work. Check the password and try again.")
                run(["nmcli", "con", "delete", "id", ssid])
            GLib.timeout_add(800, self.scan)
        p.communicate_utf8_async(None, None, done)

    # ------------------------------------------------------------ This Laptop
    def laptop_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(12))
        box.pack_start(ui.big_label("This Laptop"), False, False, 0)
        grid = Gtk.Grid(column_spacing=ui.px(16), row_spacing=ui.px(8))
        info = []
        cpu = ""
        try:
            for line in open("/proc/cpuinfo"):
                if line.startswith("model name"):
                    cpu = line.split(":", 1)[1].strip()
                    break
        except OSError:
            pass
        info.append(("Processor", f"{cpu}  ({os.cpu_count()} cores)"))
        try:
            mem = int(open("/proc/meminfo").readline().split()[1]) / 1024 / 1024
            info.append(("Memory", f"{mem:.1f} GB"))
        except (OSError, ValueError, IndexError):
            pass
        rc, out, _ = run(["lspci"])
        gpu = [line.split(": ", 1)[1] for line in out.splitlines() if "VGA" in line or "3D controller" in line]
        if gpu:
            info.append(("Graphics", "; ".join(gpu)))
        info.append(("System", "Alakai XP (CachyOS)"))
        info.append(("Kernel", os.uname().release))
        for i, (k, v) in enumerate(info):
            kl = Gtk.Label(xalign=0)
            kl.set_markup(f"<b>{k}</b>")
            vl = Gtk.Label(label=v, xalign=0)
            vl.set_line_wrap(True)
            vl.set_selectable(True)
            grid.attach(kl, 0, i, 1, 1)
            grid.attach(vl, 1, i, 1, 1)
        box.pack_start(grid, False, False, 0)
        box.pack_start(ui.big_label("Drives"), False, False, ui.px(8))
        rc, out, _ = run(["df", "-h", "--output=target,size,used,avail,pcent", "-x", "tmpfs",
                          "-x", "devtmpfs", "-x", "efivarfs", "-x", "squashfs", "-x", "erofs", "-x", "overlay"])
        for line in out.splitlines()[1:]:
            cols = line.split()
            if len(cols) < 5 or cols[0].startswith(("/boot", "/run/archiso", "/efi")):
                continue
            target, size, used, avail, pct = cols[:5]
            name = "Main drive" if target == "/" else os.path.basename(target) or target
            row = Gtk.Box(spacing=ui.px(10))
            row.pack_start(ui.image("drive-harddisk", ui.px(32)), False, False, 0)
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(4))
            vb.pack_start(Gtk.Label(label=f"{name}: {avail} free of {size}", xalign=0), False, False, 0)
            bar = Gtk.LevelBar()
            bar.set_value(int(pct.rstrip("%") or 0) / 100)
            vb.pack_start(bar, False, False, 0)
            row.pack_start(vb, True, True, 0)
            open_b = Gtk.Button(label="Open")
            open_b.connect("clicked", lambda _b, tg=target: ui.launch(["thunar", tg]))
            row.pack_start(open_b, False, False, 0)
            box.pack_start(row, False, False, 0)
        hw = Gtk.Button(label="Find drivers for this laptop again")
        hw.connect("clicked", lambda _b: ui.launch(["xfce4-terminal", "--title=Finding drivers", "--hold",
                                                     "-x", "pkexec", "/usr/local/bin/alakai-hwdetect"]))
        hb = Gtk.Box()
        hb.pack_start(hw, False, False, 0)
        box.pack_start(hb, False, False, ui.px(8))
        return self.scroller(box)


def main():
    page = sys.argv[1] if len(sys.argv) > 1 else "home"
    ControlPanel(page)
    Gtk.main()


if __name__ == "__main__":
    main()
