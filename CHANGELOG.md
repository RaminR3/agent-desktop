# Changelog

All notable changes are listed here. Versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-25

First public release.

- `agent-desktop` command: start/stop a headless desktop (Xvfb + openbox) on its own display,
  watch it through VNC, take screenshots, open apps and browsers there, `doctor` for diagnostics.
- MCP server with 14 tools: `screenshot`, `click`, `move_mouse`, `drag`, `scroll`, `type_text`, `key`,
  `wait`, `launch`, `open_browser`, `list_windows`, `focus_window`, `close_window`, `desktop_status`.
- Private D-Bus session per desktop, started with the agent's environment, so dialogs and portals
  open on the agent desktop, never on yours. The keyring is not reachable from the agent desktop.
- Snap apps (e.g. Ubuntu's Firefox) work on the agent desktop.
- Several desktops side by side (`AGENT_DISPLAY_NUM`).
- Automated installer with Claude Code registration and self-test; examples; smoke test; CI.
