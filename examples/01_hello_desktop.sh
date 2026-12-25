#!/usr/bin/env bash
# Example 1 - the agent desktop without any AI: plain shell commands.
# Starts the desktop, opens a calculator there, "types" 12+30= into it and saves a screenshot.
# Your own mouse is checked before and after: it does not move.
#
#   ./examples/01_hello_desktop.sh           (add --watch to see it live in a window)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
AD="$ROOT/bin/agent-desktop"
OUT="$ROOT/examples/output"; mkdir -p "$OUT"

command -v xcalc >/dev/null || { echo "xcalc is missing: sudo apt install x11-apps"; exit 1; }

your_mouse() { [[ -n "${DISPLAY:-}" ]] && xdotool getmouselocation 2>/dev/null | cut -d' ' -f1-2 || echo "n/a (no screen)"; }

echo "your mouse before : $(your_mouse)"
"$AD" start
[[ "${1:-}" == "--watch" ]] && { "$AD" watch; sleep 1; }

"$AD" run xcalc
"$AD" exec xdotool search --sync --onlyvisible --class xcalc >/dev/null   # wait for the window
sleep 0.5
W=$("$AD" exec xdotool search --onlyvisible --class xcalc | head -1)
"$AD" exec xdotool windowactivate --sync "$W"
"$AD" exec xdotool type --delay 150 "12+30="                          # keyboard input on :99
"$AD" exec xdotool mousemove --window "$W" 100 200                     # mouse movement on :99
sleep 0.5

"$AD" shot "$OUT/01_calculator.png" >/dev/null
echo "your mouse after  : $(your_mouse)"
echo "screenshot        : $OUT/01_calculator.png   (the calculator shows 42)"
echo
echo "The desktop keeps running. Look at it:  agent-desktop watch    Stop it:  agent-desktop stop"
