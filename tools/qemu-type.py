#!/usr/bin/env python3
"""Type text into the QEMU test VM through the monitor socket (sendkey).
    tools/qemu-type.py 'some command'      (Enter is pressed at the end)
    tools/qemu-type.py --key ctrl-alt-f2   (one raw key combo)
"""
import socket
import sys
import time

SOCK = "test/monitor.sock"
KEYS = {" ": "spc", "\n": "ret", "-": "minus", "=": "equal", "[": "bracket_left",
        "]": "bracket_right", ";": "semicolon", "'": "apostrophe", ",": "comma",
        ".": "dot", "/": "slash", "\\": "backslash", "`": "grave_accent", "\t": "tab"}
SHIFT = {"_": "minus", "+": "equal", "{": "bracket_left", "}": "bracket_right",
         ":": "semicolon", '"': "apostrophe", "<": "comma", ">": "dot", "?": "slash",
         "|": "backslash", "~": "grave_accent", "!": "1", "@": "2", "#": "3", "$": "4",
         "%": "5", "^": "6", "&": "7", "*": "8", "(": "9", ")": "0"}


def key(c):
    if c in KEYS:
        return KEYS[c]
    if c in SHIFT:
        return "shift-" + SHIFT[c]
    if c.isupper():
        return "shift-" + c.lower()
    return c


s = socket.socket(socket.AF_UNIX)
s.connect(SOCK)
time.sleep(0.2)
s.recv(4096)
if sys.argv[1] == "--key":
    seq = [sys.argv[2]]
else:
    seq = [key(c) for c in sys.argv[1]] + ["ret"]
for k in seq:
    s.sendall(f"sendkey {k}\n".encode())
    time.sleep(0.04)
s.close()
