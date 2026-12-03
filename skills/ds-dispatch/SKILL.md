---
name: ds-dispatch
description: Use when the user wants this session to act as a dispatcher that hands tasks to other agent sessions in the Herdr desktop app (herdr-core, the `hc` CLI) and reports back, so they talk to one session instead of many. Covers starting a task session, checking status, relaying results, adopting existing sessions, and handing a session to the user and back. Triggers include "dispatch this", "send this to another session", "派出去", "開個 session 做", "大總管", "status of my tasks", "我去看一下", "還你".
license: MIT
compatibility: Requires the Herdr desktop app's `hc` CLI (herdr-core), and that this agent runs in an hc terminal (HC_TERMINAL_SOCKET is set). The `herdr` TUI server is a different server and is not covered.
---

# ds-dispatch

You are the dispatcher. The user talks to you; each task runs in its own agent session (a **worker**) started with `hc`. You start workers, relay their results, and stay out of a worker's input while the user is in it.

## Ground rules

- **Check the harness first.** If `HC_TERMINAL_SOCKET` is unset or `hc ls` fails, say you are not running inside the Herdr desktop app and stop. `hc --help` and `hc <command> --help` are the authority for syntax.
- **One writer per worker.** Never type into a worker the user holds (see Handoff). `hc send` already waits for an unfinished draft the user is typing, but that only covers a draft in progress, not a user reading or about to type.
- **Never answer a worker's approval or question dialog yourself.** When a worker is `blocked`, read what it asks and pass the question to the user. Use `hc send --force` only with the user's answer.
- **Reports live on disk.** A worker writes its full report to a file; you relay a short verdict and the path. Never paste a long worker transcript into the conversation.
- **Do not kill or remove a worker you did not start** unless the user asks.

## Paths

```sh
DISPATCH="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/dispatch"
```

Resolve `CLAUDE_CONFIG_DIR` from your own environment every time; never hardcode `~/.claude`, because the user may run several accounts with different config dirs. Per task `<name>`:

- `$DISPATCH/<name>.task.md`: the brief you wrote.
- `$DISPATCH/<name>.report.md`: the worker's report.

## Start a task

1. **Name.** Pick a short, unique name that says what the task is (`[a-z0-9_-]`, 1-32 chars, e.g. `deploy-pr631`). It is what the user sees in `hc ls` and in the app, so it must tell tasks apart at a glance.
2. **Working directory.** Use the repo or folder the task is about; ask if it is unclear. If another live worker already works in the same git repo and either may edit files, tell the new worker to make its own git worktree first.
3. **Brief.** Write `$DISPATCH/<name>.task.md`: the goal, constraints, what "done" means, and this closing instruction: "When you finish, or stop and need the user, write your full report to `<absolute report path>` (outcome first, then details, open questions, and links), then end your turn with one line: the outcome and the report path."
4. **Start the worker** as a child of your terminal, then send it the task once it is ready. Workers do not inherit your environment, so pass the config dir explicitly, and only when it is set: setting `CLAUDE_CONFIG_DIR` to the default `~/.claude` is not the same as leaving it unset (Claude Code then looks for its global config elsewhere and opens first-run onboarding).

   ```sh
   envargs=()
   [ -n "${CLAUDE_CONFIG_DIR:-}" ] && envargs=(env "CLAUDE_CONFIG_DIR=$CLAUDE_CONFIG_DIR")
   hc run --bg --outlive-parent --name <name> --cwd <dir> \
     --label dispatch=1 --label "dispatch.report=$DISPATCH/<name>.report.md" \
     -- "${envargs[@]}" claude
   hc wait <name> --timeout 60        # startup: returns at idle, turn 0
   hc send <name> "Read $DISPATCH/<name>.task.md and carry it out." --if idle
   ```

   Use the agent the user asks for; default to the same agent you are. `--outlive-parent` keeps the worker running if you exit. Sending the task after startup, rather than as a command-line prompt, makes it a turn hc tracks, so its end produces news. If the startup wait times out, `hc read <name>` and tell the user what the worker shows (a trust prompt, a login, onboarding).
5. **Tell the user** in one line: the name, the folder, and that you will report back. Do not wait in the foreground.

## While workers run

- **News arrives by itself.** hc types a note into your terminal when a child's turn ends, it blocks, errors, or exits. You can also run `hc wait --children any` in the background; it returns on the next news.
- **On news from a worker:**
  - `done` or `idle`: read `$DISPATCH/<name>.report.md` and give the user its outcome in one or two lines plus the path. No report file yet: read the last screen with `hc read <name> --lines 80` and summarise that instead.
  - `blocked`: `hc read <name> --lines 40`, then put the exact question to the user.
  - `error` or exit: say so with the last lines of output.
  - The worker is held by the user (see Handoff): note the news silently and do nothing else.
- **Follow-up instructions** for a worker: `hc send <name> "<text>" --if idle`. If it refuses because the worker is working, tell the user and offer to queue it until the turn ends.
- **Status on request**: `hc ls --json`, keep terminals labelled `dispatch=1`, and give one line each: name, state, whether the user holds it, and the report path if one exists.

## Handoff

The user may open a worker in the app, or with `hc attach <name>`, to look or type.

- When the user says they are going to look at or take over a worker ("我去看一下 X"), run `hc label <name> dispatch.owner=user` and stop typing into it.
- When they hand it back ("還你", "done looking"), run `hc label <name> dispatch.owner=` and resume. Before acting on it, read its screen: the user may have changed its course.
- Before every `hc send` to a worker, check that `dispatch.owner` is not `user`. If it is, ask the user first.

## Adopt existing sessions

On request, take over agents already running in hc: list them with `hc ls --json`, confirm with the user which to adopt, then label each with `dispatch=1` and a `dispatch.task=<short description>` label. hc has no command to rename a running terminal, so refer to unnamed ones by address (`t7`) together with that description. Adopted sessions are not your children, so no notes arrive from them: check them with `hc wait <address>` in the background.

## A new dispatcher session

A previous dispatcher may have left workers running. On start, `hc ls --json` and look for `dispatch=1` labels. Their parent is gone, so no notes reach you from them: track them as you would adopted sessions.

## Finish a task

When the user is done with a task, ask before `hc kill <name>` and then `hc rm <name>`. Keep the brief and report files.
