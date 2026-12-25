#!/usr/bin/env python3
"""Example 2 - drive the desktop through MCP, the same way an AI agent does.

Opens a terminal on the agent desktop, types a command that writes a file, checks the
file on disk (the filesystem is shared), takes screenshots and closes the terminal.

    .venv/bin/python examples/02_mcp_basics.py
"""
import asyncio
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_desktop_client import OUTPUT, AgentDesktop  # noqa: E402


async def main() -> int:
    target = OUTPUT / "02_written_by_agent.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)

    async with AgentDesktop() as d:
        print("tools:", ", ".join(await d.tools()))
        print(await d.call("desktop_status"))

        if shutil.which("xterm"):
            terminal = "xterm -fa Monospace -fs 12 -geometry 100x30"
        elif shutil.which("gnome-terminal"):
            terminal = "gnome-terminal --wait"
        else:
            print("no terminal found: sudo apt install xterm", file=sys.stderr)
            return 1
        print(await d.call("launch", command=terminal))
        await d.call("type_text", text=f"echo 'hello from the agent desktop' > {target}\n")
        await d.call("type_text", text=f"ls -l {target.parent} | tail -3\n")
        time.sleep(0.5)
        print("screenshot:", await d.screenshot(OUTPUT / "02_terminal.png"))
        print(await d.call("list_windows"))
        await d.call("type_text", text="exit\n")  # close the terminal

    if target.exists() and "hello from the agent desktop" in target.read_text():
        print(f"\nPASS - the agent wrote {target}")
        return 0
    print(f"\nFAIL - {target} was not written", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
