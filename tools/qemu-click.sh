#!/bin/sh
# tools/qemu-click.sh X Y [double] [W H] - left-click at screen pixel X,Y in the test VM.
# Uses QMP absolute tablet events (0..32767), so W H = guest screen size (default 1280 800).
X=$1 Y=$2 D=${3:-} W=${4:-1280} H=${5:-800}
ax=$((X * 32767 / (W - 1))) ay=$((Y * 32767 / (H - 1)))
btn() { printf '{"execute":"input-send-event","arguments":{"events":[{"type":"btn","data":{"down":%s,"button":"left"}}]}}\n' "$1"; }
{
  echo '{"execute":"qmp_capabilities"}'
  printf '{"execute":"input-send-event","arguments":{"events":[{"type":"abs","data":{"axis":"x","value":%d}},{"type":"abs","data":{"axis":"y","value":%d}}]}}\n' "$ax" "$ay"
  sleep 0.3; btn true; sleep 0.1; btn false
  if [ "$D" = double ]; then sleep 0.15; btn true; sleep 0.1; btn false; fi
  sleep 0.3
} | socat - UNIX-CONNECT:"$(dirname "$0")/../test/qmp.sock" >/dev/null
