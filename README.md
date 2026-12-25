# agent-desktop

**Give your AI agent its own desktop on Linux, and keep yours.**

When an AI agent uses a GUI with "computer use", it takes over your mouse and keyboard, and you
can only watch. `agent-desktop` gives the agent a **second, invisible desktop on the same machine**,
with its own screen, mouse pointer, keyboard focus and clipboard. You keep working on your
monitor while the agent clicks and types on its own.

- **Not a virtual machine.** Same OS, same files, same CPU and RAM. Starts in under a second.
- **Works with Claude Code** (and any other [MCP](https://modelcontextprotocol.io) client) through 14 tools such as `screenshot`, `click` and `type_text`.
- **Watch it live or take over** in a window on your screen whenever you want.
- **One-command install** on Ubuntu/Debian.

```
                 same kernel · same files · same CPU / RAM
 ┌──────────────────────────────┐     ┌───────────────────────────────────┐
 │  YOUR desktop  (display :1)  │     │  AGENT desktop  (display :99)     │
 │  your monitor, mouse, apps   │     │  invisible 1280×800 screen        │
 │                              │     │  own mouse, keyboard, clipboard   │
 │  ┌────────────────────────┐  │ VNC │  own D-Bus (dialogs stay there)   │
 │  │ agent-desktop watch    │◄─┼─────┤  apps: browser, editor, terminal  │
 │  └────────────────────────┘  │     └───────────────▲───────────────────┘
 └──────────────────────────────┘                     │ MCP tools
                                       Claude Code / any MCP client
```

---

## Contents

- [Quick start](#quick-start)
- [How to work with it](#how-to-work-with-it)
- [MCP tools](#mcp-tools)
- [The `agent-desktop` command](#the-agent-desktop-command)
- [Configuration](#configuration)
- [Limitations](#limitations)
- [Security model](#security-model)
- [Troubleshooting](#troubleshooting)
- [Uninstall](#uninstall)
- [Contributing](#contributing) · [License](#license)

---

## Quick start

```bash
git clone https://github.com/OWNER/agent-desktop.git
cd agent-desktop
./install.sh
```

The installer:

1. installs the system packages with `apt` (asks for your sudo password once)
2. creates a Python environment in `.venv`
3. puts the `agent-desktop` command in `~/.local/bin`
4. registers the MCP server with Claude Code, if Claude Code is installed
5. runs a self-test on a temporary display

Then try it:

```bash
agent-desktop start            # start the agent's desktop
agent-desktop watch            # open a window on your screen that shows it (view-only)
agent-desktop run xcalc        # open an app there; your mouse stays yours
./examples/01_hello_desktop.sh # a 10-second demo
```

And with Claude Code (start a **new** session so it loads the server):

> Use the agent desktop to open https://example.com in the browser and tell me the page heading.

More prompts to try: [examples/05_claude_code_prompts.md](examples/05_claude_code_prompts.md).

<details>
<summary>Installer options</summary>

```
./install.sh --yes            no questions (CI, scripts)
./install.sh --no-apt         you install the system packages yourself
./install.sh --minimal        required packages only (no VNC viewer, no sample apps)
./install.sh --no-register    do not register with Claude Code
./install.sh --scope project  register for this project only (default: user = all projects)
./install.sh --uninstall      remove the command, MCP registration and .venv
```
</details>

### Requirements

| | |
|---|---|
| OS | Linux. The installer supports **Ubuntu 22.04 / 24.04** and Debian-based distros (apt). Other distros work if you install the packages yourself (see [Limitations](#limitations)). |
| Your session | X11 or Wayland (tested on Ubuntu 22.04 GNOME on X11) |
| Python | 3.10 or newer (the installer can fetch one with `uv` if yours is older) |
| Packages | `xvfb x11-utils x11-xserver-utils xdotool openbox dbus ffmpeg python3-venv`, optional `x11vnc xtightvncviewer xterm x11-apps pulseaudio-utils` |

---

## How to work with it

### 1. Give the agent a task

With Claude Code, just ask. Mentioning "the agent desktop" helps Claude choose these tools:

> On the agent desktop, open the calculator and compute 1234 × 5678 by clicking the buttons.

The desktop starts automatically on the first tool call. Claude works in a loop:
**screenshot → one action → screenshot to check**, using pixel coordinates from the screenshot.

### 2. Watch it, or take over

```bash
agent-desktop watch             # view-only: your clicks never reach the agent
agent-desktop watch --control   # your mouse/keyboard act on the agent desktop
```

Take over when the agent needs a human, for example to **log in to a website** or solve a CAPTCHA.
Close the viewer window and the agent continues. The viewer is an ordinary window, so you can
move it, minimise it or put it on a second monitor.

### 3. Browsers and logins

`open_browser` (MCP) and `agent-desktop browser URL` start Firefox, Chrome or Chromium with a
**separate profile** for the agent. It never touches your own browser, tabs, cookies or passwords.
The profile is kept between runs, so if you log in once with `watch --control`, the agent stays
logged in.

| Browser | Agent profile folder |
|---|---|
| Firefox / Chrome (deb) | `~/.local/share/agent-desktop/<browser>-profile` |
| Snap Firefox / Chromium | `~/snap/<name>/common/agent-desktop-profile` |

### 4. Files

The agent desktop uses **your filesystem**. Files the agent saves (downloads, documents) appear
in your home folder, and the agent can read your files. Tell the agent which folders it may
change. See [Security model](#security-model).

### 5. Stop it

```bash
agent-desktop stop      # closes every app on the agent desktop
```

### Without AI: scripts and tests

The same tools work from your own code, for GUI automation or testing:

```python
import asyncio, sys
sys.path.insert(0, "examples")
from agent_desktop_client import AgentDesktop

async def main():
    async with AgentDesktop() as d:
        await d.call("launch", command="xcalc")
        await d.call("type_text", text="6*7=")
        await d.screenshot("result.png")

asyncio.run(main())
```

Shell scripts can use `agent-desktop exec xdotool ...`. See [examples/](examples/) for runnable samples.

### Other MCP clients

Any MCP client that can start a stdio server works (Cursor, VS Code, Windsurf, Cline, your own):

```json
{
  "mcpServers": {
    "agent-desktop": {
      "command": "/path/to/agent-desktop/.venv/bin/python",
      "args": ["/path/to/agent-desktop/agent_desktop_mcp.py"]
    }
  }
}
```

The installer prints this snippet with your real paths.

---

## MCP tools

All coordinates are pixels of the agent screen (default 1280×800) and match the screenshot 1:1.

| Tool | Arguments | What it does |
|---|---|---|
| `screenshot` | | PNG of the agent desktop (with the mouse pointer) |
| `click` | `x, y, button=left, count=1` | Click; `count=2` double-clicks, `button=right` opens context menus |
| `move_mouse` | `x, y` | Move without clicking (hover menus, tooltips) |
| `drag` | `from_x, from_y, to_x, to_y` | Press, move in steps, release |
| `scroll` | `x, y, direction=down, amount=3` | Mouse wheel at a point: `up`, `down`, `left`, `right` |
| `type_text` | `text` | Type into the focused window. `\n` = Enter, `\t` = Tab. Unicode works (tested: Persian, Chinese, emoji). |
| `key` | `keys` | Shortcuts: `ctrl+s`, `alt+F4`, `Return`, `ctrl+l Tab` (space = one after another) |
| `wait` | `seconds=1` | Pause for loading (max 30 s) |
| `launch` | `command, wait_for_window=true, timeout=20` | Start a program there and wait for its window. Snap apps are handled. |
| `open_browser` | `url` | Browser with the agent's own profile |
| `list_windows` | | Window ids, titles, app class, position, size |
| `focus_window` | `window` | Bring to front by id, title or class |
| `close_window` | `window` | Close politely (the app may ask to save) |
| `desktop_status` | | Running? Display, size. Starts the desktop if needed. |

Errors come back as readable messages (e.g. `(5000,1) is outside the 1280x800 screen`), so the
agent can correct itself.

---

## The `agent-desktop` command

| Command | |
|---|---|
| `agent-desktop start` / `stop` / `restart` | Start or stop the desktop (stopping closes its apps) |
| `agent-desktop status` | What is running |
| `agent-desktop watch [--control]` | Viewer window on your screen |
| `agent-desktop view` | Only start the VNC server (`localhost:5999`), e.g. for Remmina |
| `agent-desktop run <cmd...>` | Open an app there: `agent-desktop run gnome-text-editor notes.txt` |
| `agent-desktop browser [url]` | Browser with the agent profile |
| `agent-desktop shot [file.png]` | Screenshot |
| `agent-desktop exec <cmd...>` | Run a command with the agent's environment: `agent-desktop exec xdotool key ctrl+s` |
| `agent-desktop env` | Print that environment (`DISPLAY`, `DBUS_SESSION_BUS_ADDRESS`, ...) |
| `agent-desktop logs [n]` | Last lines of every log |
| `agent-desktop doctor` | Check dependencies and state. Paste this into bug reports. |

---

## Configuration

Environment variables. They are read by both the command and the MCP server.

| Variable | Default | |
|---|---|---|
| `AGENT_DISPLAY_NUM` | `99` | Display number: the agent desktop is `:99` |
| `AGENT_GEOMETRY` | `1280x800` | Screen size. Keep it modest: larger screenshots cost more tokens and make clicks less precise. |
| `AGENT_VNC_PORT` | `5900 + display` | VNC port, bound to localhost only |
| `AGENT_BROWSER` | first found | `firefox`, `google-chrome`, `chromium`, ... |
| `AGENT_BG_COLOR` | `#2b3a4a` | Desktop background colour |

MCP clients usually start servers with a **trimmed environment**, so set these variables in the
client's config rather than in your shell:

```bash
claude mcp add -s user agent-desktop -e AGENT_GEOMETRY=1024x768 -- /path/.venv/bin/python /path/agent_desktop_mcp.py
```

**Several agents at once:** give each its own display number. See
[examples/04_two_desktops.sh](examples/04_two_desktops.sh).

```bash
claude mcp add agent-desktop-2 -e AGENT_DISPLAY_NUM=98 -- /path/.venv/bin/python /path/agent_desktop_mcp.py
```

---

## Limitations

Please read these before relying on it.

**Platform**
- **Linux only.** macOS and Windows have no equivalent of a second X server. The installer
  supports **apt-based distros** (Ubuntu, Debian, Mint, Pop!_OS). On Fedora, Arch and others,
  install the packages yourself and run `./install.sh --no-apt`. This works in principle but is untested.
- Tested on **Ubuntu 22.04 (GNOME, X11 session)** and in CI on Ubuntu 22.04 / 24.04 (headless).
  A **Wayland** user session should work, because the agent desktop is independent and the viewer
  runs through XWayland, but it has not been tested yet. Reports are welcome.
- The agent desktop itself is **X11**. Nearly every GTK, Qt, Electron and Java app supports X11. Apps
  that run only on Wayland will not start there.

**Not a sandbox**
- The agent runs **as you**: same files, same network, same permissions. It can read, change or
  delete your files. The separation covers *screen and input*, not security. For untrusted tasks,
  use a separate Linux user or a container (see [Security model](#security-model)).

**AI clients**
- Works with **any MCP client**, not just Claude. The installer only auto-registers **Claude Code**;
  other clients need the JSON snippet above. Claude Desktop has no official Linux build.
- The agent sees pixels only. There is no accessibility tree or OCR, so results depend on how
  well the model reads screenshots.

**Apps**
- **No GPU acceleration.** Graphics are rendered by the CPU, so WebGL, 3D apps and video are slow.
- **Apps that allow only one copy** may attach to the copy already open on *your* screen, through
  a channel other than D-Bus. Firefox and Chrome are handled by `open_browser`. For others, use their
  new-instance flag, e.g. `code --user-data-dir ~/.agent-vscode --new-window`.
- **Snap apps** work: they are started in the systemd scope that snapd needs. A snap can only read its
  own folder under `~/snap/<name>/` and your non-hidden files. **Flatpak** apps are untested.
- **Separate clipboard**: copy/paste between your desktop and the agent's does not work (by design).
- **Sound** from agent apps goes to a silent sink (when PulseAudio/PipeWire is available). There is no microphone.
- The screen size is fixed while the desktop runs. Change `AGENT_GEOMETRY` and restart.
- Typing uses `xdotool`, which handles Unicode by remapping a spare key. Some apps (some games,
  remote-desktop clients, older Java apps) may drop characters. If so, paste or use another input method.

**Viewer**
- The VNC server has **no password** and listens on localhost only. Other users logged in to the
  *same machine* could connect to it. Don't use it on shared multi-user machines without adding a password.

---

## Security model

What `agent-desktop` separates:

| | Separate from yours? |
|---|---|
| Screen, mouse pointer, keyboard focus | ✅ own X server |
| Clipboard | ✅ |
| Dialogs, notifications, portals | ✅ own D-Bus session, started with the agent's environment |
| Saved passwords (GNOME Keyring / Secret Service) | ✅ not reachable from the agent desktop |
| Browser profile (cookies, logins, history) | ✅ when opened with `open_browser` / `agent-desktop browser` |
| Speakers | ✅ silent sink |
| Files, network, processes, user permissions | ❌ **shared**: same user account |

For stronger isolation, run the agent under a **separate Linux user** that has no access to your
home folder, or in a container. See [SECURITY.md](SECURITY.md) for details and how to report a
vulnerability.

---

## Troubleshooting

Start with `agent-desktop doctor`. It lists missing tools and the state of every component.

| Problem | Fix |
|---|---|
| Claude doesn't use the tools | Start a **new** Claude Code session after installing. Check with `/mcp`. Say "agent desktop" in the prompt. |
| `/mcp` shows the server as failed | Run `.venv/bin/python tests/mcp_call.py --list` in the repo to see the error. |
| `display :99 is already used` | Something else uses `:99`. Set another number: `AGENT_DISPLAY_NUM=98`. |
| An app window never appears | `agent-desktop logs`. Some apps need 5-20 s on first start. If an app only opens on *your* screen, it is a single-instance app (see Limitations). |
| Snap app: "cannot run snap applications" | Update to the latest version. Snap apps are wrapped in a systemd scope; `systemd-run` must exist. |
| Firefox: "profile cannot be loaded" | For snap Firefox the profile must be under `~/snap/firefox/common/`. Use `open_browser`, which handles it. |
| Clicks land in the wrong place | Use coordinates from a **fresh** screenshot. Keep `AGENT_GEOMETRY` small (1280×800 or 1024×768). |
| Windows "disappeared" | Use `list_windows`. A window may be minimised; `focus_window` brings it back. |
| Viewer: "no VNC viewer found" | `sudo apt install xtightvncviewer`, or connect Remmina to `localhost:5999` after `agent-desktop view`. |
| `agent-desktop: command not found` | Add `~/.local/bin` to `PATH`, or use `./bin/agent-desktop`. |

Still stuck? [Open an issue](../../issues/new/choose) with the output of `agent-desktop doctor`.

---

## Uninstall

```bash
./install.sh --uninstall
```

This removes the command link, the Claude Code registration and `.venv`. System packages and the
agent's browser profiles are kept (the uninstaller prints where they are).

---

## Contributing

Bug reports, distro test reports and pull requests are very welcome. See
[CONTRIBUTING.md](CONTRIBUTING.md). How it works internally, and why each design choice was made:
[docs/architecture.md](docs/architecture.md).

## License

[MIT](LICENSE)
