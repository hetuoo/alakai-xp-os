#!/usr/bin/env bash
# Alakai XP ISO builder. Run it through tools/build-isolated.sh (never on the host).
#
# Starts from Arch's releng archiso profile, strips the parts of releng that
# do not belong in a desktop (cloud-init, VM guest agents, sshd, systemd-networkd,
# the slow pacman-init at every boot), switches to CachyOS repos and the
# linux-cachyos kernel, and drops the Alakai XP overlay into the image.
set -Eeuo pipefail
umask 022
shopt -s nullglob

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RELENG="${RELENG:-/usr/share/archiso/configs/releng}"
PROFILE="$ROOT/work/profile"
WORK="$ROOT/work/mkarchiso"
OUT="$ROOT/out"
SERIAL="${ALAKAI_SERIAL:-0}"     # 1 = also log to the serial console (QEMU tests)
KERNEL=linux-cachyos

ok()  { printf '\033[32m==>\033[0m %s\n' "$*"; }
die() { printf '\033[31m[x]\033[0m %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "run as root, through tools/build-isolated.sh"
command -v mkarchiso >/dev/null || die "archiso is not installed"
[[ -d "$RELENG" ]] || die "releng profile missing at $RELENG"

ok "Fresh profile from releng"
rm -rf "$PROFILE"
mkdir -p "$PROFILE" "$OUT" "$WORK"
cp -a "$RELENG/." "$PROFILE/"
A="$PROFILE/airootfs"

# ------------------------------------------------------------ strip releng
# (Hetu 98 lesson: releng's installer-medium extras slow every boot and end up
# on the installed disk.)
S="$A/etc/systemd/system"
rm -rf "$S/cloud-init.target.wants" "$S/multi-user.target.wants" \
       "$S/network-online.target.wants" "$S/sockets.target.wants" \
       "$S/sound.target.wants" "$S/sysinit.target.wants" \
       "$S/systemd-networkd-wait-online.service.d" "$S/getty@tty1.service.d"
rm -f  "$S"/choose-mirror.service "$S"/livecd-*.service "$S"/pacman-init.service \
       "$S"/etc-pacman.d-gnupg.mount "$S"/dbus-org.freedesktop.*.service
rm -rf "$A/etc/systemd/network" "$A/etc/systemd/networkd.conf.d" \
       "$A/etc/systemd/resolved.conf.d" "$A/etc/ssh" "$A/etc/motd" \
       "$A/etc/resolv.conf" "$A/etc/pacman.d/hooks/uncomment-mirrors.hook" \
       "$A/root/.automated_script.sh" "$A/root/.zlogin" "$A/root/.gnupg" \
       "$A/usr/local/bin" "$A/usr/local/share/livecd-sound"
rm -f "$PROFILE"/efiboot/loader/entries/*.conf "$PROFILE"/syslinux/archiso_*.cfg

# ------------------------------------------------------------ profile
# zstd initramfs: faster to build and to unpack than releng's xz -9e
sed -i 's/^COMPRESSION=.*/COMPRESSION="zstd"/; s/^COMPRESSION_OPTIONS=.*/COMPRESSION_OPTIONS=(-10)/' "$A/etc/mkinitcpio.conf.d/archiso.conf"

cat > "$PROFILE/profiledef.sh" <<'EOF'
#!/usr/bin/env bash
# shellcheck disable=SC2034
iso_name="alakai-xp"
iso_label="ALAKAIXP_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"
iso_publisher="Alakai XP"
iso_application="Alakai XP Live and Setup"
iso_version="$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="alakai"
bootmodes=('bios.syslinux' 'uefi.systemd-boot')
pacman_conf="pacman.conf"
# erofs + lz4hc: several times faster to unpack than xz on a small CPU
airootfs_image_type="erofs"
airootfs_image_tool_options=('-zlz4hc,12' -E 'ztailpacking')
bootstrap_tarball_compression=('zstd' '-c' '-T0' '--long' '-19')
file_permissions=(
  ["/etc/shadow"]="0:0:400"
  ["/root"]="0:0:750"
  ["/etc/sudoers.d/"]="0:0:750"
  ["/etc/sudoers.d/10-alakai-live"]="0:0:440"
  ["/etc/sudoers.d/20-alakai-login-theme"]="0:0:440"
  ["/usr/local/bin/"]="0:0:755"
  ["/root/customize_airootfs.sh"]="0:0:755"
)
EOF
# Pinned packages, served from a small local repo that is listed first, so it wins.
# kpmcore: every cachyos-calamares build links libkpmcore.so.13, but the repos moved
# to kpmcore 26.12 (.so.14) - without this pin the installer does not even start.
# Arch's own signed package; pacman checks the signature against archlinux-keyring.
PIN="$ROOT/localrepo/pin"
mkdir -p "$PIN"
pin() {  # pin <url> <sha256>
  local f="$PIN/${1##*/}"
  if ! echo "$2  $f" | sha256sum -c --status 2>/dev/null; then
    curl -fL --retry 3 -o "$f" "$1" && curl -fL --retry 3 -o "$f.sig" "$1.sig" || die "download failed: $1"
    echo "$2  $f" | sha256sum -c --status || die "checksum mismatch: $f"
  fi
}
pin https://archive.archlinux.org/packages/k/kpmcore/kpmcore-26.08.3-1-x86_64.pkg.tar.zst \
    1316a7049e3f722e4d5108a9908d1bea1acd1e4574612ffcf57c756d2970c057
rm -f "$PIN"/alakai-pin.db* "$PIN"/alakai-pin.files*
repo-add -q --include-sigs "$PIN/alakai-pin.db.tar.gz" "$PIN"/*.pkg.tar.zst
awk -v pin="$PIN" '/^\[cachyos-v3\]/ && !done { print "[alakai-pin]\nSigLevel = PackageRequired DatabaseNever\nServer = file://" pin "\n"; done=1 } { print }' \
  "$ROOT/config/pacman.conf" > "$PROFILE/pacman.conf"
grep -q '^\[alakai-pin\]' "$PROFILE/pacman.conf" || die "could not add the pin repo"
cp "$ROOT/config/packages.x86_64" "$PROFILE/packages.x86_64"
printf 'base\narch-install-scripts\n' > "$PROFILE/bootstrap_packages"

# ------------------------------------------------------------ overlay
ok "Staging the Alakai XP overlay"
# the same staging the laptop's "Update Alakai XP" uses (tools/stage-root.sh)
STAGE="$ROOT/work/stage"
rm -rf "$STAGE"
"$ROOT/tools/stage-root.sh" "$STAGE"
cp -a "$STAGE/." "$A/"
rm -rf "$STAGE"
# installer art (ISO only), drawn with the bundled fonts
cat > "$ROOT/work/fonts.conf" <<EOF
<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig><dir>$ROOT/assets/fonts</dir><include ignore_missing="yes">/etc/fonts/fonts.conf</include><cachedir>$ROOT/work/fc-cache</cachedir></fontconfig>
EOF
FONTCONFIG_FILE="$ROOT/work/fonts.conf" python3 "$ROOT/tools/make-installer-art.py" "$ROOT/config/calamares/branding/alakai-xp"
# Setup (Calamares): our settings + branding; module defaults are filled in from
# CachyOS's at chroot time (alakai-configure), ours win
install -d "$A/usr/share/alakai-xp/calamares"
cp -a "$ROOT/config/calamares/." "$A/usr/share/alakai-xp/calamares/"
mv "$A/usr/share/alakai-xp/calamares/modules" "$A/usr/share/alakai-xp/calamares/modules-alakai"

# the live initramfs shows the boot screen too
sed -i 's/^HOOKS=(base udev /HOOKS=(base udev plymouth /' "$A/etc/mkinitcpio.conf.d/archiso.conf"
# no PXE network boot on a laptop USB stick (its hooks need tools we do not ship)
sed -i "s/ archiso_pxe_common archiso_pxe_nbd archiso_pxe_http archiso_pxe_nfs//" "$A/etc/mkinitcpio.conf.d/archiso.conf"

# the chroot hook: users, services, locale (system/usr/local/bin/alakai-configure)
install -d "$A/root"
cat > "$A/root/customize_airootfs.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
/usr/local/bin/alakai-configure --build
EOF

# ------------------------------------------------------------ boot menus
ok "Writing the boot menus"
OPTS="archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% quiet splash loglevel=3 rd.udev.log_level=3 systemd.show_status=auto vt.global_cursor_default=0"
[[ "$SERIAL" == "1" ]] && OPTS="$OPTS console=tty0 console=ttyS0,115200"
SAFE="archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% alakai.safe nomodeset"
VMLINUZ="/%INSTALL_DIR%/boot/x86_64/vmlinuz-$KERNEL"
INITRD="/%INSTALL_DIR%/boot/x86_64/initramfs-$KERNEL.img"

cat > "$PROFILE/syslinux/syslinux.cfg" <<EOF
DEFAULT alakai
PROMPT 0
TIMEOUT 30
UI menu.c32
MENU TITLE Alakai XP
LABEL alakai
MENU LABEL Start Alakai XP
LINUX $VMLINUZ
INITRD $INITRD
APPEND $OPTS
LABEL safe
MENU LABEL Safe mode (basic graphics)
LINUX $VMLINUZ
INITRD $INITRD
APPEND $SAFE
EOF

cat > "$PROFILE/efiboot/loader/loader.conf" <<'EOF'
timeout 3
default 01-alakai.conf
beep off
EOF
cat > "$PROFILE/efiboot/loader/entries/01-alakai.conf" <<EOF
title    Start Alakai XP
sort-key 01
linux    $VMLINUZ
initrd   $INITRD
options  $OPTS
EOF
cat > "$PROFILE/efiboot/loader/entries/02-alakai-safe.conf" <<EOF
title    Safe mode (basic graphics)
sort-key 02
linux    $VMLINUZ
initrd   $INITRD
options  $SAFE
EOF

# ------------------------------------------------------------ build
rm -rf "$WORK"; mkdir -p "$WORK"
ok "Building the ISO (this takes a while)"
mkarchiso -v -w "$WORK" -o "$OUT" "$PROFILE"
ok "Done"
ls -lh "$OUT"/*.iso
