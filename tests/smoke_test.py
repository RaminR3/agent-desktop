#!/usr/bin/env python3
"""End-to-end smoke test for agent-desktop. Runs on a spare display (:90-:98), never yours.

    .venv/bin/python tests/smoke_test.py          # exit code 0 = all passed

Used by CI and by contributors before opening a pull request.
"""
from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "examples"))
from agent_desktop_client import AgentDesktop, ToolFailed  # noqa: E402

CTL = str(ROOT / "bin" / "agent-desktop")
EXPECTED_TOOLS = {
    "screenshot", "click", "move_mouse", "drag", "scroll", "type_text", "key", "wait",
    "launch", "open_browser", "list_windows", "focus_window", "close_window", "desktop_status",
}
results: list[tuple[str, bool, str]] = []
AGENT_X, AGENT_Y = 63, 57  # an unusual spot for the agent's pointer
# terminal used for typing tests: xterm (installed by install.sh), else gnome-terminal
TERM_CMD, TERM_KEY = ("xterm", "xterm") if shutil.which("xterm") else ("gnome-terminal --wait", "gnome-terminal")


def free_display() -> str:
    for n in range(90, 99):
        if not Path(f"/tmp/.X11-unix/X{n}").exists() and not Path(f"/tmp/.X{n}-lock").exists():
            return str(n)
    raise SystemExit("no free display number between :90 and :98")


NUM = os.environ.get("AGENT_DISPLAY_NUM") or free_display()
ENV = {**os.environ, "AGENT_DISPLAY_NUM": NUM}


def ctl(*args: str, check: bool = True) -> str:
    r = subprocess.run([CTL, *args], env=ENV, capture_output=True, text=True, timeout=60)
    if check and r.returncode != 0:
        raise AssertionError(f"agent-desktop {' '.join(args)} failed: {r.stderr or r.stdout}")
    return r.stdout


def agent_env() -> dict[str, str]:
    return dict(line.split("=", 1) for line in ctl("env").splitlines() if "=" in line)


def check(name: str):
    def deco(fn):
        async def run(*a):
            try:
                detail = await fn(*a) if asyncio.iscoroutinefunction(fn) else fn(*a)
                results.append((name, True, detail or ""))
                print(f"  PASS  {name}" + (f"  ({detail})" if detail else ""))
            except Exception as e:  # noqa: BLE001
                results.append((name, False, str(e)))
                print(f"  FAIL  {name}: {e}")
                if os.environ.get("VERBOSE"):
                    traceback.print_exc()
        return run
    return deco


# ------------------------------------------------------------------ checks
@check("desktop starts")
def t_start():
    ctl("start")
    out = ctl("status")
    assert "xvfb    running" in out and "wm      running" in out, out
    return f":{NUM}"


@check("agent display is not your display")
def t_display():
    e = agent_env()
    assert e["DISPLAY"] == f":{NUM}", e["DISPLAY"]
    assert e["DISPLAY"] != os.environ.get("DISPLAY"), "agent uses your DISPLAY!"
    return f"agent {e['DISPLAY']}, you {os.environ.get('DISPLAY', 'none')}"


@check("agent has its own D-Bus without keyring")
def t_dbus():
    e = agent_env()
    assert e["DBUS_SESSION_BUS_ADDRESS"] != os.environ.get("DBUS_SESSION_BUS_ADDRESS"), "shared session bus!"
    r = subprocess.run(
        ["dbus-send", "--session", "--print-reply", "--dest=org.freedesktop.secrets",
         "/org/freedesktop/secrets", "org.freedesktop.DBus.Peer.Ping"],
        env={**os.environ, **e}, capture_output=True, text=True, timeout=30)
    assert r.returncode != 0 and "ServiceUnknown" in r.stderr, f"keyring reachable: {r.stdout}{r.stderr}"
    return "keyring -> ServiceUnknown"


async def t_mcp(d: AgentDesktop, user_mouse_before: str | None):
    @check("MCP server lists all tools")
    async def tools():
        got = set(await d.tools())
        missing = EXPECTED_TOOLS - got
        assert not missing, f"missing {missing}"
        return f"{len(got)} tools"

    @check("screenshot returns a PNG of the right size")
    async def shot():
        p = await d.screenshot(Path(tempfile.mkdtemp()) / "s.png")
        data = p.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
        w, h = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        assert f"{w}x{h}" == os.environ.get("AGENT_GEOMETRY", "1280x800"), f"{w}x{h}"
        return f"{w}x{h}, {len(data)} bytes"

    @check("launch + type_text + file on shared disk")
    async def typing():
        if not shutil.which(TERM_CMD.split()[0]):
            raise AssertionError("no terminal: sudo apt install xterm")
        target = Path(tempfile.mkdtemp()) / "agent.txt"
        out = await d.call("launch", command=TERM_CMD)
        assert "new window" in out, out
        await d.call("type_text", text=f"printf 'line1\\tok\\n' > {target}\n")
        for _ in range(20):
            if target.exists() and target.read_text() == "line1\tok\n":
                break
            time.sleep(0.2)
        assert target.exists(), "file not written"
        assert target.read_text() == "line1\tok\n", repr(target.read_text())
        return str(target)

    @check("mouse actions")
    async def mouse():
        await d.call("click", x=640, y=400)
        await d.call("move_mouse", x=10, y=20)
        await d.call("scroll", x=100, y=100, direction="down", amount=1)
        await d.call("drag", from_x=50, from_y=50, to_x=AGENT_X, to_y=AGENT_Y)
        loc = ctl("exec", "xdotool", "getmouselocation")
        assert f"x:{AGENT_X} y:{AGENT_Y}" in loc, loc
        return loc.split(" screen")[0]

    @check("list/focus/close windows")
    async def windows():
        lst = await d.call("list_windows")
        assert TERM_KEY in lst.lower(), lst
        await d.call("focus_window", window=TERM_KEY)
        await d.call("type_text", text="exit\n")
        for _ in range(20):
            if TERM_KEY not in (await d.call("list_windows")).lower():
                return f"{TERM_KEY} closed"
            time.sleep(0.2)
        raise AssertionError(f"{TERM_KEY} still open")

    @check("errors reach the agent with a clear message")
    async def errors():
        for tool, args, needle in [
            ("click", {"x": 99999, "y": 1}, "outside"),
            ("launch", {"command": "no-such-program-xyz"}, "not found"),
            ("focus_window", {"window": "no-such-window-xyz"}, "no visible window"),
        ]:
            try:
                await d.call(tool, **args)
            except ToolFailed as e:
                assert needle in str(e), f"{tool}: {e}"
            else:
                raise AssertionError(f"{tool} did not fail")
        return "3 errors ok"

    @check("your mouse is not moved by the agent")
    async def mine():
        # You may be using your mouse during the test, so "unchanged" is not required. What must
        # never happen is your pointer landing where the agent just put its own pointer.
        if user_mouse_before is None:
            return "skipped (no DISPLAY)"
        await d.call("move_mouse", x=AGENT_X, y=AGENT_Y)
        time.sleep(0.2)
        now = your_mouse()
        assert now != f"x:{AGENT_X} y:{AGENT_Y}", f"your pointer followed the agent to {now}"
        return f"yours {now}, agent's x:{AGENT_X} y:{AGENT_Y}"

    @check("desktop auto-starts again after a crash")
    async def restart():
        ctl("stop")
        p = await d.screenshot(Path(tempfile.mkdtemp()) / "s.png")
        assert p.stat().st_size > 0
        assert "xvfb    running" in ctl("status"), "not restarted"
        return "restarted on first tool call"

    for t in (tools, shot, typing, mouse, windows, errors, mine, restart):
        await t()


def your_mouse() -> str | None:
    if not os.environ.get("DISPLAY") or not shutil.which("xdotool"):
        return None
    r = subprocess.run(["xdotool", "getmouselocation"], capture_output=True, text=True)
    return r.stdout.split(" screen")[0] if r.returncode == 0 else None


@check("stop leaves nothing running")
def t_stop():
    ctl("stop")
    assert ctl("status", check=False).count("stopped") == 5
    time.sleep(0.3)
    r = subprocess.run(["pgrep", "-f", f"Xvfb :{NUM} "], capture_output=True, text=True)
    assert r.returncode != 0, f"Xvfb still running: {r.stdout}"
    return "all stopped"


async def main() -> int:
    print(f"agent-desktop smoke test on display :{NUM}")
    before = your_mouse()
    try:
        await t_start()
        await t_display()
        await t_dbus()
        async with AgentDesktop(env=ENV) as d:
            await t_mcp(d, before)
    finally:
        await t_stop()
    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
