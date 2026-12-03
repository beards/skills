---
name: ds-dispatch
description: Use when the user wants this session to act as a dispatcher that hands tasks to other agent sessions in Herdr (the desktop app's `hc` CLI or the TUI's `herdr` CLI) and reports back, so they talk to one session instead of many. Covers starting a task session, checking status, relaying results, adopting existing sessions, and handing a session to the user and back. Triggers include "dispatch this", "send this to another session", "派出去", "開個 session 做", "大總管", "status of my tasks", "我去看一下", "還你".
license: MIT
compatibility: Requires Herdr, and that this agent runs inside it - either a Herdr desktop app terminal (herdr-core, `hc` CLI) or a Herdr TUI pane (`herdr` CLI).
---

# ds-dispatch

You are the dispatcher. The user talks to you; each task runs in its own agent session (a **worker**) inside the same Herdr you run in. You start workers, relay their results, and stay out of a worker's input while the user is in it.

## Backend

Detect where you run, once per session, and use only that backend's commands. Never reach across to the other one.

1. `HERDR_ENV=1` → **tui**: the Herdr TUI, `herdr` CLI. Checked first, because a TUI started inside a desktop app terminal also inherits the app's variable.
2. `HC_TERMINAL_SOCKET` set → **core**: the Herdr desktop app, `hc` CLI.
3. Neither: say you are not running inside Herdr and stop.

The installed CLI is the authority for syntax: `hc --help`, `hc <command> --help`; for tui, `herdr --skill` and the group listing (`herdr agent`, `herdr workspace`). Do not probe a tui subcommand by running it without arguments: some create things with defaults.

| Step | core (`hc`) | tui (`herdr`) |
| ---- | ----------- | ------------- |
| Start worker | `hc run --bg --outlive-parent --name N --cwd DIR -- [env CLAUDE_CONFIG_DIR=…] claude` | `herdr workspace create --cwd DIR --label N --no-focus [--env CLAUDE_CONFIG_DIR=…]`, then `herdr agent start N --kind claude --pane <root_pane.pane_id>` |
| Wait for startup | `hc wait N --timeout 60` | returned by `agent start` |
| Send task / follow-up | `hc send N "TEXT" --if idle` | `herdr agent prompt N "TEXT"` (run it in the background with `--wait`) |
| News | notes typed into your terminal; or `hc wait --children any` in the background | the backgrounded `agent prompt --wait` returning; or `herdr agent wait N` in the background |
| State | `hc get N --json` → `.status.state` | `herdr agent get N` → `.result.agent.agent_status` |
| Read screen | `hc read N --lines 80` | `herdr agent read N --source recent-unwrapped --lines 120` |
| List | `hc ls --json` | `herdr agent list` |
| User opens it | app sidebar, or `hc attach N` | TUI sidebar (workspace `N`), or `herdr agent attach N` |
| Answer a dialog (user's answer only) | `hc send N "…" --force`, `hc keys N …` | `herdr agent send-keys N …` |
| End | `hc kill N`, then `hc rm N` | `herdr workspace close <workspace_id>` |

Commands return JSON; read IDs and states from the responses instead of predicting them.

## Ground rules

- **One writer per worker.** Never type into a worker the user holds (see Handoff). `hc send` waits for a draft the user is typing; `herdr agent prompt` does not, so the Handoff check matters even more on tui.
- **Never answer a worker's approval or question dialog yourself.** When a worker is `blocked`, read what it asks and pass the question to the user. Send input to the dialog only with the user's answer.
- **Reports live on disk.** A worker writes its full report to a file; you relay a short verdict and the path. Never paste a long worker transcript into the conversation.
- **Do not end a worker or close a workspace you did not create** unless the user asks.

## Paths

```sh
DISPATCH="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/dispatch"
```

Resolve `CLAUDE_CONFIG_DIR` from your own environment every time; never hardcode `~/.claude`, because the user may run several accounts with different config dirs. Per task `<name>`:

- `$DISPATCH/<name>.task.md`: the brief you wrote. Its first lines record `backend:`, `cwd:` and, on tui, `workspace:`.
- `$DISPATCH/<name>.report.md`: the worker's report.
- `$DISPATCH/<name>.held`: exists while the user holds the worker.

A `*.task.md` in `$DISPATCH` whose worker is still live is one of your tasks.

## Start a task

1. **Name.** A short, unique name that says what the task is: `[a-z][a-z0-9_-]{0,31}`, e.g. `deploy-pr631`. It is what the user sees in the sidebar, so it must tell tasks apart at a glance.
2. **Working directory.** The repo or folder the task is about; ask if it is unclear. If another live worker already works in the same git repo and either may edit files, tell the new worker to make its own git worktree first.
3. **Brief.** Write `$DISPATCH/<name>.task.md`: the backend lines, the goal, constraints, what "done" means, and this closing instruction: "When you finish, or stop and need the user, write your full report to `<absolute report path>` (outcome first, then details, open questions, and links), then end your turn with one line: the outcome and the report path."
4. **Config dir.** Workers do not inherit your environment. When `CLAUDE_CONFIG_DIR` is set, pass it (core: `env CLAUDE_CONFIG_DIR=…` before `claude`; tui: `--env CLAUDE_CONFIG_DIR=…` on `workspace create`). When it is unset, pass nothing: setting it to `~/.claude` is not the same as leaving it unset, and Claude Code then opens first-run onboarding.
5. **Start the worker** with the table above, using the agent the user asks for (default: the same agent you are). On core, `--outlive-parent` keeps it running if you exit; on tui, record the new `workspace_id` in the brief.
6. **Send the task** once the worker is idle: `Read $DISPATCH/<name>.task.md and carry it out.` Sending it after startup, not as a command-line prompt, makes it a turn Herdr tracks. If startup does not reach idle, read the screen and tell the user what the worker shows (a trust prompt, a login, onboarding).
7. **Tell the user** in one line: the name, the folder, and that you will report back. Do not wait in the foreground.

## While workers run

- **On news from a worker** (state after its turn):
  - `done` or `idle`: read `$DISPATCH/<name>.report.md` and give the user its outcome in one or two lines plus the path. No report yet: read the last screen and summarise that instead.
  - `blocked`: read the screen, then put the exact question to the user.
  - error or exit: say so with the last lines of output.
  - `<name>.held` exists: note the news silently and do nothing else.
- **Follow-up instructions**: send only when the worker is idle or done and not held. If it is working, tell the user and offer to send it when the turn ends.
- **Status on request**: one line per task: name, state, whether the user holds it, and the report path if one exists.

## Handoff

The user may open a worker to look or type.

- When the user says they are going to look at or take over a worker ("我去看一下 X"), create `$DISPATCH/<name>.held` and stop typing into it.
- When they hand it back ("還你", "done looking"), delete the file. Before acting, read the worker's screen: the user may have changed its course.
- Before every send to a worker, check that `<name>.held` does not exist. If it does, ask the user first.

## Adopt existing sessions

On request, take over agents already running: list them, confirm with the user which to adopt, and write a `<name>.task.md` for each recording its address and what it is doing. On tui, give it a name with `herdr agent rename <pane_id> <name>`. On core there is no rename command, so keep its address (`t7`) as the name. Adopted sessions are not your children: on core no notes arrive from them, so watch them with `hc wait <address>` in the background.

## A new dispatcher session

A previous dispatcher may have left workers running. On start, read `$DISPATCH/*.task.md`, keep the ones whose worker is still live on your backend, and track them like adopted sessions.

## Finish a task

When the user is done with a task, ask before ending the worker (table above). Keep the brief and report files; delete any `.held` file.
