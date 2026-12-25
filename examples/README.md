# Examples

Run them from the repository root after `./install.sh`. Output (screenshots, files) goes to
`examples/output/`. Add `agent-desktop watch` in another terminal to see what happens live.

| # | File | What it shows | Needs |
|---|------|---------------|-------|
| 1 | [`01_hello_desktop.sh`](01_hello_desktop.sh) | The desktop with plain shell commands: open a calculator, type `12+30=`, screenshot. Your mouse does not move. | `xcalc` |
| 2 | [`02_mcp_basics.py`](02_mcp_basics.py) | Drive it through **MCP** like an AI agent: open a terminal, write a file, verify it on disk. Prints `PASS`. | `xterm` (or gnome-terminal) |
| 3 | [`03_browser.py`](03_browser.py) | A browser with its **own profile**: open a page, navigate with the keyboard, screenshots. | Firefox / Chrome / Chromium, internet |
| 4 | [`04_two_desktops.sh`](04_two_desktops.sh) | Two **new** desktops `:95` and `:96` at once (own size, colour, mouse, VNC port), separate from your main `:99`. Watch them with `--watch` or `AGENT_DISPLAY_NUM=95 agent-desktop watch`. | `xclock` |
| 5 | [`05_claude_code_prompts.md`](05_claude_code_prompts.md) | Ready-made prompts to try with Claude Code. | Claude Code |

```bash
./examples/01_hello_desktop.sh --watch
.venv/bin/python examples/02_mcp_basics.py
.venv/bin/python examples/03_browser.py
./examples/04_two_desktops.sh --watch      # opens a viewer per desktop
```

## Write your own

[`agent_desktop_client.py`](agent_desktop_client.py) starts the MCP server for you:

```python
import asyncio, sys
sys.path.insert(0, "examples")
from agent_desktop_client import AgentDesktop

async def main():
    async with AgentDesktop() as d:
        print(await d.call("launch", command="xcalc"))
        await d.call("type_text", text="6*7=")
        await d.screenshot("examples/output/mine.png")

asyncio.run(main())
```

Tool names and arguments are listed in the main [README](../README.md#mcp-tools).
