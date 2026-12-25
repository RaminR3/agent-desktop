"""Tiny helper to drive the agent-desktop MCP server from your own Python code.

It starts the server over stdio exactly like Claude Code does, so the examples
exercise the same path an AI agent uses.

    async with AgentDesktop() as d:
        print(await d.call("launch", command="xcalc"))
        await d.screenshot("calc.png")
"""
from __future__ import annotations

import base64
import os
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "examples" / "output"


class ToolFailed(RuntimeError):
    pass


class AgentDesktop:
    def __init__(self, env: dict[str, str] | None = None):
        self._params = StdioServerParameters(
            command=str(ROOT / ".venv" / "bin" / "python"),
            args=[str(ROOT / "agent_desktop_mcp.py")],
            env=env if env is not None else dict(os.environ),  # pass AGENT_* settings through
        )
        self._stack = AsyncExitStack()
        self.session: ClientSession | None = None

    async def __aenter__(self) -> "AgentDesktop":
        read, write = await self._stack.enter_async_context(stdio_client(self._params))
        self.session = await self._stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        return self

    async def __aexit__(self, *exc) -> None:
        await self._stack.aclose()

    async def tools(self) -> list[str]:
        return [t.name for t in (await self.session.list_tools()).tools]

    async def call(self, tool: str, **args) -> str:
        """Call a tool and return its text result (raises ToolFailed on errors)."""
        res = await self.session.call_tool(tool, args)
        text = "\n".join(c.text for c in res.content if c.type == "text")
        if res.is_error:
            raise ToolFailed(text)
        return text

    async def screenshot(self, path: str | Path) -> Path:
        """Save a screenshot of the agent desktop and return its path."""
        res = await self.session.call_tool("screenshot", {})
        img = next((c for c in res.content if c.type == "image"), None)
        if res.is_error or img is None:
            raise ToolFailed("\n".join(c.text for c in res.content if c.type == "text"))
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(img.data))
        return path
