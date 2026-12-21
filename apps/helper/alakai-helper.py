#!/usr/bin/env python3
"""Alakai Helper: a normal Alakai XP window with OpenCode running in a dark
terminal panel, ready to connect Wi-Fi, install games and apps and set things up.

    alakai-helper [--first-boot]

OpenCode needs the internet. If the laptop is offline, the Helper shows the
Wi-Fi networks first and starts OpenCode as soon as it is connected (Hetu 98
lesson: an offline OpenCode just spins after Enter).
"""
import os
import sys

for p in (os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"), "/usr/lib/alakai-xp"):
    if os.path.isdir(p):
        sys.path.insert(0, p)

import alakai_ui as ui  # noqa: E402
from alakai_ui import Gdk, GLib, Gtk  # noqa: E402

ui.gi.require_version("Vte", "2.91")
from gi.repository import Pango, Vte  # noqa: E402

WORKDIR = os.path.join(GLib.get_user_data_dir(), "alakai-xp", "helper")
AGENTS_SRC = "/usr/share/alakai-xp/helper/AGENTS.md"
BG, FG, PROMPT = "#14213D", "#E6EDF7", "#7CF0A0"

ACTIONS = [
    ("Connect to Wi-Fi", "alakai-wifi", None),
    ("Install a game", "alakai-games", "I want to install a game. Ask me which one, then help me get it."),
    ("Install an app", "alakai-all-programs", "I want to install a new app. Ask me what it should do, then suggest one and install it."),
    ("Set up Steam", "steam", "Help me set up Steam and Game mode on this laptop."),
    ("Check for updates", "alakai-update", "Check this laptop for updates and install them. Tell me what you are doing."),
    ("Something is wrong", "dialog-question", "Something on my laptop is not working. Ask me what is wrong and help me fix it."),
]


def rgba(h):
    c = Gdk.RGBA()
    c.parse(h)
    return c


class Helper(Gtk.Window):
    def __init__(self, first_boot):
        super().__init__(title="Alakai Helper")
        self.set_icon_name("alakai-helper")
        self.set_default_size(ui.px(1000), ui.px(640))
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("destroy", Gtk.main_quit)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(10))
        root.set_border_width(ui.px(14))
        self.add(root)
        head = Gtk.Box(spacing=ui.px(12))
        head.pack_start(ui.image("alakai-helper", ui.px(48)), False, False, 0)
        hv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hv.pack_start(ui.big_label("Hi! I'm the Helper." if first_boot else "Alakai Helper"), False, False, 0)
        sub = Gtk.Label(label="Tell me what you want to do, or press a button.", xalign=0)
        hv.pack_start(sub, False, False, 0)
        head.pack_start(hv, True, True, 0)
        root.pack_start(head, False, False, 0)

        body = Gtk.Box(spacing=ui.px(12))
        root.pack_start(body, True, True, 0)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(8))
        side.set_size_request(ui.px(210), -1)
        for label, icon, prompt in ACTIONS:
            b = Gtk.Button()
            hb = Gtk.Box(spacing=ui.px(8))
            hb.pack_start(ui.image([icon, "alakai-helper"], ui.px(24)), False, False, 0)
            hb.pack_start(Gtk.Label(label=label, xalign=0), True, True, 0)
            b.add(hb)
            b.connect("clicked", lambda _b, p=prompt: self.action(p))
            side.pack_start(b, False, False, 0)
        body.pack_start(side, False, False, 0)

        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        panel.get_style_context().add_class("alakai-terminal-panel")
        self.status = Gtk.Label(xalign=0)
        self.status.set_name("alakai-helper-status")
        ui.apply_extra_css(f"#alakai-helper-status {{ color: {FG}; padding: 4px 6px; }}")
        panel.pack_start(self.status, False, False, 0)
        self.term = Vte.Terminal()
        self.term.set_colors(rgba(FG), rgba(BG), [rgba(c) for c in (
            "#14213D", "#FF6B6B", PROMPT, "#FFD45C", "#6FC2FF", "#C59BFF", "#7FE3E3", FG,
            "#4A5A7A", "#FF8F8F", "#A6F7C1", "#FFE28A", "#9BD5FF", "#D9BDFF", "#A9F0F0", "#FFFFFF")])
        self.term.set_color_cursor(rgba(PROMPT))
        self.term.set_font(Pango.FontDescription(f"DejaVu Sans Mono {round(11 * min(1, 96 / 96))}"))
        self.term.set_scrollback_lines(5000)
        self.term.connect("child-exited", self.on_exit)
        panel.pack_start(self.term, True, True, 0)
        body.pack_start(panel, True, True, 0)
        self.show_all()
        self.started = False
        self.wait_for_internet()

    # ------------------------------------------------------------ OpenCode
    def wait_for_internet(self):
        if ui.online():
            self.start_opencode()
            return False
        self.status.set_markup(f"<span foreground='{PROMPT}'>●</span> Not on the internet yet. "
                               "Pick a Wi-Fi network in the window that opened; I start as soon as you're connected.")
        if not getattr(self, "_wifi_opened", False):
            self._wifi_opened = True
            ui.launch("alakai-control-panel wifi")
        GLib.timeout_add_seconds(3, self.poll)
        return False

    def poll(self):
        if ui.online():
            self.start_opencode()
            return False
        return True

    def start_opencode(self):
        if self.started:
            return
        self.started = True
        self.status.set_markup(f"<span foreground='{PROMPT}'>●</span> Online. OpenCode is ready below.")
        os.makedirs(WORKDIR, exist_ok=True)
        agents = os.path.join(WORKDIR, "AGENTS.md")
        if os.path.exists(AGENTS_SRC) and not os.path.exists(agents):
            with open(AGENTS_SRC) as src, open(agents, "w") as dst:
                dst.write(src.read())
        env = [f"{k}={v}" for k, v in os.environ.items()] + ["COLORTERM=truecolor", "TERM=xterm-256color"]
        self.term.spawn_async(Vte.PtyFlags.DEFAULT, WORKDIR, ["opencode", WORKDIR], env,
                              GLib.SpawnFlags.SEARCH_PATH, None, None, -1, None, None)
        GLib.timeout_add(300, lambda: (self.term.grab_focus(), False)[1])

    def on_exit(self, _t, _status):
        self.started = False
        self.status.set_markup(f"<span foreground='{PROMPT}'>●</span> OpenCode closed. Press any button to start it again.")

    def action(self, prompt):
        if prompt is None:
            ui.launch("alakai-control-panel wifi")
            return
        if not self.started:
            self.wait_for_internet()
            return
        self.term.feed_child(prompt.encode())
        self.term.grab_focus()


def main():
    Helper("--first-boot" in sys.argv)
    Gtk.main()


if __name__ == "__main__":
    main()
