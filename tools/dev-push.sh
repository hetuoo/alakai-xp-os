#!/bin/sh
# tools/dev-push.sh [theme] [shot]: stage, then apply inside the running test VM
# (tools/qemu-test.sh) and optionally screenshot to test/<shot>.png.
D=$(cd "$(dirname "$0")" && pwd)
"$D/dev-stage.sh" || exit 1
WAIT=${WAIT:-25} "$D/vm-do.sh" "sudo mount -t 9p proj /mnt 2>/dev/null; setsid -f sh /mnt/tools/dev-apply.sh ${1:-friendly} ${3:-}" "${2:-}"
