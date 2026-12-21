#!/usr/bin/env bash
# Put Alakai XP's own files into a folder, in the layout they have on the
# installed system:
#
#   tools/stage-root.sh <dest> [--installed]
#
# The /usr and /etc files from system/, Alakai XP's programs, the generated
# theme art (GTK + xfwm4 themes for both scales, Start buttons, previews),
# icon sets, logos, wallpapers, boot screen, fonts with their licences and the
# Helper's AGENTS.md. Every theme in themes/*.toml is picked up on its own.
#
# build.sh stages the ISO with it, tools/dev-stage.sh the test VM, and
# alakai-xp-update the laptop, so an update and a fresh install always match.
# --installed leaves out the live-session-only files that Setup deletes from an
# installed system (config/calamares/modules/shellprocess_alakai_cleanup.conf).
#
# Needs only what the ISO installs: bash, coreutils, python3 (tomllib) and
# python-cairo. Writes nothing outside <dest> and a temporary folder.
set -Eeuo pipefail
umask 022
shopt -s nullglob

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${1:?usage: stage-root.sh <dest> [--installed]}"
INSTALLED=0
[[ "${2:-}" == "--installed" ]] && INSTALLED=1
# files Setup removes from the installed system (keep in step with
# shellprocess_alakai_cleanup.conf): an update must not bring them back
LIVE_ONLY=(etc/sudoers.d/10-alakai-live
           etc/lightdm/lightdm.conf.d/60-alakai-live.conf
           usr/share/applications/alakai-install.desktop)

die() { printf 'stage-root: %s\n' "$*" >&2; exit 1; }
python3 -c 'import tomllib, cairo' 2>/dev/null || die "needs python3 with tomllib and python-cairo"
(cd "$ROOT/assets/fonts" && sha256sum -c --quiet SHA256SUMS) || die "bundled font checksum mismatch"

mkdir -p "$DEST"
DEST="$(cd "$DEST" && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# the art is drawn with the bundled fonts only
cat > "$TMP/fonts.conf" <<EOF
<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig><dir>$ROOT/assets/fonts</dir><include ignore_missing="yes">/etc/fonts/fonts.conf</include><cachedir>$TMP/fc-cache</cachedir></fontconfig>
EOF

# ------------------------------------------------------------ system overlay
cp -a "$ROOT/system/." "$DEST/"
find "$DEST" -name __pycache__ -prune -exec rm -rf {} +
install -Dm644 "$ROOT/config/pacman.conf" "$DEST/usr/share/alakai-xp/pacman.conf"
chmod 0755 "$DEST"/usr/local/bin/*

# ------------------------------------------------------------ generated art
# logos are drawn into the temporary folder, never into the source tree (the
# laptop's update clone must stay clean for the next git pull)
export FONTCONFIG_FILE="$TMP/fonts.conf" ALAKAI_LOGO_DIR="$TMP/logo"
python3 "$ROOT/tools/make-logo.py" "$ALAKAI_LOGO_DIR" >/dev/null
python3 "$ROOT/tools/make-theme.py" "$ROOT/themes" "$DEST" >/dev/null
python3 "$ROOT/tools/make-icons.py" "$DEST" >/dev/null
python3 "$ROOT/tools/make-boot.py" "$DEST" >/dev/null
python3 "$ROOT/tools/preview-theme.py" "$DEST" "$TMP/theme-preview.png" --split "$DEST/usr/share/alakai-xp/themes" >/dev/null
unset FONTCONFIG_FILE

# ------------------------------------------------------------ programs and data
install -d "$DEST/usr/lib/alakai-xp" "$DEST/usr/share/alakai-xp"
install -m644 "$ROOT"/apps/lib/*.py "$DEST/usr/lib/alakai-xp/"
for f in "$ROOT"/apps/*/*.py; do
  [[ "$f" == */lib/* ]] && continue
  install -m755 "$f" "$DEST/usr/lib/alakai-xp/"
done
rm -rf "$DEST/usr/share/alakai-xp/logo" "$DEST/usr/share/alakai-xp/wallpapers"
cp -r "$ALAKAI_LOGO_DIR" "$DEST/usr/share/alakai-xp/logo"
cp -r "$ROOT/assets/wallpapers" "$DEST/usr/share/alakai-xp/wallpapers"
install -Dm644 "$ROOT/assets/helper/AGENTS.md" "$DEST/usr/share/alakai-xp/helper/AGENTS.md"
for sz in 16 22 24 32 48 64 128 256; do
  install -Dm644 "$ALAKAI_LOGO_DIR/alakai-logo-$sz.png" "$DEST/usr/share/icons/hicolor/${sz}x${sz}/apps/alakai-xp.png"
done
# fonts: every folder in assets/fonts, with its licence
install -d "$DEST/usr/share/fonts/alakai-xp" "$DEST/usr/share/licenses/alakai-xp-fonts"
for d in "$ROOT"/assets/fonts/*/; do
  install -m644 "$d"*.ttf "$DEST/usr/share/fonts/alakai-xp/"
  for l in "$d"OFL.txt "$d"LICENSE.txt; do
    [[ -f "$l" ]] && install -m644 "$l" "$DEST/usr/share/licenses/alakai-xp-fonts/$(basename "$d")-$(basename "$l")"
  done
done

# which Alakai XP this is (alakai-xp-update compares it with its clone)
VER="$(git -c safe.directory="$ROOT" -C "$ROOT" rev-parse HEAD 2>/dev/null || echo unknown)"
git -c safe.directory="$ROOT" -C "$ROOT" diff --quiet HEAD 2>/dev/null || VER="$VER-dirty"
printf '%s\n' "$VER" > "$DEST/usr/share/alakai-xp/version"

if (( INSTALLED )); then
  for f in "${LIVE_ONLY[@]}"; do rm -f "$DEST/$f"; done
fi
echo "staged $DEST"
