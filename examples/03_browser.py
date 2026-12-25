#!/usr/bin/env python3
"""Example 3 - a web browser on the agent desktop (needs internet).

Opens example.com in a browser with its own profile (your browser, cookies and logins are
not touched), then navigates to another page with the keyboard, saving screenshots.

    .venv/bin/python examples/03_browser.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_desktop_client import OUTPUT, AgentDesktop  # noqa: E402


async def main() -> int:
    async with AgentDesktop() as d:
        print(await d.call("open_browser", url="https://example.com"))
        await d.call("wait", seconds=3)
        print("screenshot:", await d.screenshot(OUTPUT / "03_example_com.png"))

        # navigate like a person would: focus the address bar, type, Enter
        await d.call("key", keys="ctrl+l")
        await d.call("type_text", text="https://www.wikipedia.org\n")
        await d.call("wait", seconds=4)
        print("screenshot:", await d.screenshot(OUTPUT / "03_wikipedia.png"))
        print(await d.call("list_windows"))
    print("\nThe browser stays open on the agent desktop (agent-desktop watch to see it).")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
