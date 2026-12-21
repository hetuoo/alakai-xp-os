#!/bin/sh
# Runs INSIDE the test VM's session (typed by tools/dev-push.sh): copy the staged
# files over the live system, then restart the desktop pieces with theme $1.
T="${1:-friendly}"
rm -f ~/.config/gtk-3.0/gtk.css
sudo cp -a /mnt/work/dev-root/. / && sudo fc-cache -f >/dev/null 2>&1
for i in /usr/share/icons/AlakaiXP-*; do sudo gtk-update-icon-cache -f -q "$i" 2>/dev/null; done
pkill -f alakai-shell.py; pkill -f alakai-desktop.py
alakai-theme apply "$T"
xfwm4 --replace >/dev/null 2>&1 &
sleep 1
setsid -f python3 /usr/lib/alakai-xp/alakai-desktop.py >/dev/null 2>&1
setsid -f python3 /usr/lib/alakai-xp/alakai-shell.py >/dev/null 2>&1
xfce4-panel -r
pkill -f alakai-control-panel
sleep 3
setsid -f python3 /usr/lib/alakai-xp/alakai-control-panel.py ${2:-} >/dev/null 2>&1
