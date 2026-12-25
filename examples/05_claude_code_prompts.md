# Prompts to try with Claude Code

After `./install.sh`, start a **new** Claude Code session (any folder). Check the server is
connected with `/mcp`. Open `agent-desktop watch` in a terminal if you want to watch.

Saying "agent desktop" in the prompt helps Claude pick these tools rather than your screen.

## Warm-up

> Use the agent desktop: take a screenshot and tell me what you see.

> On the agent desktop, open the calculator (xcalc) and compute 1234 × 5678 by clicking the buttons. Check the result with a screenshot.

## Browser

> On the agent desktop, open a browser at https://news.ycombinator.com and give me the titles of the top 5 stories.

> Using the agent desktop browser, go to https://en.wikipedia.org, search for "Xvfb", and summarise the first paragraph.

> On the agent desktop, open https://www.timeanddate.com/worldclock/ and tell me the current time in Tehran, Tokyo and New York.

## Desktop apps and files

> On the agent desktop, open a text editor, write a short poem about Linux, and save it as ~/agent-poem.txt. Then read the file to confirm.

> Open a terminal on the agent desktop, run `htop` for a few seconds and tell me which process uses the most CPU.

## Working together

> Open the browser on the agent desktop at https://github.com/login and wait. I will log in myself with `agent-desktop watch --control`; tell me when you see that I'm logged in.

(The agent's browser profile is kept between runs, so you log in once.)

## Tips

- One action at a time works best: ask Claude to take a screenshot after each step.
- If something is slow to load, say "wait a few seconds and take another screenshot".
- Tell Claude which files it may change - the agent desktop shares your filesystem.
