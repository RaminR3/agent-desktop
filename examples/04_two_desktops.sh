#!/usr/bin/env bash
# Example 4 - two independent agent desktops at the same time (e.g. two agents).
# Each has its own display, screen size, mouse, D-Bus and VNC port.
#
# They are NEW desktops (:95 and :96), separate from your main agent desktop (:99).
# A plain `agent-desktop watch` keeps showing :99. Use --watch to open a viewer for each.
#
#   ./examples/04_two_desktops.sh [--watch]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
AD="$ROOT/bin/agent-desktop"
OUT="$ROOT/examples/output"; mkdir -p "$OUT"
WATCH=0; [[ "${1:-}" == "--watch" ]] && WATCH=1

for spec in "95 1280x800 #3b2a4a" "96 1024x768 #2a4a3b"; do
  read -r num geom color <<<"$spec"
  export AGENT_DISPLAY_NUM=$num AGENT_GEOMETRY=$geom AGENT_BG_COLOR=$color
  "$AD" start
  "$AD" run xclock -update 1 -geometry 300x300+50+50 >/dev/null
  "$AD" run xmessage -geometry +400+60 -buttons "" "This is agent desktop :$num ($geom)" >/dev/null
  "$AD" exec xdotool search --sync --onlyvisible --class xclock >/dev/null
  "$AD" exec xdotool search --sync --onlyvisible --class xmessage >/dev/null
  "$AD" exec xdotool mousemove $((num * 3)) $((num * 2))   # a different mouse position on each
  sleep 0.5
  "$AD" shot "$OUT/04_desktop_$num.png" >/dev/null
  echo "  desktop :$num ($geom)  mouse $("$AD" exec xdotool getmouselocation | cut -d' ' -f1-2)  -> $OUT/04_desktop_$num.png"
  [[ $WATCH == 1 ]] && "$AD" watch | sed 's/^/    /'
done

cat <<EOT

Two NEW desktops are running (:95 and :96), next to your main one (:99).
'agent-desktop watch' shows :99. To watch these, name the display:
  AGENT_DISPLAY_NUM=95 agent-desktop watch
  AGENT_DISPLAY_NUM=96 agent-desktop watch

To use them from two MCP clients, give each server its own number:
  claude mcp add agent-desktop-2 -e AGENT_DISPLAY_NUM=96 -e AGENT_GEOMETRY=1024x768 -- $ROOT/.venv/bin/python $ROOT/agent_desktop_mcp.py

Stop them (this also closes their viewers):
  AGENT_DISPLAY_NUM=95 agent-desktop stop; AGENT_DISPLAY_NUM=96 agent-desktop stop
EOT
