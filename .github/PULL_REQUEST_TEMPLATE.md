## What does this change?

<!-- One or two sentences. Link the issue: "Fixes #123". -->

## How did you test it?

<!-- Which distro / session type? What did you run? -->

- [ ] `.venv/bin/python tests/smoke_test.py` passes
- [ ] `shellcheck -S warning bin/agent-desktop install.sh examples/*.sh` is clean
- [ ] `uvx ruff check agent_desktop_mcp.py tests examples` is clean
- [ ] I tried it by hand (`agent-desktop watch` shows the expected result)

## Checklist

- [ ] Docs updated (README / docs/ / tool docstrings) if behaviour changed
- [ ] `CHANGELOG.md` has a line under "Unreleased"
- [ ] Nothing here can make the agent act on the user's real display, D-Bus or keyring
