#!/usr/bin/env bash
# Boot the newest ISO (or $ISO) in QEMU, UEFI (OVMF), 4 GB, 4 cores.
#   tools/qemu-test.sh [--disk]      --disk also attaches test/disk.qcow2 (made if missing)
#   tools/qemu-test.sh --installed   boots only test/disk.qcow2 (the installed system, no ISO)
# Serial console -> test/serial.log; QEMU monitor -> test/monitor.sock (screendump).
# The project folder is shared read-only: in the VM, sudo mount -t 9p proj /mnt
# No /dev/kvm on this machine, so this uses TCG (slow).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ISO="${ISO:-$(ls -t "$ROOT"/out/*.iso | head -1)}"
T="$ROOT/test"; mkdir -p "$T"
[[ -f "$T/ovmf-vars.fd" ]] || cp /usr/share/edk2/x64/OVMF_VARS.4m.fd "$T/ovmf-vars.fd"
ACCEL="-accel tcg,thread=multi -cpu max"
[[ -e /dev/kvm ]] && ACCEL="-accel kvm -cpu host"
DISK=()
CD=(-cdrom "$ISO")
if [[ "${1:-}" == "--installed" ]]; then
  DISK=(-drive "file=$T/disk.qcow2,if=virtio,format=qcow2"); CD=()
elif [[ "${1:-}" == "--disk" ]]; then
  [[ -f "$T/disk.qcow2" ]] || qemu-img create -f qcow2 "$T/disk.qcow2" 64G
  DISK=(-drive "file=$T/disk.qcow2,if=virtio,format=qcow2")
fi
rm -f "$T/monitor.sock" "$T/qmp.sock"
exec qemu-system-x86_64 $ACCEL -smp 4 -m 4096 -machine q35 \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
  -drive if=pflash,format=raw,file="$T/ovmf-vars.fd" \
  "${CD[@]}" "${DISK[@]}" \
  -device virtio-vga -display none \
  -device qemu-xhci -device usb-tablet \
  -audiodev none,id=snd0 -device intel-hda -device hda-duplex,audiodev=snd0 \
  -nic user,model=virtio-net-pci \
  -virtfs local,path="$ROOT",mount_tag=proj,security_model=none,readonly=on \
  -serial file:"$T/serial.log" -monitor unix:"$T/monitor.sock",server,nowait -qmp unix:"$T/qmp.sock",server,nowait
