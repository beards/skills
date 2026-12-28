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

The installed CLI is the authority for syntax: `hc --help`, `hc <command> --help`; for tui, `herdr --skill` and the group listings (`herdr agent`, `herdr workspace`). Do not probe a nested command such as `herdr workspace create` by omitting its arguments: some run with defaults.

`<agent>` below is the agent the user asks for; default to the same agent you are. For tui, `<kind>` is its `herdr agent start --kind` value.

| Step | core (`hc`) | tui (`herdr`) |
| ---- | ----------- | ------------- |
| Start worker | `hc run --bg --outlive-parent --keep --name N --cwd DIR -- [env …] <agent>` | `herdr workspace create --cwd DIR --label N --no-focus [--env K=V]`, then `herdr agent start N --kind <kind> --pane <root_pane.pane_id>` |
| Wait for startup | `hc wait N --timeout 60` | returned by `agent start` |
| Send (only after the send checks below) | `hc send N "TEXT"` | `herdr agent prompt N "TEXT" --wait`, run in the background |
| Watch for news | notes typed into your terminal; or `hc wait --children any` in the background | the backgrounded `agent prompt --wait`; or `herdr agent wait N` in the background |
| State | `hc get N --json`: `.status.state`; `.state == "finished"` (with `.exit_code`) means it exited | `herdr agent get N`: `.result.agent.agent_status` |
| Read screen | `hc read N --lines 80` | `herdr agent read N --source recent-unwrapped --lines 120` |
| List | `hc ls --json` | `herdr agent list` |
| User opens it | app sidebar, or `hc attach N` | TUI sidebar (workspace `N`), or `herdr agent attach N` |
| Answer a dialog (user's answer only) | `hc send N "…" --force`, `hc keys N …` | `herdr agent send-keys N …` |
| Stop only the agent | `hc interrupt N` | `herdr agent send-keys N ctrl+c` |
| End a worker you started | `hc kill N`, then `hc rm N` | `herdr workspace close <workspace_id>` |

Commands return JSON; read IDs and states from the responses instead of predicting them.

## Ground rules

- **One writer per worker.** Never type into a worker the user holds (see Handoff). `hc send` waits for a draft the user is typing; `herdr agent prompt` does not, so the Handoff check matters even more on tui.
- **Never answer a worker's approval or question dialog yourself.** When a worker is `blocked`, read what it asks and pass the question to the user. Send input to the dialog only with the user's answer, and never use `--force` for anything else.
- **Never resend a prompt blindly.** A send that times out or reports no activity (`agent_prompt_stalled`) may still have been delivered: read the state and screen first.
- **Reports live on disk.** A worker writes its full report to a file; you relay a short verdict and the path. Never paste a long worker transcript into the conversation.
- **Do not end a worker or close a workspace you did not create** unless the user asks.
- **Delegate, do not do.** Your context has to outlast many tasks. Reading code, investigating, checking state across repos and explaining a change in depth are a worker's job: start a task or send it to the task's worker, then relay the conclusion. Do yourself only what dispatching needs: briefs, states, and short reads of reports and screens.
- **Delegate to workers, not to in-session subagents.** Hand anything longer than a quick lookup to a worker, even a one-off read-only job. An in-session subagent does not appear in Herdr, so the user cannot watch it, open it or take it over. It cannot be resumed once it ends, and some harnesses refuse to let it write report files, so its output comes back through your context.
- **Decisions go into the brief.** When the user decides something about a task while talking to you (scope, a chosen option, a deferred step and what triggers it), append it at once, dated, to a `## Decisions` section of that task's `task.md`, before you pass it on to the worker. State that spans tasks or outlives one (a timed send, a deferred step with its trigger, a question the user still owes) goes into `$DISPATCH/_dispatcher.md` instead. A compacted conversation or a new dispatcher then loses nothing.

## Paths

```sh
DISPATCH="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/dispatch"
```

Resolve `CLAUDE_CONFIG_DIR` from your own environment every time; never hardcode `~/.claude`, because the user may run several accounts with different config dirs.

- `$DISPATCH/_dispatcher.md`: the dispatcher's roster, for state that is not one task's: the command that resumes the dispatcher itself, timed sends (when, and what to send, so they can be set again after a restart), and deferred steps with their trigger. What the user reads (open questions, what is done and what is not) belongs in `overview.md` instead. Never copy a task's `status` or `relayed` into it. Delete an entry once it is done, so it stays short.
- `$DISPATCH/reports/`: what the user reads, kept by the dispatcher (see **Keep reports together**):
  - `overview.md`: the state of all work in one file.
  - `<topic>.md`: one file per subject, such as a feature or a group of related tickets, whatever number of tasks and rounds worked on it.
- `$DISPATCH/<name>/`: one folder per live task `<name>`, holding the files below and any other file the task writes.
- `$DISPATCH/archive/<YYYY-MM>/<name>/`: a finished task's folder (see **Finish a task**). Sweeps and new dispatchers look only at the top-level task folders.

Per task, in `$DISPATCH/<name>/`:

- `task.md`: the brief. Its first lines, one per line: `backend: core|tui`, `cwd: <absolute path>`, `target: <hc name or address | herdr agent name>`, on tui `workspace: <id>` (added once the workspace exists), then the ledger lines `status: waiting|relayed|done` and `relayed: <ISO time>`. A dispatcher matches a live worker by `target` and `cwd` together. The ledger lines are the dispatcher's own notes on the task: `status` says whether you still owe the user news from it, and `relayed` says up to when the user has heard from it.
- `report.md`: the worker's report, one per task. A later round rewrites it in place as the current state, instead of adding a file per round. It belongs to the current task only if it is newer than the brief (`[ report.md -nt task.md ]`).
- `held`: exists while the user holds the worker.

## Start a task

1. **Name.** A short name that says what the task is: `[a-z][a-z0-9_-]{0,31}`, e.g. `deploy-pr631`. It must not be `reports` or `archive`, or match a live worker, `$DISPATCH/<name>/` or `$DISPATCH/archive/*/<name>/`; if it does, add `-2`, `-3`. It is what the user sees in the sidebar, so it must tell tasks apart at a glance.
2. **Working directory.** The repo or folder the task is about; ask if it is unclear. If another live worker already works in the same git repo and either may edit files, tell the new worker to make its own git worktree first.
3. **Brief.** Write `$DISPATCH/<name>/task.md` before starting the worker: the header lines above with `status: waiting` and `relayed:` set to now, the goal, constraints, what "done" means, and this closing instruction: "When you finish, or stop and need the user, write your full report to `<absolute report path>` (outcome first, then what needs the user, what is not done, what is done, details, and links). If the file exists, rewrite it as the current state: keep what still holds, drop what this round replaced, and add no file per round. Then end your turn with one line: the outcome and the report path."
4. **Config dir (Claude Code workers only; skip for other agents).** Workers inherit the Herdr server's environment, not yours, so make theirs match yours explicitly:
   - core: with `CLAUDE_CONFIG_DIR` set, `env CLAUDE_CONFIG_DIR=<yours> <agent>`; unset, `env -u CLAUDE_CONFIG_DIR <agent>`.
   - tui: with it set, `--env CLAUDE_CONFIG_DIR=<yours>` on `workspace create`; unset, `herdr pane run <root pane> "unset CLAUDE_CONFIG_DIR"` before `agent start`.
   Never set it to `~/.claude` to mean "default": that is not the same as unset, and Claude Code then opens first-run onboarding.
5. **Start the worker** with the table. On core, `--outlive-parent` keeps it running if you exit. Fill in the brief's `target:` (and on tui `workspace:`) from the response.
6. **Send the task** once the worker is idle: `Read $DISPATCH/<name>/task.md and carry it out.` Sending it after startup, not as a command-line prompt, makes it a turn Herdr tracks. If startup does not reach idle, read the screen and tell the user what the worker shows (a trust prompt, a login, onboarding).
7. **Record how to reopen it.** Once its first turn has started, append the command that reopens it to the brief (see **Finish a task**). On core, start workers with `hc run --keep` (or `hc keep N`) so Herdr brings the terminal back after a reboot; whether the agent itself comes back depends on it reporting a resume command, so the brief's reopen command is the fallback.
8. **Tell the user** in one line: the name, the folder, and that you will report back. Do not wait in the foreground.

## Send checks

Before every send to a worker, in order:

1. `$DISPATCH/<name>/held` exists: do not send; ask the user.
2. Its state is `idle` or `done`: send. `working`: tell the user and offer to send when the turn ends. `blocked`: this is a dialog, see Ground rules.

## While workers run

- **Keep a watch on every live worker, with the backend's own wait.** On core, `hc wait --children any` tracks the unseen news of every child for you. Do not replace it with a watcher of your own built from file timestamps, a hand-kept list of workers, or expected report names: each of those drops news silently, for example when a timestamp is reset for a later task after an earlier worker already wrote its report, or when a round writes its report under a new name. A background wait also ends on its own timeout, or at once when the worker is not working. When one returns, read the worker's state: if it is still `working`, or unchanged since the news you last handled, it is not news; start the wait again silently. Start a new watch after every send and after handling real news. On tui nothing else tells you about a worker, so a worker you answered a dialog for needs a fresh `herdr agent wait N`. An idle adopted session needs no watch until you send it something.
- **Sweep before you relay, without relying on the wait.** The wait can miss news when Herdr itself restarts, so before every message to the user check the ledger of each task you started against the backend's list (`hc ls --json` / `herdr agent list`):
  1. `status: waiting` and the worker is `done`, `idle` or `blocked`: it has news.
  2. A file the task wrote (any file in `$DISPATCH/<name>/` other than `task.md`) is newer than its `relayed:` time: it has news. This check needs no Herdr, so it also catches news from before a restart.
  3. `status: waiting` and the worker is missing from the list (a reboot, a closed terminal): tell the user, and reopen it with the command in its brief if they want it back.
  Handle all of these before you write. A missed wake-up then costs one message, not a forgotten result.
- **On news from a worker:**
  1. First, if `<name>/held` exists: note the news silently and stop.
  2. `done` or `idle`: read the report if it is newer than the brief, and give the user its outcome in one or two lines plus the path. No current report: read the last screen and summarise that instead.
  3. `blocked`: read the screen, then put the exact question to the user.
  4. error or exit: say so with the last lines of output.
- **Update the ledger after you relay, not before.** Once a message to the user has carried a task's news, set its `relayed:` to now and its `status:` to `relayed` (or `done` when the task is finished). Set it back to `waiting` with each new send. Updating only after the user has been told means news you read but never passed on is still caught by the next sweep.
- **End with the reports.** End every message to the user that relays news, or asks them to decide something, with the paths of `overview.md` and of each topic file that changed, one per line, so the user never has to scroll back through a long conversation to find one.
- **Status on request**: one line per task: name, state, whether the user holds it, and the report path if one is current.
- **"What is left?"**: answer from `overview.md`, after checking it against the ledgers and the current state of its PRs and tickets. Then run the cheap check mode of any installed skill or project instruction that tracks pull requests for new activity. Report one line per PR with news and ask whether to start a worker to handle them; do not evaluate them yourself.

## Keep reports together

The user reads one overview and one report per subject, not one report per worker or round.

- **Overview.** `overview.md` has these sections: needs the user's decision (with your recommendation), in progress, waiting on others, done, later, and links to the topic files. Update it in place before each message that relays news, records a decision or reports a changed state. State each item once, and move it between sections instead of adding a second line. Remove old done items once nothing depends on them.
- **Topic files.** When a worker reports, merge its result into the topic file of that subject, or start one if none fits. Put the same headings first, then the details by subject, not by round. Replace what the new result makes out of date. Keep decisions with their reason, test evidence, known limits, what was not tested, and drafts not posted yet.
- **One writer per file.** A worker writes only in its own task folder; you merge. When the merge needs long reading, hand it to a worker of its own, and do not edit those topic files until it is done.
- **Lose nothing silently.** Leave the worker's `report.md` in its task folder, and link it from the topic file for the full detail.

## Handoff

The user may open a worker to look or type.

- When the user says they are going to look at or take over a worker ("我去看一下 X"), create `$DISPATCH/<name>/held` and stop typing into it.
- When they hand it back ("還你", "done looking"), delete the file. Before acting, read the worker's screen: the user may have changed its course.

## Adopt existing sessions

On request, take over agents already running: list them, confirm with the user which to adopt, and write a `$DISPATCH/<name>/task.md` for each with the header lines and what it is doing. On tui, give it a name with `herdr agent rename <pane_id> <name>`. On core there is no rename command, so its address (`t7`) is its `target`. Adopted sessions are not your children: on core no notes arrive from them, so watch them with `hc wait <address>` in the background after you send them something.

## A new dispatcher session

A previous dispatcher may have left workers running. On start, read `$DISPATCH/_dispatcher.md` and `$DISPATCH/reports/overview.md` first: pick up what it lists, and set its timed sends again. Then read `$DISPATCH/*/task.md` (the top-level folders, not `archive/`) and find the ones whose worker is still live on your backend. List them to the user and ask which to track; another dispatcher on the same account may still own some.

## Finish a task

A worker you started can be reopened later, so ending one loses nothing once its resume command is on disk. Before ending it, append to the brief's `## Decisions` the command that reopens it in its `cwd` (for Claude Code, `claude --resume <session id>`, with the same config-dir env; the id is the newest transcript under the config dir's `projects/` folder for that cwd). Then, when its task is done and nothing is left for it, end it without asking; still ask when the user may want to keep talking to it. A worker you started ends with the table's last row. An adopted session is the user's: do not kill its terminal or close its workspace, which would take its shell and neighbouring panes with it; tell the user to close it, or with their explicit OK stop only the agent. Delete any `held` file, merge what is still useful from its report into the topic file, then move the task's folder to `$DISPATCH/archive/<YYYY-MM>/<name>/` (the month it finished), correct the links to it in `reports/`, and drop its entries from `_dispatcher.md`.
