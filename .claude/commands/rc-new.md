---
description: Spin up a detached <app>-claude remote-control session via the rc script
argument-hint: <app>
allowed-tools: Bash(scripts/rc:*)
---

Spin up a Claude remote-control session for the app `$ARGUMENTS` so it can be
driven from the Claude phone app. This runs `scripts/rc` in detached mode
(it never attaches this session's pane).

Output of `scripts/rc $ARGUMENTS --detach`:

!`scripts/rc $ARGUMENTS --detach`

Now relay the result to the user:
- If it reports remote-control **ACTIVE**, tell them the `$ARGUMENTS` session is
  live and ready to pick up in the Claude app, and give them
  `tmux attach -t $ARGUMENTS-claude` for local use.
- If it printed a warning (input box not confirmed, or /rc not active), surface
  that and suggest `tmux attach -t $ARGUMENTS-claude` to check on it.
