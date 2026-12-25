# Contributing to agent-desktop

Thanks for helping! There are many ways to contribute, and most need no coding at all:

- **Report a bug.** Something doesn't work as the README says.
- **Report a test on your setup.** "Works on Fedora 41 / KDE Wayland" is very useful, because we can
  only test a few setups ourselves.
- **Improve the docs.** If something confused you, it will confuse others.
- **Suggest or build a feature.** New tools, distro support, better defaults.

## Reporting a bug

1. Check the [Troubleshooting](README.md#troubleshooting) table and the existing issues.
2. Run `agent-desktop doctor` and `agent-desktop logs 50`.
3. [Open a bug report](../../issues/new?template=bug_report.yml) and fill in the form:
   - what you did, what you expected, what happened
   - the **doctor** output (distro, session type, tool versions)
   - logs, and the MCP error message if a tool call failed
   - the app involved, with version and how it's installed (deb / snap / flatpak)

**Remove private data** (usernames, paths, URLs, screenshots of your screen) before posting.
Security problems go through private reporting instead; see [SECURITY.md](SECURITY.md).

### A good bug report

> **What happened:** `open_browser` returns "no new window within 30s" with Chromium (snap) on
> Ubuntu 24.04. **Steps:** `agent-desktop start`, then `agent-desktop browser https://example.com`.
> **Doctor:** (pasted) **Logs:** `apps.log` shows `cannot open display`.

## Suggesting a feature

[Open a feature request](../../issues/new?template=feature_request.yml). Start from the problem
("my agent can't ..."), not only the solution. For bigger changes, please discuss in an issue
before writing a lot of code.

## Development setup

```bash
git clone https://github.com/OWNER/agent-desktop.git
cd agent-desktop
./install.sh --no-register        # deps + .venv, without touching your Claude Code config
```

Everything runs from the checkout, with no build step. Edit `bin/agent-desktop` or
`agent_desktop_mcp.py` and run it again.

Useful while developing:

```bash
agent-desktop watch                                      # see what happens
.venv/bin/python tests/mcp_call.py --list                # list MCP tools
.venv/bin/python tests/mcp_call.py --out /tmp \          # call tools by hand
    launch '{"command":"xcalc"}' screenshot '{}'
AGENT_DISPLAY_NUM=97 agent-desktop start                 # a second desktop, so you don't disturb your main one
```

To test the server inside Claude Code without changing your global setup:

```bash
claude mcp add -s local agent-desktop-dev -- "$PWD/.venv/bin/python" "$PWD/agent_desktop_mcp.py"
```

After you edit the server, run `/mcp` in Claude Code and reconnect so it picks up the changes.

Read [docs/architecture.md](docs/architecture.md) before changing how the desktop starts. Several
lines that look unnecessary fix real bugs (D-Bus environment, keyring, openbox desktops, snap scopes).

## Before you open a pull request

Run the same checks as CI:

```bash
.venv/bin/python tests/smoke_test.py                             # end-to-end, on a spare display
shellcheck -S warning bin/agent-desktop install.sh examples/*.sh # sudo apt install shellcheck  (or: uvx --from shellcheck-py shellcheck)
uvx ruff check agent_desktop_mcp.py tests examples               # Python lint (settings in pyproject.toml)
```

and, if you touched them, run the examples (`examples/README.md`).

### Pull request guidelines

- **One change per PR**, with a clear title ("Add `get_clipboard` tool", "Fix snap Chromium profile path").
- **Explain how you tested it**: distro, session type (X11/Wayland), what you ran.
- **Update docs** when behaviour changes: the README tool/command tables, docstrings, `docs/architecture.md`.
- **Add a line to `CHANGELOG.md`** under "Unreleased".
- **Keep the safety guarantees.** Nothing may send input to, open windows on, or read from the user's
  real display, D-Bus session or keyring. The smoke test checks some of this; reviewers check the rest.
- New MCP tools: docstrings are read by the model, so make them precise. Raise `ToolError` with an
  actionable message, and add a smoke-test check (see "Adding a tool" in the architecture doc).

### Code style

- **Bash:** `set -euo pipefail`, quote variables, keep `shellcheck -S warning` clean, put helpers at the top.
- **Python:** 3.10+, type hints, `ruff` clean, standard library plus `mcp` only (ask before adding dependencies).
- Comments explain **why**, not what.
- Commit messages: imperative mood, short first line ("Fix scroll switching openbox desktops").

## Ideas we would love help with

- Testing and fixes for **Fedora / Arch / openSUSE** (package names for `install.sh`)
- **Wayland** user sessions: confirm `watch` works, document any problems
- **Flatpak** apps on the agent desktop
- A **password option** for the VNC viewer
- **Clipboard tools** (`get_clipboard` / `set_clipboard`) for the agent desktop
- An optional **"separate Linux user" mode** in the installer for real file isolation
- GPU acceleration (e.g. Xorg with the dummy driver, or a spare GPU) for WebGL-heavy tasks

## Code of conduct

Be kind and assume good intent. Harassment or personal attacks are not tolerated. Maintainers may
remove comments or block users who don't follow this.

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
