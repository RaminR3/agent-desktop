# How agent-desktop works

This page is for contributors. It explains the moving parts and, more importantly, **why** each
non-obvious choice was made. Most of them fix a real bug that is easy to bring back.

## Files

```
bin/agent-desktop        bash: starts/stops the desktop, viewer, launching apps, doctor
agent_desktop_mcp.py     python: MCP server (stdio), one tool = a few xdotool/ffmpeg calls
install.sh               installer / uninstaller
requirements.txt         Python deps (mcp 2.x)
tests/smoke_test.py      end-to-end test on a spare display (CI runs it)
tests/mcp_call.py        call MCP tools from the command line (debugging)
examples/                runnable samples + agent_desktop_client.py helper
docs/                    this page
```

The bash script is the **single source of truth** for the desktop's state. The MCP server never
duplicates that logic. It runs `agent-desktop ensure`, which starts the desktop if needed and
prints the agent environment (`DISPLAY`, `DBUS_SESSION_BUS_ADDRESS`, ...), then runs tools with
that environment.

## Components of one desktop

```
agent-desktop start
 ├─ Xvfb :99 -screen 0 1280x800x24 -nolisten tcp -noreset     the screen, mouse and keyboard
 ├─ dbus-daemon (private session bus, curated services)        dialogs, portals, single-instance apps
 ├─ pactl null sink (optional)                                 silence
 ├─ openbox (one virtual desktop)                              title bars, focus, stacking
 └─ x11vnc -localhost  +  xtightvncviewer -viewonly            only when you run `watch`
```

Runtime state lives in `$XDG_RUNTIME_DIR/agent-desktop/<display>/`, usually
`/run/user/<uid>/agent-desktop/99/`:

```
env              KEY=value lines the MCP server and `exec`/`run` use
*.pid            "<pid> <process start time>" per component
*.log            Xvfb, openbox, x11vnc, viewer and apps.log (everything started with run/launch)
dbus/            session.conf + symlinks of allowed D-Bus services
openbox-rc.xml   openbox config with one desktop
```

## Design decisions (and the bugs behind them)

### `Xvfb -noreset`
Without it, the X server *resets* when its last client disconnects, which wipes the background and
other root-window state. The agent desktop must stay stable between tool calls, even when no app is
open for a moment.

### Wait until openbox owns the screen
Windows mapped while openbox is still starting stay **unmapped** (invisible) forever. `start` waits
for `_NET_SUPPORTING_WM_CHECK` on the root window before it returns.

### A private D-Bus, started with the agent's environment
GTK/GNOME apps find "the session" through D-Bus. On *your* bus, a second `gedit` just opens a
window in your running gedit, **on your screen**. So each desktop has its own `dbus-daemon`.

Services that the bus starts on demand (xdg-desktop-portal, gvfs, file choosers) **inherit the
environment of `dbus-daemon`**. If it is started from your shell, they inherit `DISPLAY=:1` and
`XDG_CURRENT_DESKTOP=GNOME`, so a "Save as" dialog requested by the agent could open **on your
monitor**. `dbus-daemon` is therefore started with `DISPLAY=:99`, `XDG_CURRENT_DESKTOP=openbox`
and no `WAYLAND_DISPLAY`. `tests/smoke_test.py` checks the separation.

### No keyring on the agent bus
The portal auto-starts `gnome-keyring-daemon` (`org.freedesktop.secrets`) on the private bus. A
second keyring conflicts with yours and **hangs app start-up for 25 s** (the D-Bus timeout). Also,
the agent should not reach your saved passwords. The bus config uses a `<servicedir>` with symlinks
to every system service **except** the keyring and the Secret portal. App start went from 25 s to
under 1 s.

### One openbox desktop
Openbox switches virtual desktops when you scroll on the background. An agent that scrolls a
little outside a window would see **every window vanish**. The generated `openbox-rc.xml` sets
`<number>1</number>`.

### Snap apps: a pre-made systemd scope
snapd refuses to start an app unless it can move it into a `snap.<name>.<app>-<uuid>.scope`, and
it asks systemd for that **over the session bus**. On the agent desktop that is our private bus,
where systemd isn't present, so snaps fail with *"cannot run snap applications … cannot track
application process"*. `build_launch` creates the scope itself with
`systemd-run --user --scope --unit=snap.<name>.<app>-<uuid>.scope` (talking to your user bus), then
starts the app with the agent bus. Snaps also cannot read hidden folders in `$HOME`, so their
browser profiles live in `~/snap/<name>/common/`.

### PID files with start times
After a crash or reboot, a stale PID can belong to an unrelated process. Each pid file stores the
process start time (field 22 of `/proc/<pid>/stat`) and `alive` compares both. The runtime folder is
on a tmpfs, so it is empty after a reboot anyway.

### Don't trust the MCP client's environment
MCP clients start servers with a **trimmed environment**: often no `XDG_RUNTIME_DIR` and none of the
user's custom variables. The script falls back to `/run/user/<uid>`. Settings such as
`AGENT_DISPLAY_NUM` must be passed in the client config (`claude mcp add -e ...`). The Python test
helpers pass the full environment on purpose.

### The MCP env cache checks Xvfb
The server caches the agent environment, but checks on every call that the Xvfb process it knows
is still the same process (PID **and** start time). If the desktop was stopped or crashed, the next
call restarts it and does not fail with "cannot open display".

### `ToolError` for every expected failure
MCP SDK 2.x hides the message of unexpected exceptions ("Error executing tool click"). Errors the
agent can act on (outside the screen, no such window, command not found) are raised as `ToolError`,
so the model sees the reason and can correct itself.

### Typing: newlines and tabs are keys
`xdotool type` drops `\n` in some versions. `type_text` splits the text and sends `Return` / `Tab`
as key presses.

## Adding a tool

1. Add a function decorated with `@mcp.tool()` in `agent_desktop_mcp.py`. The docstring is what the
   model reads, so say what it does, the units and an example.
2. Validate inputs and raise `ToolError("...")` with a message that tells the agent what to do.
3. Use `_xdo(...)` for X input and `_agent_env()` for anything you start.
4. Add it to `EXPECTED_TOOLS` and add a check in `tests/smoke_test.py`.
5. Document it in the README tool table and in `CHANGELOG.md`.
