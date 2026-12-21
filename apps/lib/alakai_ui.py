"""Shared helpers for Alakai XP's own programs (Start menu, desktop, Control
Panel, Helper, greeter). GTK3 + Python, no extra dependencies."""
import os
import shlex
import subprocess
import tomllib

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402,F401

SHARE = os.environ.get("ALAKAI_SHARE", "/usr/share/alakai-xp")
THEMES = os.path.join(SHARE, "themes")
DEFAULT_THEME = "friendly"
CONF = os.path.join(GLib.get_user_config_dir(), "alakai-xp")
RUNTIME = GLib.get_user_runtime_dir() or "/tmp"
LOGIN_THEME = "/var/lib/alakai-xp/login-theme"

# Names a kid sees. Every Windows / Microsoft name is replaced.
NAMES = {
    "laptop": "This Laptop", "files": "My Files", "trash": "Trash", "web": "Web",
    "games": "Games", "paint": "Paint", "music": "Music", "helper": "Helper",
    "control": "Control Panel",
}


def theme_ids(themes=THEMES):
    """Every installed theme (a folder with tokens.toml), sorted by its order
    token, then id. This is the one list of themes; nothing types ids out."""
    found = []
    try:
        names = os.listdir(themes)
    except OSError:
        names = []
    for tid in names:
        try:
            with open(os.path.join(themes, tid, "tokens.toml"), "rb") as fh:
                found.append((tomllib.load(fh).get("order", 99), tid))
        except (OSError, tomllib.TOMLDecodeError):
            continue
    return [tid for _o, tid in sorted(found)]


def current_theme():
    try:
        with open(os.path.join(CONF, "theme")) as fh:
            t = fh.read().strip()
            if t in theme_ids():
                return t
    except OSError:
        pass
    return DEFAULT_THEME


def tokens(theme_id=None):
    tid = theme_id or current_theme()
    with open(os.path.join(THEMES, tid, "tokens.toml"), "rb") as fh:
        return tomllib.load(fh)


def scale():
    """1.25 on 120 dpi screens (the laptop), 1.0 otherwise."""
    try:
        out = subprocess.run(["xrdb", "-query"], capture_output=True, text=True, timeout=2).stdout
        for line in out.splitlines():
            if line.startswith("Xft.dpi:"):
                return round(float(line.split()[1]) / 96, 2)
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return 1.0


def px(v, s=None):
    return round(v * (s or scale()))


def icon(name, size):
    """A pixbuf from the current icon theme at an exact pixel size."""
    theme = Gtk.IconTheme.get_default()
    for n in (name if isinstance(name, (list, tuple)) else [name]):
        try:
            pb = theme.load_icon(n, size, Gtk.IconLookupFlags.FORCE_SIZE)
            if pb:
                return pb
        except GLib.Error:
            continue
    return theme.load_icon("application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)


def image(name, size):
    return Gtk.Image.new_from_pixbuf(icon(name, size))


def launch(cmd):
    """Start a program detached from us. cmd is a string or a list."""
    argv = shlex.split(cmd) if isinstance(cmd, str) else list(cmd)
    try:
        subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def apply_extra_css(css):
    p = Gtk.CssProvider()
    p.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    return p


def full_name():
    import pwd
    try:
        n = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0]
        return n or pwd.getpwuid(os.getuid()).pw_name
    except KeyError:
        return os.environ.get("USER", "Me")


def online():
    try:
        out = subprocess.run(["nmcli", "-t", "-f", "CONNECTIVITY", "general"],
                             capture_output=True, text=True, timeout=3).stdout.strip()
        return out in ("full", "limited")
    except (OSError, subprocess.SubprocessError):
        return False


def big_label(text, cls="alakai-heading"):
    lb = Gtk.Label(label=text, xalign=0)
    lb.get_style_context().add_class(cls)
    return lb
