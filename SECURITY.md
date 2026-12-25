# Security

## What agent-desktop protects, and what it does not

agent-desktop separates **screen and input**: the agent gets its own X display, mouse, keyboard
focus, clipboard and D-Bus session, so it cannot click or type on your desktop and its dialogs
cannot appear there. It also keeps your **keyring** (saved passwords) unreachable from the agent
desktop, and gives browsers a separate profile.

It is **not a sandbox**. The agent's apps run as your user, with your files, network and
permissions. A misbehaving or manipulated agent (for example through prompt injection on a web
page) can read, change or delete anything your user account can.

### Recommendations

- Tell the agent which folders it may change, and watch risky tasks with `agent-desktop watch`.
- Log in to websites in the agent's browser profile only when the task needs it, and prefer
  accounts with limited rights.
- For untrusted tasks, run agent-desktop as a **separate Linux user** with no access to your home:
  ```bash
  sudo adduser agent
  sudo -iu agent bash -c 'git clone https://github.com/OWNER/agent-desktop.git && cd agent-desktop && ./install.sh --no-apt'
  ```
  Then register that user's server path in your MCP client, or run the client as that user.
- The VNC server listens on **localhost without a password**. On machines shared with other
  users, do not use `watch` / `view`, or add `-rfbauth` to the x11vnc command in `bin/agent-desktop`.

## Reporting a vulnerability

Please **do not open a public issue** for security problems. Use GitHub's private reporting:
**Security → Report a vulnerability** on the repository page. Include what an attacker can do,
how to reproduce it, and the output of `agent-desktop doctor`.

You can expect a first answer within a week. Examples of what we want to hear about:

- anything that lets agent actions reach the user's real display, input, D-Bus session or keyring
- a way for another local user to control the agent desktop beyond the documented VNC caveat
- the installer doing something unsafe (e.g. with sudo)
