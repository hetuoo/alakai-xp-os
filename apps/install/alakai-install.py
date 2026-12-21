#!/usr/bin/env python3
"""Alakai XP Setup, step 1: Wi-Fi. Then the rest of Setup (Calamares, branded
Alakai XP: location, keyboard, disk, your name, install).

Connecting here is optional, and the connection is copied to the installed
system, so the Helper can start right away on first boot.
"""
import os
import subprocess
import sys

sys.path.insert(0, "/usr/lib/alakai-xp")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"))
import importlib.util  # noqa: E402

import alakai_ui as ui  # noqa: E402
from alakai_ui import Gtk  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "cp", "/usr/lib/alakai-xp/alakai-control-panel.py"
    if os.path.exists("/usr/lib/alakai-xp/alakai-control-panel.py")
    else os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "controlpanel", "alakai-control-panel.py"))
cp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cp)


class SetupWifi(cp.ControlPanel):
    def __init__(self):
        super().__init__("wifi")
        self.set_title("Alakai XP Setup")
        self.back.hide()
        self.where.set_markup("<b>Alakai XP Setup</b>   Step 1: Connect to the internet (you can skip this)")
        bar = Gtk.Box(spacing=ui.px(10))
        bar.set_border_width(ui.px(10))
        bar.get_style_context().add_class("toolbar")
        skip = Gtk.Button(label="Skip")
        nxt = Gtk.Button(label="Next  ›")
        nxt.get_style_context().add_class("suggested-action")
        skip.connect("clicked", lambda _b: self.go())
        nxt.connect("clicked", lambda _b: self.go())
        bar.pack_end(nxt, False, False, 0)
        bar.pack_end(skip, False, False, 0)
        self.get_child().pack_end(bar, False, False, 0)
        bar.show_all()

    def go(self):
        self.hide()
        while Gtk.events_pending():
            Gtk.main_iteration()
        subprocess.run(["sudo", "-E", "calamares", "-c", "/usr/share/alakai-xp/calamares"])
        Gtk.main_quit()


def main():
    SetupWifi()
    Gtk.main()


if __name__ == "__main__":
    main()
