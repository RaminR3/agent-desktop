#!/usr/bin/env python3
"""agent-desktop MCP server: gives an AI agent its own virtual desktop.

Every action happens on the agent display (default :99, an Xvfb server); the
user's real screen, mouse and keyboard are never touched. Coordinates are
pixels of the agent desktop and match the screenshot 1:1 (default 1280x800).

Run by an MCP client (Claude Code, Cursor, ...) over stdio:
    .venv/bin/python agent_desktop_mcp.py
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess
import time
from pathlib import Path

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError

ROOT = Path(__file__).resolve().parent
CTL = ROOT / "bin" / "agent-desktop"
GEOM = os.environ.get("AGENT_GEOMETRY", "1280x800")
WIDTH, HEIGHT = (int(v) for v in GEOM.split("x"))
BUTTONS = {"left": "1", "middle": "2", "right": "3"}

mcp = MCPServer(
    "agent-desktop",
    instructions=(
        "Controls a separate virtual desktop that is NOT the user's screen, so the user can keep "
        f"working while you use it. Screen is {WIDTH}x{HEIGHT}; screenshot pixels == click coordinates. "
        "Loop: screenshot -> one action (click/type_text/key) -> screenshot to verify. "
        "Open apps with launch() and web pages with open_browser() (it uses a separate browser profile). "
        "The filesystem is shared with the user: do not delete or overwrite their files unless asked."
    ),
)


# ---------------------------------------------------------------- helpers
_env_cache: tuple[str, dict[str, str]] | None = None  # (xvfb pid-file content, env)


def _xvfb_stamp(env: dict[str, str]) -> str | None:
    """'<pid> <start-time>' of the running Xvfb, or None if it is gone."""
    try:
        stamp = (Path(env["AGENT_RUN_DIR"]) / "xvfb.pid").read_text().strip()
        pid, start = stamp.split()
        if Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19] == start:
            return stamp
    except (OSError, KeyError, ValueError, IndexError):
        pass
    return None


def _agent_env(fresh: bool = False) -> dict[str, str]:
    """Environment of the agent desktop; (re)starts the desktop if it is not running."""
    global _env_cache
    if not fresh and _env_cache and _xvfb_stamp(_env_cache[1]) == _env_cache[0]:
        return _env_cache[1]
    r = subprocess.run([str(CTL), "ensure"], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise ToolError(f"could not start the agent desktop: {(r.stderr or r.stdout).strip()}")
    env = {k: v for k, v in os.environ.items() if k != "WAYLAND_DISPLAY"}
    for line in r.stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            env[k] = v
    _env_cache = (_xvfb_stamp(env) or "", env)
    return env


def _xdo(*args: str, check: bool = True) -> str:
    for attempt in (1, 2):
        r = subprocess.run(["xdotool", *args], env=_agent_env(fresh=attempt == 2),
                           capture_output=True, text=True, timeout=60)
        if r.returncode == 0 or "open display" not in r.stderr:
            break  # retry once only if the display went away (desktop restarted)
    if check and r.returncode != 0:
        raise ToolError(f"xdotool {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def _check_xy(x: int, y: int) -> None:
    if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
        raise ToolError(f"({x},{y}) is outside the {WIDTH}x{HEIGHT} screen")


def _grab_png() -> bytes:
    env = _agent_env()
    r = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "x11grab", "-draw_mouse", "1",
         "-video_size", GEOM, "-i", env["DISPLAY"], "-frames:v", "1",
         "-f", "image2pipe", "-vcodec", "png", "-"],
        capture_output=True, timeout=30,
    )
    if r.returncode != 0:
        raise ToolError(f"screenshot failed: {r.stderr.decode().strip()}")
    return r.stdout


def _visible_windows() -> list[str]:
    return _xdo("search", "--onlyvisible", "--name", ".", check=False).split()


def _resolve_window(window: str) -> str:
    if window.isdigit():
        return window
    for flag in ("--name", "--class"):
        found = _xdo("search", "--onlyvisible", flag, re.escape(window), check=False).split()
        if found:
            return found[-1]
    raise ToolError(f"no visible window matches {window!r} (see list_windows)")


# ---------------------------------------------------------------- tools
@mcp.tool()
def screenshot() -> Image:
    """Capture the agent desktop as a PNG. Pixel coordinates equal click coordinates."""
    return Image(data=_grab_png(), format="png")


@mcp.tool()
def click(x: int, y: int, button: str = "left", count: int = 1) -> str:
    """Move the agent mouse to (x, y) and click. button: left|middle|right. count=2 for double-click."""
    _check_xy(x, y)
    if button not in BUTTONS:
        raise ToolError("button must be left, middle or right")
    _xdo("mousemove", str(x), str(y), "sleep", "0.05",
         "click", "--repeat", str(max(1, count)), "--delay", "80", BUTTONS[button])
    return f"clicked {button} x{count} at ({x},{y})"


@mcp.tool()
def move_mouse(x: int, y: int) -> str:
    """Move the agent mouse without clicking (e.g. to open a hover menu or tooltip)."""
    _check_xy(x, y)
    _xdo("mousemove", str(x), str(y))
    return f"mouse at ({x},{y})"


@mcp.tool()
def drag(from_x: int, from_y: int, to_x: int, to_y: int, button: str = "left") -> str:
    """Press at (from_x, from_y), move to (to_x, to_y) in small steps, release."""
    for x, y in ((from_x, from_y), (to_x, to_y)):
        _check_xy(x, y)
    b = BUTTONS.get(button, "1")
    seq = ["mousemove", str(from_x), str(from_y), "sleep", "0.05", "mousedown", b]
    for i in range(1, 11):
        seq += ["mousemove", str(from_x + (to_x - from_x) * i // 10),
                str(from_y + (to_y - from_y) * i // 10), "sleep", "0.02"]
    seq += ["mouseup", b]
    _xdo(*seq)
    return f"dragged ({from_x},{from_y}) -> ({to_x},{to_y})"


@mcp.tool()
def scroll(x: int, y: int, direction: str = "down", amount: int = 3) -> str:
    """Scroll with the mouse wheel at (x, y). direction: up|down|left|right. amount = wheel clicks."""
    _check_xy(x, y)
    btn = {"up": "4", "down": "5", "left": "6", "right": "7"}.get(direction)
    if not btn:
        raise ToolError("direction must be up, down, left or right")
    _xdo("mousemove", str(x), str(y), "click", "--repeat", str(max(1, amount)), "--delay", "40", btn)
    return f"scrolled {direction} x{amount} at ({x},{y})"


@mcp.tool()
def type_text(text: str) -> str:
    """Type text into the focused window. Newlines are sent as Enter, tabs as Tab."""
    for i, line in enumerate(text.split("\n")):
        if i:
            _xdo("key", "Return")
        for j, part in enumerate(line.split("\t")):
            if j:
                _xdo("key", "Tab")
            if part:
                _xdo("type", "--delay", "12", "--", part)
    return f"typed {len(text)} characters"


@mcp.tool()
def key(keys: str) -> str:
    """Press keys or shortcuts in the focused window, e.g. 'Return', 'ctrl+s', 'alt+F4', 'ctrl+l Tab'.
    Space-separated combos are pressed in order. Names are X keysyms (Escape, BackSpace, Page_Down, F5...)."""
    _xdo("key", "--delay", "40", "--", *keys.split())
    return f"pressed {keys}"


@mcp.tool()
def wait(seconds: float = 1.0) -> str:
    """Wait for something to load (max 30 s), then take a screenshot to check."""
    time.sleep(max(0.0, min(seconds, 30.0)))
    return f"waited {seconds}s"


def _start_and_wait(ctl_args: list[str], wait_for_window: bool, timeout: float) -> str:
    """Start something via `agent-desktop run|browser ...` and wait for its first new window."""
    env = _agent_env()
    before = set(_visible_windows())
    r = subprocess.run([str(CTL), *ctl_args], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise ToolError((r.stderr or r.stdout).strip())
    m = re.search(r"started pid (\d+)", r.stdout)
    pid = int(m.group(1)) if m else None
    if not wait_for_window:
        return r.stdout.strip()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        new = [w for w in _visible_windows() if w not in before]
        if new:
            time.sleep(0.5)  # let it finish drawing
            return f"started pid {pid}; new window {new[-1]} {_xdo('getwindowname', new[-1], check=False)!r}"
        if pid and not Path(f"/proc/{pid}").exists():
            log = Path(env["AGENT_RUN_DIR"]) / "apps.log"
            tail = log.read_text(errors="replace").splitlines()[-5:] if log.exists() else []
            return f"process {pid} exited without opening a window. Last log lines:\n" + "\n".join(tail)
        time.sleep(0.25)
    return f"started pid {pid}, but no new window within {timeout}s (it may still be loading - take a screenshot)"


@mcp.tool()
def launch(command: str, wait_for_window: bool = True, timeout: float = 20.0) -> str:
    """Start a program on the agent desktop, e.g. 'xterm', 'gnome-text-editor notes.txt', 'xcalc'.
    Snap apps are handled automatically. Waits until a new window appears (unless wait_for_window=False).
    ~ and $HOME are expanded. For web pages prefer open_browser()."""
    argv = [os.path.expandvars(os.path.expanduser(a)) for a in shlex.split(command)]
    if not argv:
        raise ToolError("empty command")
    return _start_and_wait(["run", "--", *argv], wait_for_window, timeout)


@mcp.tool()
def open_browser(url: str = "about:blank", timeout: float = 30.0) -> str:
    """Open a web browser on the agent desktop with its OWN profile (the user's browser, cookies and
    logins are never touched). Uses Firefox, Chrome or Chromium, whichever is installed
    (override with AGENT_BROWSER). For another page in an open browser: key('ctrl+l'), type_text(url), key('Return')."""
    return _start_and_wait(["browser", url], True, timeout)


@mcp.tool()
def list_windows() -> str:
    """List visible windows on the agent desktop: id, title, app class, position and size."""
    rows = []
    for w in _visible_windows():
        name = _xdo("getwindowname", w, check=False)
        if not name:
            continue
        g = dict(line.split("=", 1) for line in _xdo("getwindowgeometry", "--shell", w, check=False).splitlines() if "=" in line)
        cls = subprocess.run(["xprop", "-id", w, "WM_CLASS"], env=_agent_env(), capture_output=True, text=True).stdout
        cls = cls.split("=", 1)[-1].strip().split(",")[-1].strip(' "\n') if "=" in cls else "?"
        rows.append(f"{w}\t{name!r}\tclass={cls}\tat ({g.get('X')},{g.get('Y')}) size {g.get('WIDTH')}x{g.get('HEIGHT')}")
    if not rows:
        return "no windows open"
    return f"active window: {_xdo('getactivewindow', check=False) or 'none'}\n" + "\n".join(rows)


@mcp.tool()
def focus_window(window: str) -> str:
    """Bring a window to the front and focus it. `window` is an id from list_windows, or part of its title/class."""
    wid = _resolve_window(window)
    _xdo("windowactivate", "--sync", wid)
    return f"focused {wid} {_xdo('getwindowname', wid, check=False)!r}"


@mcp.tool()
def close_window(window: str) -> str:
    """Politely close a window (like clicking its X; the app may ask to save). `window` is an id or part of its title/class."""
    wid = _resolve_window(window)
    _xdo("windowactivate", "--sync", wid)
    _xdo("key", "alt+F4")
    return f"sent close to {wid}"


@mcp.tool()
def desktop_status() -> str:
    """Show whether the agent desktop is running, its display and screen size. Starts it if needed."""
    _agent_env(fresh=True)
    return subprocess.run([str(CTL), "status"], capture_output=True, text=True).stdout


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()
