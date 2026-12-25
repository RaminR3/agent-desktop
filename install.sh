#!/usr/bin/env bash
# agent-desktop installer: system packages, Python environment, `agent-desktop` command,
# MCP registration with Claude Code, and a self-test.
#
#   ./install.sh                 interactive install
#   ./install.sh --yes           no questions (CI, scripts)
#   ./install.sh --uninstall     remove what the installer added
#   ./install.sh --help          all options
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
VENV="$ROOT/.venv"
BIN_LINK="$HOME/.local/bin/agent-desktop"
MCP_NAME="agent-desktop"

ASSUME_YES=0 DO_APT=1 DO_REGISTER=1 DO_TEST=1 WITH_EXTRAS=1 SCOPE="user" UNINSTALL=0

# Required to run; extras give the viewer, sound muting and the sample apps.
APT_REQUIRED=(xvfb x11-utils x11-xserver-utils xdotool openbox dbus ffmpeg python3 python3-venv)
APT_EXTRAS=(x11vnc xtightvncviewer xterm x11-apps pulseaudio-utils)

c_ok=$'\e[32m' c_warn=$'\e[33m' c_err=$'\e[31m' c_b=$'\e[1m' c_0=$'\e[0m'
[[ -t 1 ]] || { c_ok='' c_warn='' c_err='' c_b='' c_0=''; }
step() { echo; echo "${c_b}==> $*${c_0}"; }
ok()   { echo "  ${c_ok}✔${c_0} $*"; }
warn() { echo "  ${c_warn}!${c_0} $*"; }
die()  { echo "  ${c_err}✘ $*${c_0}" >&2; exit 1; }
ask()  { [[ $ASSUME_YES == 1 ]] && return 0; read -r -p "  $1 [Y/n] " a; [[ -z "$a" || "$a" =~ ^[Yy] ]]; }

usage() {
  cat <<EOF
agent-desktop installer

usage: ./install.sh [options]
  -y, --yes            answer yes to everything (non-interactive)
  --no-apt             do not install system packages (you install them yourself)
  --minimal            only required packages (no VNC viewer, no sample apps)
  --no-register        do not register the MCP server with Claude Code
  --scope SCOPE        Claude Code scope: user (default, all projects), project or local
  --no-test            skip the self-test at the end
  --uninstall          remove the command link, MCP registration and .venv
  -h, --help           this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -y|--yes) ASSUME_YES=1 ;;
    --no-apt) DO_APT=0 ;;
    --minimal) WITH_EXTRAS=0 ;;
    --no-register) DO_REGISTER=0 ;;
    --scope) SCOPE="${2:?--scope needs a value}"; shift ;;
    --no-test) DO_TEST=0 ;;
    --uninstall) UNINSTALL=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done
[[ "$SCOPE" =~ ^(user|project|local)$ ]] || die "--scope must be user, project or local"

find_claude() {  # Claude Code CLI: PATH, standalone install, or the VS Code / Cursor extension
  local c
  for c in "$(command -v claude 2>/dev/null)" "$HOME/.local/bin/claude" "$HOME/.claude/local/claude"; do
    [[ -n "$c" && -x "$c" ]] && { echo "$c"; return; }
  done
  c=$(ls -1d "$HOME"/.vscode*/extensions/anthropic.claude-code-*/resources/native-binary/claude \
             "$HOME"/.cursor/extensions/anthropic.claude-code-*/resources/native-binary/claude 2>/dev/null | sort -V | tail -1)
  [[ -n "$c" && -x "$c" ]] && echo "$c"
}

# ------------------------------------------------------------------ uninstall
if [[ $UNINSTALL == 1 ]]; then
  step "Uninstalling agent-desktop"
  "$ROOT/bin/agent-desktop" stop >/dev/null 2>&1 || true
  if [[ -L "$BIN_LINK" ]]; then rm -f "$BIN_LINK"; ok "removed $BIN_LINK"; fi
  if CL=$(find_claude); then
    for s in user project local; do
      (cd "$ROOT" && "$CL" mcp remove -s "$s" "$MCP_NAME" >/dev/null 2>&1) && ok "removed MCP server from Claude Code ($s scope)"
    done
  fi
  if [[ -d "$VENV" ]]; then rm -rf "${VENV:?}"; ok "removed $VENV"; fi
  echo
  echo "Kept (delete by hand if you want):"
  echo "  - system packages (${APT_REQUIRED[*]} ...)"
  echo "  - agent browser profiles: ~/.local/share/agent-desktop  ~/snap/*/common/agent-desktop-profile"
  echo "  - this folder: $ROOT"
  exit 0
fi

echo "${c_b}agent-desktop installer${c_0}  ($ROOT)"

# ------------------------------------------------------------------ 1. platform
step "Checking the platform"
[[ "$(uname -s)" == Linux ]] || die "agent-desktop needs Linux (found $(uname -s))"
[[ $EUID -ne 0 ]] || warn "running as root: the desktop and MCP registration will belong to root"
# shellcheck source=/dev/null
. /etc/os-release 2>/dev/null || true
ok "${PRETTY_NAME:-unknown Linux}, session: ${XDG_SESSION_TYPE:-unknown}"
IS_APT=0; command -v apt-get >/dev/null && command -v dpkg >/dev/null && IS_APT=1
if [[ $IS_APT == 0 ]]; then
  warn "not a Debian/Ubuntu system - install these yourself, then re-run with --no-apt:"
  warn "  Xvfb, xdpyinfo/xprop (x11-utils), xsetroot, xdotool, openbox, dbus, ffmpeg, python3 >= 3.10"
  warn "  optional: x11vnc, a VNC viewer, xterm, xcalc, pactl"
  [[ $DO_APT == 0 ]] || die "automatic package installation only supports apt"
fi

# ------------------------------------------------------------------ 2. packages
if [[ $DO_APT == 1 ]]; then
  step "Installing system packages"
  pkgs=("${APT_REQUIRED[@]}"); [[ $WITH_EXTRAS == 1 ]] && pkgs+=("${APT_EXTRAS[@]}")
  missing=()
  for p in "${pkgs[@]}"; do dpkg -s "$p" >/dev/null 2>&1 || missing+=("$p"); done
  # python3-venv is a virtual name on some releases; accept the versioned one
  if [[ " ${missing[*]} " == *" python3-venv "* ]] && python3 -c 'import ensurepip' 2>/dev/null; then
    missing=("${missing[@]/python3-venv}")
  fi
  read -r -a missing <<<"${missing[*]}"
  if [[ ${#missing[@]} -eq 0 ]]; then
    ok "all packages already installed"
  else
    echo "  needed: ${missing[*]}"
    SUDO=""; [[ $EUID -ne 0 ]] && SUDO="sudo"
    [[ -n "$SUDO" ]] && ! command -v sudo >/dev/null && die "sudo not found; install the packages above as root"
    ask "Install them with apt (needs your sudo password)?" || die "cancelled - install them yourself and re-run with --no-apt"
    export DEBIAN_FRONTEND=noninteractive
    $SUDO apt-get update -qq
    $SUDO apt-get install -y -qq --no-install-recommends "${missing[@]}"
    ok "installed ${#missing[@]} package(s)"
  fi
fi

step "Checking required tools"
fail=0
for t in Xvfb xdpyinfo xprop xsetroot dbus-daemon xdotool ffmpeg openbox python3; do
  if command -v "$t" >/dev/null; then ok "$t"; else warn "missing: $t"; fail=1; fi
done
[[ $fail == 0 ]] || die "required tools are missing (see above)"

# ------------------------------------------------------------------ 3. python env
step "Creating the Python environment (.venv)"
PY=python3
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
  PY=""
  for v in python3.13 python3.12 python3.11 python3.10; do command -v "$v" >/dev/null && { PY=$v; break; }; done
fi
get_uv() {  # path to uv, installing it into ~/.local/bin if needed (no root)
  local uv; uv=$(command -v uv || echo "$HOME/.local/bin/uv")
  if [[ ! -x "$uv" ]]; then
    warn "installing 'uv' into ~/.local/bin (no root needed)"
    if command -v curl >/dev/null; then curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null
    else python3 -m pip install --user -q uv; fi
    uv="$HOME/.local/bin/uv"
  fi
  echo "$uv"
}
make_venv() {
  if [[ -n "$PY" ]] && "$PY" -m venv "$VENV" >/dev/null 2>&1; then return 0; fi
  rm -rf "${VENV:?}"
  warn "'python3 -m venv' is not available (package python3-venv); using uv instead"
  # fallback: uv can create a venv (and fetch Python 3.12) without root
  local uv; uv=$(get_uv)
  "$uv" venv -q --python 3.12 "$VENV" || "$uv" venv -q "$VENV"
}
if [[ -x "$VENV/bin/python" ]] && "$VENV/bin/python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
  ok "reusing existing .venv"
else
  rm -rf "${VENV:?}"; make_venv
fi
# venvs made by uv have no pip
if ! "$VENV/bin/python" -m pip --version >/dev/null 2>&1; then
  "$VENV/bin/python" -m ensurepip -q >/dev/null 2>&1 || "$(get_uv)" pip install -q --python "$VENV/bin/python" pip
fi
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q -r "$ROOT/requirements.txt"
ok "$("$VENV/bin/python" -c 'import sys,importlib.metadata as m;print("Python",sys.version.split()[0],"+ mcp",m.version("mcp"))')"

# ------------------------------------------------------------------ 4. command
step "Installing the 'agent-desktop' command"
chmod +x "$ROOT/bin/agent-desktop" "$ROOT/agent_desktop_mcp.py" "$ROOT"/examples/*.sh "$ROOT"/examples/*.py "$ROOT"/tests/*.sh 2>/dev/null || true
mkdir -p "$(dirname "$BIN_LINK")"
ln -sfn "$ROOT/bin/agent-desktop" "$BIN_LINK"
ok "$BIN_LINK -> $ROOT/bin/agent-desktop"
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) warn "$HOME/.local/bin is not on your PATH; add this to ~/.bashrc:  export PATH=\"\$HOME/.local/bin:\$PATH\"";; esac

# ------------------------------------------------------------------ 5. MCP registration
step "Registering the MCP server"
SERVER_CMD=("$VENV/bin/python" "$ROOT/agent_desktop_mcp.py")
if [[ $DO_REGISTER == 1 ]] && CL=$(find_claude); then
  (cd "$ROOT" && "$CL" mcp remove -s "$SCOPE" "$MCP_NAME" >/dev/null 2>&1) || true
  if (cd "$ROOT" && "$CL" mcp add -s "$SCOPE" "$MCP_NAME" -- "${SERVER_CMD[@]}" >/dev/null); then
    ok "registered with Claude Code ($SCOPE scope) - start a new Claude Code session to use it"
  else
    warn "Claude Code registration failed; add it by hand (see below)"
  fi
elif [[ $DO_REGISTER == 1 ]]; then
  warn "Claude Code CLI not found - skipped. Any MCP client works; see below."
fi
cat <<EOF
  To add it to another MCP client (Cursor, VS Code, Claude Code by hand, ...):
    claude mcp add -s user $MCP_NAME -- ${SERVER_CMD[*]}
  or in a JSON config:
    { "mcpServers": { "$MCP_NAME": { "command": "${SERVER_CMD[0]}", "args": ["${SERVER_CMD[1]}"] } } }
EOF

# ------------------------------------------------------------------ 6. self-test
if [[ $DO_TEST == 1 ]]; then
  step "Self-test (on a temporary display, your screen is not touched)"
  n=""
  for d in $(seq 90 98); do [[ -e /tmp/.X11-unix/X$d || -e /tmp/.X$d-lock ]] || { n=$d; break; }; done
  [[ -n "$n" ]] || die "no free display number between :90 and :98"
  export AGENT_DISPLAY_NUM=$n
  trap '"$ROOT/bin/agent-desktop" stop >/dev/null 2>&1 || true' EXIT
  "$ROOT/bin/agent-desktop" start >/dev/null && ok "desktop :$n started"
  shot="$("$ROOT/bin/agent-desktop" shot "$(mktemp -u /tmp/agent-desktop-selftest.XXXXXX).png")"
  [[ -s "$shot" ]] && ok "screenshot works" && rm -f "$shot"
  "$ROOT/bin/agent-desktop" exec xdotool mousemove 100 100 && ok "mouse control works"
  if "$VENV/bin/python" "$ROOT/tests/mcp_call.py" --list >/dev/null 2>&1; then ok "MCP server answers"; else die "MCP server did not start (run: $VENV/bin/python $ROOT/tests/mcp_call.py --list)"; fi
  "$ROOT/bin/agent-desktop" stop >/dev/null; trap - EXIT
  unset AGENT_DISPLAY_NUM
fi

step "Done"
cat <<EOF
  Try it:
    agent-desktop start           # start the agent's desktop (display :99)
    agent-desktop watch           # watch it in a window on your screen
    agent-desktop run xcalc       # open an app there
    ./examples/01_hello_desktop.sh

  Then ask Claude Code (new session):  "Use the agent-desktop tools to open example.com and tell me the heading."
  Docs: README.md   Problems: agent-desktop doctor
EOF
