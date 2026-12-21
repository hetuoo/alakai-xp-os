#!/usr/bin/env bash
# Stage the generated art + Alakai XP programs into work/dev-root (same layout as
# build.sh puts them in the ISO), for pushing into a running test VM with
# tools/dev-push.sh. No root needed; nothing outside work/ is touched.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
D="$ROOT/work/dev-root"
rm -rf "$D"; mkdir -p "$D"
cat > "$ROOT/work/fonts.conf" <<XML
<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig><dir>$ROOT/assets/fonts</dir><include ignore_missing="yes">/etc/fonts/fonts.conf</include><cachedir>$ROOT/work/fc-cache</cachedir></fontconfig>
XML
export FONTCONFIG_FILE="$ROOT/work/fonts.conf"
python3 "$ROOT/tools/make-theme.py" "$ROOT/themes" "$D" >/dev/null
python3 "$ROOT/tools/make-icons.py" "$D" >/dev/null
python3 "$ROOT/tools/preview-theme.py" "$D" "$ROOT/work/theme-preview.png" --split "$D/usr/share/alakai-xp/themes" >/dev/null
cp -a "$ROOT/system/usr" "$D/"
install -d "$D/usr/lib/alakai-xp" "$D/usr/share/alakai-xp" "$D/usr/share/fonts/alakai-xp"
install -m644 "$ROOT"/apps/lib/*.py "$D/usr/lib/alakai-xp/"
for f in "$ROOT"/apps/*/*.py; do [[ "$f" == */lib/* ]] || install -m755 "$f" "$D/usr/lib/alakai-xp/"; done
cp -a "$ROOT/assets/logo" "$ROOT/assets/wallpapers" "$D/usr/share/alakai-xp/"
cp "$ROOT"/assets/fonts/*/*.ttf "$D/usr/share/fonts/alakai-xp/"
echo "staged $D"
