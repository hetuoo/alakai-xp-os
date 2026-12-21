#!/usr/bin/env python3
"""Alakai XP Games: Fortnite, Steam, Epic Games, Heroic, installed games, Game mode.

    alakai-games [--game-mode | --fortnite]
"""
import glob
import os
import subprocess
import sys

for p in (os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"), "/usr/lib/alakai-xp"):
    if os.path.isdir(p):
        sys.path.insert(0, p)

import alakai_ui as ui  # noqa: E402
from alakai_ui import GLib, Gtk  # noqa: E402
from gi.repository import Gio  # noqa: E402

CONF = os.path.join(ui.CONF, "game-mode.conf")
LAUNCHERS = {"steam", "com.heroicgameslauncher.hgl", "heroic", "alakai-games", "steam-native", "steam-runtime",
             "epic-games-launcher", "alakai-fortnite", "cachyos-eac-boot", "alakai-game-mode"}
EFI_GLOBAL = "8be4df61-93ca-11d2-aa0d-00e098032b8c"
FORTNITE_READY = "/var/lib/alakai-xp/fortnite-ready"
SETUP = "/usr/local/bin/alakai-fortnite-setup"


# ------------------------------------------------------------------ Fortnite
def efi_flag(name):
    try:
        with open(f"/sys/firmware/efi/efivars/{name}-{EFI_GLOBAL}", "rb") as fh:
            return fh.read()[4:5] == b"\x01"
    except OSError:
        return False


def fortnite_state():
    """What the laptop has and what is missing for Fortnite's anti-cheat."""
    st = {
        "live": os.path.isdir("/run/archiso") or GLib.get_user_name() == "live",
        "uefi": os.path.isdir("/sys/firmware/efi"),
        "iommu": bool(glob.glob("/sys/firmware/acpi/tables/DMAR*") or glob.glob("/sys/firmware/acpi/tables/IVRS*")),
        "secure": efi_flag("SecureBoot"),
        "setup_mode": efi_flag("SetupMode"),
        "ready": os.path.exists(FORTNITE_READY),
        "eac_kernel": os.uname().release.endswith("-cachyos-eac"),
        "launcher": bool(GLib.find_program_in_path("epic-games-launcher")),
    }
    try:
        st["tpm"] = open("/sys/class/tpm/tpm0/tpm_version_major").read().strip() == "2"
    except OSError:
        st["tpm"] = False
    try:
        st["always"] = open(FORTNITE_READY).read().strip() == "always"
    except OSError:
        st["always"] = False
    return st


class Fortnite(Gtk.Window):
    """Play Fortnite, or the steps a grown-up does once to make it work."""

    def __init__(self, standalone):
        super().__init__(title="Fortnite")
        self.set_icon_name("alakai-games")
        self.set_default_size(ui.px(760), ui.px(640))
        if standalone:
            self.connect("destroy", Gtk.main_quit)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(12))
        self.box.set_border_width(ui.px(18))
        sw.add(self.box)
        self.add(sw)
        self.fill()
        self.show_all()

    def clear(self):
        for c in self.box.get_children():
            self.box.remove(c)

    def text(self, markup):
        lb = Gtk.Label(xalign=0)
        lb.set_markup(markup)
        lb.set_line_wrap(True)
        self.box.pack_start(lb, False, False, 0)
        return lb

    def button(self, label, cb, big=False, row=None):
        b = Gtk.Button(label=label)
        if big:
            b.get_style_context().add_class("suggested-action")
        b.connect("clicked", lambda _b: cb())
        if row is None:
            row = Gtk.Box(spacing=ui.px(10))
            self.box.pack_start(row, False, False, 0)
        row.pack_start(b, False, False, 0)
        return row

    def check(self, ok, good, bad):
        r = Gtk.Box(spacing=ui.px(10))
        mark = Gtk.Label()
        mark.set_markup(f"<span size='x-large'>{'✅' if ok else '⚠️'}</span>")
        r.pack_start(mark, False, False, 0)
        lb = Gtk.Label(label=good if ok else bad, xalign=0)
        lb.set_line_wrap(True)
        r.pack_start(lb, True, True, 0)
        self.box.pack_start(r, False, False, 0)

    def fill(self):
        self.clear()
        st = self.st = fortnite_state()
        self.box.pack_start(ui.big_label("Fortnite"), False, False, 0)

        if st["eac_kernel"] and st["secure"]:
            self.text("Fortnite mode is on. Open Epic Games, sign in, install Fortnite once, then press Play.")
            self.button("Play Fortnite", lambda: (ui.launch("epic-games-launcher"), self.destroy()), big=True)
            if not st["always"]:
                self.button("Always start in Fortnite mode", lambda: self.root(["always", "on"]))
            return
        if st["ready"]:
            if not st["secure"]:
                self.text("<b>One more step for a grown-up:</b> turn <b>Secure Boot on</b> in the laptop's "
                          "settings (BIOS), save, and start Alakai XP again.")
                self.button("Restart into the BIOS settings", self.firmware, big=True)
            else:
                self.text("Fortnite needs Fortnite mode. The laptop restarts once and comes back ready to play. "
                          "Save your work first!")
                self.button("Restart into Fortnite mode", lambda: self.root(["boot"]), big=True)
            return

        # not set up yet
        self.text("Fortnite's anti-cheat only runs when the laptop starts in a locked-down way. "
                  "<b>A grown-up does this once</b> (about 20 minutes, needs Wi-Fi and the password). "
                  "After that, Fortnite is one click.")
        if st["live"]:
            self.text("<b>Install Alakai XP first</b> (Install Alakai XP on the desktop). "
                      "Fortnite mode can't be set up from the USB stick.")
        self.box.pack_start(ui.big_label("What the laptop has"), False, False, ui.px(4))
        self.check(st["uefi"], "Starts in UEFI mode", "Starts in old BIOS (legacy) mode: switch to UEFI and reinstall")
        self.check(st["tpm"], "Security chip (TPM 2.0) is on",
                   "Security chip is off: turn on TPM / Intel PTT in the BIOS settings")
        self.check(st["iommu"], "VT-d is on", "VT-d is off: turn on VT-d (Intel virtualization) in the BIOS settings")
        self.check(st["setup_mode"] or st["secure"], "Secure Boot keys can be added (Setup Mode)" if st["setup_mode"]
                   else "Secure Boot keys are in place",
                   "Secure Boot is not in Setup Mode: in the BIOS settings, delete (clear) the Secure Boot keys "
                   "and leave Secure Boot off")
        self.check(ui.online(), "Connected to the internet", "No internet: connect to Wi-Fi")

        self.box.pack_start(ui.big_label("Steps"), False, False, ui.px(4))
        self.text("<b>1.</b> Press <b>Restart into the BIOS settings</b>. There: turn on <b>TPM</b> (Intel PTT) and "
                  "<b>VT-d</b>; under Secure Boot, <b>delete / clear the keys</b> (Setup Mode) and leave Secure Boot "
                  "off. Save and exit (usually F10).\n"
                  "<b>2.</b> Back here, press <b>Set up Fortnite mode</b> and type the password. Wait until it says "
                  "Done.\n"
                  "<b>3.</b> Restart into the BIOS settings again and turn <b>Secure Boot on</b>. Save and exit.\n"
                  "<b>4.</b> Open Games › Fortnite and press Play.")
        self.always = Gtk.CheckButton(label="Always start in Fortnite mode (recommended, no extra restarts)")
        self.always.set_active(True)
        self.box.pack_start(self.always, False, False, 0)
        row = self.button("Restart into the BIOS settings", self.firmware)
        can = st["uefi"] and st["tpm"] and st["iommu"] and not st["live"]
        self.button("Set up Fortnite mode", self.run_setup, big=True, row=row)
        row.get_children()[-1].set_sensitive(can)

    def firmware(self):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.OK_CANCEL,
                              text="Restart into the BIOS settings now?")
        d.format_secondary_text("Save your work first. If the laptop starts normally instead, restart and "
                                "press F2 (or Del) while the logo shows.")
        ok = d.run() == Gtk.ResponseType.OK
        d.destroy()
        if ok:
            ui.launch(["systemctl", "reboot", "--firmware-setup"])

    def root(self, args):
        r = subprocess.run(["pkexec", SETUP] + args)
        if r.returncode == 0:
            self.fill()
            self.show_all()

    def run_setup(self):
        ui.gi.require_version("Vte", "2.91")
        from gi.repository import Vte
        d = Gtk.Window(title="Setting up Fortnite mode", transient_for=self, modal=True)
        d.set_default_size(ui.px(820), ui.px(520))
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(8))
        vb.set_border_width(ui.px(10))
        term = Vte.Terminal()
        term.set_scrollback_lines(5000)
        vb.pack_start(term, True, True, 0)
        status = Gtk.Label(label="Working… this downloads about 300 MB. Don't turn the laptop off.", xalign=0)
        vb.pack_start(status, False, False, 0)
        close = Gtk.Button(label="Close")
        close.set_sensitive(False)
        close.connect("clicked", lambda _b: (d.destroy(), self.fill(), self.show_all()))
        bb = Gtk.Box()
        bb.pack_end(close, False, False, 0)
        vb.pack_start(bb, False, False, 0)
        d.add(vb)
        d.show_all()
        args = ["pkexec", SETUP, "setup"] + (["--always"] if self.always.get_active() else [])

        def done(_t, code):
            ok = os.WIFEXITED(code) and os.WEXITSTATUS(code) == 0
            status.set_markup("<b>Done!</b> Now restart into the BIOS settings and turn Secure Boot on."
                              if ok else "<b>That didn't work.</b> Read the red text above, fix it, and try again.")
            close.set_sensitive(True)
        term.connect("child-exited", done)
        term.spawn_async(Vte.PtyFlags.DEFAULT, None, args, None, GLib.SpawnFlags.SEARCH_PATH,
                         None, None, -1, None, None)


def read_conf():
    res, fps = "720", "30"
    try:
        for line in open(CONF):
            k, _, v = line.strip().partition("=")
            if k == "RES":
                res = v
            elif k == "FPS":
                fps = v
    except OSError:
        pass
    return res, fps


def write_conf(res, fps):
    os.makedirs(ui.CONF, exist_ok=True)
    with open(CONF, "w") as fh:
        fh.write(f"RES={res}\nFPS={fps}\n")


class Games(Gtk.Window):
    def __init__(self, focus_mode):
        super().__init__(title="Games")
        self.set_icon_name("alakai-games")
        self.set_default_size(ui.px(820), ui.px(600))
        self.connect("destroy", Gtk.main_quit)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(14))
        box.set_border_width(ui.px(18))
        sw.add(box)
        self.add(sw)

        box.pack_start(ui.big_label("Games"), False, False, 0)
        row = Gtk.Box(spacing=ui.px(12), homogeneous=True)
        row.pack_start(self.tile("Steam", "Play and buy Steam games", "steam", "steam"), True, True, 0)
        row.pack_start(self.tile("Epic Games", "Epic Games Store", "EpicGamesLauncher",
                                 "epic-games-launcher"), True, True, 0)
        box.pack_start(row, False, False, 0)
        row = Gtk.Box(spacing=ui.px(12), homogeneous=True)
        row.pack_start(self.tile("Heroic", "Free Epic and GOG games", "com.heroicgameslauncher.hgl",
                                 "heroic"), True, True, 0)
        row.pack_start(self.tile("Fortnite", "Needs a one-time setup by a grown-up", "EpicGamesLauncher",
                                 lambda: Fortnite(False)), True, True, 0)
        box.pack_start(row, False, False, 0)

        # Game mode
        gm = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.px(8))
        gm.get_style_context().add_class("alakai-tile")
        head = Gtk.Box(spacing=ui.px(10))
        head.pack_start(ui.image("alakai-game-mode", ui.px(48)), False, False, 0)
        hl = Gtk.Label(xalign=0)
        hl.set_markup("<b>Game mode</b>\nGames run smaller, then get stretched sharp to the whole screen, "
                      "at a steady 30 frames a second. The laptop puts everything else on pause.")
        hl.set_line_wrap(True)
        head.pack_start(hl, True, True, 0)
        gm.pack_start(head, False, False, 0)
        res, fps = read_conf()
        opts = Gtk.Box(spacing=ui.px(10))
        opts.pack_start(Gtk.Label(label="Game size:"), False, False, 0)
        self.r720 = Gtk.RadioButton.new_with_label(None, "1280 × 720 (sharper)")
        self.r540 = Gtk.RadioButton.new_with_label_from_widget(self.r720, "960 × 540 (faster)")
        (self.r540 if res == "540" else self.r720).set_active(True)
        for r in (self.r720, self.r540):
            r.connect("toggled", lambda *_: write_conf("540" if self.r540.get_active() else "720", fps))
            opts.pack_start(r, False, False, 0)
        gm.pack_start(opts, False, False, 0)
        tip = Gtk.Label(xalign=0)
        tip.set_markup("Steam games: right-click the game › Properties › Launch options, and type  "
                       "<tt><b>alakai-game %command%</b></tt>")
        tip.set_line_wrap(True)
        tip.set_selectable(True)
        gm.pack_start(tip, False, False, 0)
        copy = Gtk.Button(label="Copy the Steam launch option")
        copy.connect("clicked", lambda _b: Gtk.Clipboard.get_default(self.get_display()).set_text(
            "alakai-game %command%", -1))
        cb = Gtk.Box()
        cb.pack_start(copy, False, False, 0)
        gm.pack_start(cb, False, False, 0)
        box.pack_start(gm, False, False, 0)

        # installed games
        games = self.installed()
        box.pack_start(ui.big_label("My games"), False, False, ui.px(6))
        if not games:
            box.pack_start(Gtk.Label(label="No games yet. Open Steam or Epic Games to get some, "
                                     "or ask the Helper.", xalign=0), False, False, 0)
        for app in games:
            r = Gtk.Box(spacing=ui.px(10))
            gic = app.get_icon()
            img = Gtk.Image.new_from_gicon(gic, Gtk.IconSize.DIALOG) if gic else ui.image("alakai-games", ui.px(40))
            img.set_pixel_size(ui.px(40))
            r.pack_start(img, False, False, 0)
            lb = Gtk.Label(xalign=0)
            lb.set_markup(f"<b>{GLib.markup_escape_text(app.get_display_name())}</b>")
            r.pack_start(lb, True, True, 0)
            play = Gtk.Button(label="Play")
            play.connect("clicked", lambda _b, a=app: a.launch([], None))
            r.pack_start(play, False, False, 0)
            gmb = Gtk.Button(label="Play in Game mode")
            gmb.get_style_context().add_class("suggested-action")
            gmb.connect("clicked", lambda _b, a=app: self.play_game_mode(a))
            r.pack_start(gmb, False, False, 0)
            box.pack_start(r, False, False, 0)
        self.show_all()
        if focus_mode:
            GLib.idle_add(lambda: (sw.get_vadjustment().set_value(0), False)[1])

    def tile(self, title, sub, icon, cmd):
        b = Gtk.Button()
        b.get_style_context().add_class("alakai-tile")
        hb = Gtk.Box(spacing=ui.px(12))
        hb.pack_start(ui.image([icon, "alakai-games"], ui.px(48)), False, False, 0)
        lb = Gtk.Label(xalign=0)
        lb.set_markup(f"<b>{title}</b>\n{sub}")
        hb.pack_start(lb, True, True, 0)
        b.add(hb)
        b.connect("clicked", lambda _b: cmd() if callable(cmd) else ui.launch(cmd))
        return b

    def installed(self):
        out = []
        for app in Gio.AppInfo.get_all():
            aid = (app.get_id() or "").removesuffix(".desktop")
            if aid in LAUNCHERS or not app.should_show():
                continue
            cats = app.get_categories() if hasattr(app, "get_categories") else ""
            if cats and "Game" in cats.split(";"):
                out.append(app)
        return sorted(out, key=lambda a: a.get_display_name().lower())

    def play_game_mode(self, app):
        cmd = app.get_commandline() or ""
        cmd = " ".join(w for w in cmd.split() if not w.startswith("%"))
        ui.launch(f"alakai-game -- {cmd}")


def main():
    if "--fortnite" in sys.argv:
        Fortnite(True)
    else:
        Games("--game-mode" in sys.argv)
    Gtk.main()


if __name__ == "__main__":
    main()
