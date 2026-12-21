#!/usr/bin/env bash
# Build Alakai XP inside a disposable Arch container.
#
#   sudo ./tools/build-isolated.sh [build.sh args]
#
# Never runs pacman on the host and never touches the host's keyring or repos.
# The container root lives in .buildroot/ and sees only this project folder.
# CachyOS's signing key is added to the CONTAINER's keyring only.
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ $EUID -ne 0 ]]; then
  exec sudo -- "$(readlink -f "${BASH_SOURCE[0]}")" "$@"
fi

ok()   { printf '\033[32m==>\033[0m %s\n' "$*"; }
die()  { printf '\033[31m[x]\033[0m %s\n' "$*" >&2; exit 1; }

# Official Arch bootstrap, pinned. Update all three together.
BOOTSTRAP_VER=2026.10.01
BOOTSTRAP_SHA=0c9c97b7a58a8a023c9e07f84cb307a9e8006e65d8fc4c17b83ddc8010b45c10
BOOTSTRAP_URL="https://geo.mirror.pkgbuild.com/iso/${BOOTSTRAP_VER}/archlinux-bootstrap-${BOOTSTRAP_VER}-x86_64.tar.zst"

CACHE="$ROOT/.cache"
TARBALL="$CACHE/archlinux-bootstrap-${BOOTSTRAP_VER}-x86_64.tar.zst"
ROOTFS="$ROOT/.buildroot"

command -v systemd-nspawn >/dev/null || die "systemd-nspawn is missing"

# at least 20 GB free before building
free_kb=$(df --output=avail -k "$ROOT" | tail -1)
(( free_kb > 20*1024*1024 )) || die "less than 20 GB free in $ROOT"

mkdir -p "$CACHE"
if [[ ! -f "$TARBALL" ]]; then
  ok "Downloading the Arch bootstrap"
  curl -fL --retry 3 --connect-timeout 15 -o "$TARBALL.part" "$BOOTSTRAP_URL"
  mv -- "$TARBALL.part" "$TARBALL"
fi
echo "${BOOTSTRAP_SHA}  ${TARBALL}" | sha256sum -c - >/dev/null ||
  die "bootstrap checksum mismatch; delete $TARBALL and retry"

if [[ ! -f "$ROOTFS/etc/os-release" ]]; then
  ok "Extracting the bootstrap into .buildroot/"
  mkdir -p "$ROOTFS"
  tar --zstd --numeric-owner -xpf "$TARBALL" -C "$ROOTFS" --strip-components=1
fi

mkdir -p "$ROOTFS/etc/pacman.d" "$ROOTFS/build"
printf 'Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch\n' > "$ROOTFS/etc/pacman.d/mirrorlist"
rm -f "$ROOTFS/etc/resolv.conf"
{
  grep -E '^nameserver' /run/systemd/resolve/resolv.conf 2>/dev/null ||
    printf 'nameserver 1.1.1.1\nnameserver 8.8.8.8\n'
} > "$ROOTFS/etc/resolv.conf"

ARGS="$*"
INNER="$(cat <<EOS
set -Eeuo pipefail
export TERM=xterm PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin
cd /build && export ALAKAI_SERIAL="${ALAKAI_SERIAL:-0}"
bash tools/container-setup.sh
bash build.sh $ARGS
EOS
)"

ok "Starting the isolated build"
systemd-nspawn --quiet --console=pipe --register=no --machine=alakai-xp-build \
  --resolv-conf=off -D "$ROOTFS" --bind="$ROOT:/build" --setenv=TERM=xterm --setenv=ALAKAI_SERIAL="${ALAKAI_SERIAL:-0}" \
  /bin/bash -lc "$INNER"

if [[ -n "${SUDO_UID:-}" ]]; then
  chown -R "${SUDO_UID}:${SUDO_GID:-$SUDO_UID}" "$ROOT/out" "$ROOT/work" "$ROOT/localrepo" 2>/dev/null || true
fi
ok "Finished"
ls -lh "$ROOT"/out/*.iso 2>/dev/null || true
