#!/usr/bin/env bash
# Stage the Alakai XP files into work/dev-root with tools/stage-root.sh (the
# same staging as the ISO and the updater), for pushing into a running test VM
# with tools/dev-push.sh. Only /usr is pushed: tools/dev-apply.sh copies with
# cp -a, which would give /etc files (sudoers!) the wrong owner. No root
# needed; nothing outside work/ is touched.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
D="$ROOT/work/dev-root"
rm -rf "$D"
"$ROOT/tools/stage-root.sh" "$D" >/dev/null
rm -rf "$D/etc"
echo "staged $D"
