#!/bin/sh
# tools/vm-do.sh 'command' [shot-name] - run a command in the test VM's desktop session
# (opens a terminal, starts the command detached after 3 s, closes the terminal),
# then optionally saves a screenshot to test/<shot-name>.png after WAIT seconds (default 15).
D=$(dirname "$0"); T="$D/../test"
python3 -I "$D/qemu-type.py" --key esc; sleep 1
python3 -I "$D/qemu-type.py" --key ctrl-alt-t; sleep 10
python3 -I "$D/qemu-type.py" "(sleep 3; $1) >/dev/null 2>&1 & disown; exit"
if [ -n "${2:-}" ]; then
  sleep "${WAIT:-15}"
  echo "screendump $T/$2.ppm" | socat - UNIX-CONNECT:"$T/monitor.sock" >/dev/null; sleep 1
  magick "$T/$2.ppm" "$T/$2.png" && rm -f "$T/$2.ppm"
fi
