#!/usr/bin/env python3
"""Alakai XP login screen (a LightDM greeter): click your name, type your
password if you have one. Follows the theme in /var/lib/alakai-xp/login-theme
(written when a user picks a theme in Control Panel > Themes).
"""
import math
import os
import subprocess
import sys

sys.path.insert(0, "/usr/lib/alakai-xp")
import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("LightDM", "1")
import tomllib  # noqa: E402

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, LightDM  # noqa: E402

SHARE = "/usr/share/alakai-xp"
SESSION = "alakai-xp"


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def load_theme():
    tid = "friendly"
    try:
        v = open("/var/lib/alakai-xp/login-theme").read().strip()
        if v.replace("-", "").isalnum() and v.islower() and os.path.isfile(os.path.join(SHARE, "themes", v, "tokens.toml")):
            tid = v
    except OSError:
        pass
    with open(os.path.join(SHARE, "themes", tid, "tokens.toml"), "rb") as fh:
        return tomllib.load(fh)


class Greeter(Gtk.Window):
    def __init__(self):
        super().__init__()
        self.t = t = load_theme()
        scr = Gdk.Screen.get_default()
        mon = scr.get_display().get_primary_monitor() or scr.get_display().get_monitor(0)
        self.geo = geo = mon.get_geometry()
        self.s = s = 1.25 if geo.width >= 1900 else 1.0
        suffix = "" if s > 1 else "-100"
        st = Gtk.Settings.get_default()
        st.set_property("gtk-theme-name", f"AlakaiXP-{t['name']}{suffix}")
        st.set_property("gtk-icon-theme-name", f"AlakaiXP-{t['name']}")
        st.set_property("gtk-font-name", f"{t['font']['family']} {round(t['font']['size'] * 0.75 * s, 1)}")
        st.set_property("gtk-enable-animations", False)
        self.px = lambda v: round(v * s)
        css = Gtk.CssProvider()
        L = t["login"]
        # the card look: classic (XP Welcome), friendly, cartoon, or "card"
        # (every colour from the [login] tokens, for the newer themes)
        tid = L.get("style", "friendly")
        self.style = tid
        ink = "#1E1E2E"
        fg = L.get("fg", "#FFFFFF" if tid == "classic" else t["window"]["text"])
        self.fg = fg
        r_card, r_tile = self.px(L.get("radius", 30)), self.px(L.get("tile_radius", 18))
        card = {
            "card": f"background: {L.get('card_bg', '#FFFFFF')}; border-radius: {r_card}px; padding: {self.px(34)}px {self.px(44)}px;"
                    f"border: 2px solid {L.get('card_border', L.get('accent', '#2F7DF0'))};",
            "classic": "background: transparent;",
            "friendly": f"background: rgba(255,255,255,0.9); border-radius: {self.px(30)}px; padding: {self.px(34)}px {self.px(44)}px;"
                        "box-shadow: 0 6px 24px rgba(10,40,120,0.25); border: 1px solid rgba(255,255,255,0.9);",
            "cartoon": f"background: #FFFBEF; border-radius: {self.px(30)}px; padding: {self.px(34)}px {self.px(44)}px;"
                       f"border: 4px solid {ink}; box-shadow: 8px 8px 0 {ink};",
        }[tid]
        tile = {
            "card": (f"background: {L.get('tile_bg', '#FFFFFF')}; border: 2px solid {L.get('tile_border', '#D3E1F7')}; border-radius: {r_tile}px; padding: {self.px(10)}px;",
                     f"background: {L.get('tile_selected', '#E3EEFF')}; border-color: {L.get('accent', '#2F7DF0')};",
                     f"background: {L.get('tile_hover', L.get('tile_selected', '#E3EEFF'))}; border-color: {L.get('accent', '#2F7DF0')};"),
            "classic": (f"background: transparent; border: none; border-radius: {self.px(6)}px; padding: {self.px(8)}px;",
                        "background-image: linear-gradient(to right, rgba(0,48,156,0.9), rgba(90,126,220,0));",
                        "background-image: linear-gradient(to right, rgba(0,48,156,0.55), rgba(90,126,220,0));"),
            "friendly": (f"background: #FFFFFF; border: 2px solid #D3E1F7; border-radius: {self.px(18)}px; padding: {self.px(10)}px;",
                         "background: #E3EEFF; border-color: #2F7DF0;", "background: #F1F6FF; border-color: #9FBDE8;"),
            "cartoon": (f"background: #FFFFFF; border: 3px solid {ink}; border-radius: {self.px(18)}px; padding: {self.px(10)}px;"
                        f"box-shadow: 4px 4px 0 {ink};", "background: #FFD93B;", "background: #FFF3C4;"),
        }[tid]
        pic = {"card": f"border: 3px solid {L.get('pic_border', L.get('accent', '#2F7DF0'))}; border-radius: 999px; background: {L.get('tile_bg', '#FFFFFF')};",
               "classic": f"border: 2px solid #FFFFFF; border-radius: {self.px(5)}px; background: #FFFFFF;",
               "friendly": "border: 3px solid #2F7DF0; border-radius: 999px; background: #FFFFFF;",
               "cartoon": f"border: 3px solid {ink}; border-radius: 999px; background: #FFD93B;"}[tid]
        sel_pic = {"classic": "#FFC83C", "friendly": "#2F7DF0", "cartoon": ink}.get(tid, L.get("accent", "#2F7DF0"))
        off_bg = {"friendly": "rgba(14,42,102,0.6)", "cartoon": "#FFFFFF"}.get(tid, L.get("off_bg", "#0B1020"))
        css.load_from_data(f"""
        .login-card {{ {card} }}
        .login-tile {{ {tile[0]} box-shadow: {f"4px 4px 0 {ink}" if tid == "cartoon" else "none"}; }}
        .login-tile.selected {{ {tile[1]} }}
        .login-tile:hover {{ {tile[2]} }}
        .login-tile label {{ color: {fg}; font-weight: bold; font-size: {self.px(t['font']['size'] + 7)}px; }}
        .login-pic {{ {pic} }}
        .login-tile.selected .login-pic {{ border-color: {sel_pic}; }}
        .login-hint {{ color: {fg}; font-size: {self.px(t['font']['size'] + 4)}px; }}
        .login-msg {{ color: {fg}; font-size: {self.px(t['font']['size'])}px; }}
        .login-foot {{ color: #FFFFFF; font-size: {self.px(t['font']['size'])}px; }}
        .login-off {{ background: transparent; background-image: none; border: none; box-shadow: none; padding: {self.px(4)}px; }}
        .login-off label {{ color: #FFFFFF; font-size: {self.px(t['font']['size'] + 3)}px; }}
        .login-off:hover label {{ text-decoration: underline; }}
        {"" if tid == "classic" else f".login-off {{ background: {off_bg}; border-radius: 999px; padding: {self.px(6)}px {self.px(16)}px; {'border: 3px solid ' + ink + '; box-shadow: 3px 3px 0 ' + ink + ';' if tid == 'cartoon' else ''}{('border: 2px solid ' + L['off_border'] + ';') if 'off_border' in L else ''} }}"}
        {".login-off label { color: #1E1E2E; }" if tid == "cartoon" else ""}
        {f".login-off label {{ color: {L['off_fg']}; }}" if tid == "card" and "off_fg" in L else ""}
        """.encode())
        Gtk.StyleContext.add_provider_for_screen(scr, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

        self.move(geo.x, geo.y)
        self.set_default_size(geo.width, geo.height)
        self.set_decorated(False)
        self.set_app_paintable(True)
        self.connect("draw", self.paint_bg)

        self.preview = bool(os.environ.get("ALAKAI_GREETER_PREVIEW"))   # dev: run as a normal window
        self.greeter = LightDM.Greeter()
        if not self.preview:
            self.greeter.connect("show-prompt", self.on_prompt)
            self.greeter.connect("show-message", self.on_message)
            self.greeter.connect("authentication-complete", self.on_done)
            self.greeter.connect_to_daemon_sync()

        root = Gtk.Box(spacing=self.px(40))
        root.get_style_context().add_class("login-card")
        root.set_halign(Gtk.Align.CENTER)
        root.set_valign(Gtk.Align.CENTER)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=self.px(14))
        left.set_valign(Gtk.Align.CENTER)
        logo = t.get("logo", "alakai-logo")
        pb = GdkPixbuf.Pixbuf.new_from_file_at_size(f"{SHARE}/logo/{logo}-256.png", self.px(64), self.px(64))
        left.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
        title = Gtk.Label(xalign=1)
        title.set_markup(f"<span size='{int(self.px(28) * 1024 * 0.75)}' weight='bold' foreground='{fg}'>Alakai XP</span>")
        left.pack_start(title, False, False, 0)
        hint = Gtk.Label(label="To begin, click your user name", xalign=1)
        hint.get_style_context().add_class("login-hint")
        left.pack_start(hint, False, False, 0)
        root.pack_start(left, False, False, 0)
        line = Gtk.Box()
        line.set_size_request(self.px(2) if tid != "cartoon" else self.px(3), self.px(320))
        line.set_name("login-line")
        css2 = Gtk.CssProvider()
        css2.load_from_data({
            "card": f"#login-line {{ background: {L.get('line', L.get('accent', '#2F7DF0'))}; }}".encode(),
            "classic": b"#login-line { background-image: linear-gradient(to bottom, rgba(255,255,255,0), rgba(255,255,255,0.85) 30%, rgba(255,255,255,0.85) 70%, rgba(255,255,255,0)); }",
            "friendly": b"#login-line { background: #D3E1F7; }",
            "cartoon": b"#login-line { background: #1E1E2E; }"}[tid])
        line.get_style_context().add_provider(css2, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        root.pack_start(line, False, False, 0)

        self.users = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=self.px(12))
        self.users.set_valign(Gtk.Align.CENTER)
        root.pack_start(self.users, False, False, 0)
        self.tiles = {}
        users = LightDM.UserList.get_instance().get_users()
        if self.preview and not users:
            class Fake:
                def __init__(self, n): self.n = n
                def get_image(self): return None
                def get_display_name(self): return self.n
                def get_name(self): return self.n.lower()
            users = [Fake("Alakai"), Fake("Mom and Dad")]
        for u in users:
            self.add_tile(u)

        overlay = Gtk.Overlay()
        overlay.add(root)
        off = Gtk.Button()
        hb = Gtk.Box(spacing=self.px(8))
        img = Gtk.Image.new_from_icon_name("alakai-turn-off", Gtk.IconSize.DIALOG)
        img.set_pixel_size(self.px(30))
        hb.pack_start(img, False, False, 0)
        hb.pack_start(Gtk.Label(label="Turn off Alakai XP"), False, False, 0)
        off.add(hb)
        off.get_style_context().add_class("login-off")
        off.set_halign(Gtk.Align.START)
        off.set_valign(Gtk.Align.END)
        off.set_margin_start(self.px(30))
        off.set_margin_bottom(self.px(22))
        off.connect("clicked", self.turn_off)
        overlay.add_overlay(off)
        if tid == "classic":
            note = Gtk.Label(label="After you log on, you can add or change accounts.\nJust go to Control Panel and click Users.", xalign=0)
            note.get_style_context().add_class("login-foot")
            note.set_halign(Gtk.Align.END)
            note.set_valign(Gtk.Align.END)
            note.set_margin_end(self.px(40))
            note.set_margin_bottom(self.px(22))
            overlay.add_overlay(note)
        self.add(overlay)
        self.show_all()
        self.current = None

    def add_tile(self, u):
        b = Gtk.Button()
        b.get_style_context().add_class("login-tile")
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=self.px(8))
        hb = Gtk.Box(spacing=self.px(14))
        img = None
        face = u.get_image()
        if face and os.path.exists(face):
            try:
                img = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(face, self.px(56), self.px(56)))
            except GLib.Error:
                img = None
        if img is None:
            img = Gtk.Image.new_from_icon_name("alakai-users", Gtk.IconSize.DIALOG)
            img.set_pixel_size(self.px(56))
        frame = Gtk.Box()
        frame.get_style_context().add_class("login-pic")
        frame.add(img)
        frame.set_valign(Gtk.Align.CENTER)
        hb.pack_start(frame, False, False, 0)
        hb.pack_start(Gtk.Label(label=u.get_display_name() or u.get_name(), xalign=0), True, True, 0)
        vb.pack_start(hb, False, False, 0)
        entry = Gtk.Entry()
        entry.set_visibility(False)
        entry.set_placeholder_text("Type your password")
        entry.set_no_show_all(True)
        entry.connect("activate", lambda e: self.greeter.respond(e.get_text()))
        vb.pack_start(entry, False, False, 0)
        msg = Gtk.Label(xalign=0)
        msg.get_style_context().add_class("login-msg")
        msg.set_no_show_all(True)
        vb.pack_start(msg, False, False, 0)
        b.add(vb)
        b.set_size_request(self.px(340), -1)
        b.connect("clicked", lambda _b, name=u.get_name(): self.pick(name))
        self.users.pack_start(b, False, False, 0)
        self.tiles[u.get_name()] = (b, entry, msg)

    def pick(self, name):
        if self.current == name:
            return
        for n, (b, e, m) in self.tiles.items():
            b.get_style_context().remove_class("selected")
            e.hide()
            m.hide()
        self.current = name
        self.tiles[name][0].get_style_context().add_class("selected")
        if self.preview:
            return
        if self.greeter.get_in_authentication():
            self.greeter.cancel_authentication()
        self.greeter.authenticate(name)

    def on_prompt(self, _g, text, ptype):
        b, e, m = self.tiles[self.current]
        e.set_text("")
        e.set_visibility(ptype != LightDM.PromptType.SECRET)
        e.show()
        e.grab_focus()

    def on_message(self, _g, text, _mtype):
        b, e, m = self.tiles[self.current]
        m.set_text(text)
        m.show()

    def on_done(self, _g):
        b, e, m = self.tiles[self.current]
        if self.greeter.get_is_authenticated():
            try:
                self.greeter.start_session_sync(SESSION)
            except GLib.Error:
                self.greeter.start_session_sync(None)
            return
        m.set_text("That password is not right. Try again.")
        m.show()
        name = self.current
        self.current = None
        self.pick(name)

    def turn_off(self, _b):
        if LightDM.get_can_shutdown():
            LightDM.shutdown()

    def paint_bg(self, _w, cr):
        import cairo
        t, geo = self.t, self.geo
        W, H = geo.width, geo.height
        if self.style == "classic":     # XP's Welcome screen
            cr.set_source_rgb(*rgb("#5A7EDC"))
            cr.paint()
            g = cairo.RadialGradient(W * 0.08, H * 0.18, 0, W * 0.08, H * 0.18, W * 0.55)
            g.add_color_stop_rgba(0, 0.6, 0.72, 0.95, 0.75)
            g.add_color_stop_rgba(1, 0.6, 0.72, 0.95, 0)
            cr.set_source(g)
            cr.paint()
            top, bot = round(H * 0.105), round(H * 0.125)
            cr.set_source_rgb(*rgb("#00309C"))
            cr.rectangle(0, 0, W, top)
            cr.rectangle(0, H - bot, W, bot)
            cr.fill()
            lt = cairo.LinearGradient(0, 0, W, 0)       # light line under the top band
            lt.add_color_stop_rgba(0, 0.36, 0.49, 0.86, 1)
            lt.add_color_stop_rgba(0.3, 1, 1, 1, 0.9)
            lt.add_color_stop_rgba(1, 0.36, 0.49, 0.86, 1)
            cr.set_source(lt)
            cr.rectangle(0, top, W, self.px(2))
            cr.fill()
            ln = cairo.LinearGradient(0, 0, W, 0)       # orange line over the bottom band
            ln.add_color_stop_rgba(0, 0.0, 0.19, 0.61, 1)
            ln.add_color_stop_rgba(0.35, 0.98, 0.70, 0.36, 1)
            ln.add_color_stop_rgba(0.5, 1, 0.87, 0.6, 1)
            ln.add_color_stop_rgba(1, 0.0, 0.19, 0.61, 1)
            cr.set_source(ln)
            cr.rectangle(0, H - bot - self.px(2), W, self.px(2))
            cr.fill()
            return False
        wp = os.path.join(SHARE, "wallpapers", t["wallpaper"]["file"])
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(wp)
            sc = max(W / pb.get_width(), H / pb.get_height())
            pb = pb.scale_simple(round(pb.get_width() * sc), round(pb.get_height() * sc), GdkPixbuf.InterpType.BILINEAR)
            Gdk.cairo_set_source_pixbuf(cr, pb, (W - pb.get_width()) / 2, (H - pb.get_height()) / 2)
            cr.paint()
        except GLib.Error:
            cr.set_source_rgb(*rgb(t["login"]["bg"]))
            cr.paint()
        veil = t["login"].get("veil", False)
        if veil:                        # a soft veil so the card stands out
            c = (0.12, 0.38, 0.85) if veil is True else rgb(veil)
            g = cairo.LinearGradient(0, 0, 0, H)
            g.add_color_stop_rgba(0, *c, 0.35)
            g.add_color_stop_rgba(1, *c, 0.10)
            cr.set_source(g)
            cr.paint()
        return False


def main():
    if os.environ.get("ALAKAI_GREETER_PREVIEW"):
        Greeter().connect("destroy", Gtk.main_quit)
        Gtk.main()
        return
    subprocess.run(["xsetroot", "-cursor_name", "left_ptr"], stderr=subprocess.DEVNULL)
    Greeter()
    Gtk.main()


if __name__ == "__main__":
    main()
