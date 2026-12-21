#!/usr/bin/env bash
# Runs INSIDE the build container (never on the host). Idempotent.
# Prepares pacman with Arch + multilib + CachyOS (x86-64-v3) and installs
# the build tools.
set -Eeuo pipefail

# CachyOS signing key, full fingerprint pinned
CACHY_FPR=882DCFE48E2051D48E2562ABF3B607488DB35A47
CACHY_MIRROR=https://mirror.cachyos.org/repo/x86_64/cachyos

ok() { printf '\033[32m==>\033[0m %s\n' "$*"; }

if [[ ! -s /etc/pacman.d/gnupg/pubring.gpg ]]; then
  pacman-key --init
  pacman-key --populate archlinux
fi

# multilib for lib32-mesa / lib32-vulkan-intel / steam
if ! grep -q '^\[multilib\]' /etc/pacman.conf; then
  printf '\n[multilib]\nInclude = /etc/pacman.d/mirrorlist\n' >> /etc/pacman.conf
fi

cp /etc/resolv.conf /etc/resolv.conf.keep
pacman -Syu --noconfirm --needed archiso git curl file python python-pillow python-cairo \
  librsvg grub dosfstools mtools erofs-utils libisoburn base-devel
cp /etc/resolv.conf.keep /etc/resolv.conf

if ! pacman-key --list-keys "$CACHY_FPR" >/dev/null 2>&1; then
  ok "Adding CachyOS's key to the container keyring"
  pacman-key --recv-keys "$CACHY_FPR" --keyserver hkps://keyserver.ubuntu.com
  gpg --homedir /etc/pacman.d/gnupg --with-colons --fingerprint "$CACHY_FPR" \
    | grep -q "^fpr:*$CACHY_FPR:" || { echo "CachyOS key fingerprint mismatch" >&2; exit 1; }
  pacman-key --lsign-key "$CACHY_FPR"
fi

if ! pacman -Q cachyos-keyring cachyos-mirrorlist cachyos-v3-mirrorlist >/dev/null 2>&1; then
  ok "Installing CachyOS keyring and mirror lists"
  tmp=$(mktemp -d)
  for p in cachyos-keyring-20240331-1-any cachyos-mirrorlist-27-1-any cachyos-v3-mirrorlist-27-1-any; do
    curl -fsSL -o "$tmp/$p.pkg.tar.zst"     "$CACHY_MIRROR/$p.pkg.tar.zst"
    curl -fsSL -o "$tmp/$p.pkg.tar.zst.sig" "$CACHY_MIRROR/$p.pkg.tar.zst.sig"
  done
  # pacman -U checks each package's signature against the key we just pinned
  pacman -U --noconfirm "$tmp"/*.pkg.tar.zst
  rm -rf "$tmp"
fi
ok "Container ready"
