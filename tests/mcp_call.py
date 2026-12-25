#!/usr/bin/env python3
"""Drive the agent-desktop MCP server over stdio, like Claude Code does.

usage: mcp_call.py [--out DIR] TOOL '{"arg": 1}' [TOOL '{...}' ...]
       mcp_call.py --list
Screenshots are written to DIR/shot_N.png.
"""
import asyncio
import base64
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parent.parent

async def main(argv):
    out = Path("/tmp")
    if argv[:1] == ["--out"]:
        out, argv = Path(argv[1]), argv[2:]
    params = StdioServerParameters(command=str(ROOT / ".venv/bin/python"),
                                   args=[str(ROOT / "agent_desktop_mcp.py")],
                                   env=dict(os.environ))  # pass AGENT_* settings through
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        if argv == ["--list"]:
            for t in (await s.list_tools()).tools:
                print(f"{t.name}: {(t.description or '').splitlines()[0]}")
            return
        n = 0
        for name, args in zip(argv[::2], argv[1::2], strict=False):
            res = await s.call_tool(name, json.loads(args))
            for c in res.content:
                if c.type == "image":
                    n += 1
                    p = out / f"shot_{n}.png"
                    p.write_bytes(base64.b64decode(c.data))
                    print(f"{name} -> image {p}")
                else:
                    print(f"{name} -> {'ERROR ' if res.is_error else ''}{c.text}")

asyncio.run(main(sys.argv[1:]))
