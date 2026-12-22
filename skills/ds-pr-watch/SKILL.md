---
name: ds-pr-watch
description: Use when the user wants to keep track of GitHub pull requests - their own PRs waiting on reviewers, or others' PRs they reviewed - and be told about new comments, new commits, or merge conflicts on their own PRs since they last looked, with each new comment judged (is it right, should the code change, how) and each fix to their review checked. Also sets up a schedule that checks every few hours and evaluates only while plan usage is low. Triggers include "watch this PR", "any new comments on my PRs", "did they fix what I raised", "check my PRs", "do my PRs have conflicts", "PR 有新 comment 嗎", "追蹤這個 PR".
license: MIT
compatibility: Requires bash, jq and an authenticated gh CLI (GitHub only). Optional - headless evaluation, the plan-usage gate and continuing the original session need a runner (one ships for the Claude Code CLI); the schedule uses macOS launchd or cron.
---

# ds-pr-watch

Track a set of pull requests, notice what is new on them, and evaluate it:

- **mine** (the user wrote it): judge each new reviewer comment: is it right, should the code change, and how. Also report when the PR has a merge conflict with its base.
- **reviewed** (someone else wrote it, the user reviewed it): did the author fix what the user raised, do the fixes work, did the new commits bring new problems.
- **watch** (neither): only report that something is new.

Paths like `scripts/prw` are relative to this skill's directory. Run `scripts/prw help` for every command.

## Ground rules

- **Nothing reaches another person without the user.** Never post, reply, review, resolve, approve or request changes on a PR. Reply drafts go in reports; post one only after the user approves that exact text. Editing code, committing or pushing to the user's own PR branch also needs the user's go-ahead in this conversation. Never force push, rebase or reset --hard.
- **Checking is free; evaluating costs.** `scripts/prw check` uses only `gh` and spends no model tokens. Evaluate only PRs that have news.
- **Reports live on disk.** Each evaluation writes `<state>/reports/<owner>-<repo>-<n>/<time>.md`. Relay one line per PR and the path; do not paste reports into the conversation.
- **Runners are an Enhancement.** A runner (`scripts/runner-<name>`) lets `prw` evaluate in a separate headless agent process, read plan usage, and continue the session that wrote or reviewed the PR. `prw` picks the first available one (config `runner`, default `auto`); `scripts/runner-claude-code` uses the `claude` CLI and forks that session (`--resume <id> --fork-session`), leaving the original untouched, unless it is larger than `resume_max_tokens` or its folder is gone. Without a runner, you evaluate in this session and scheduled runs only notify.

## State

`prw` keeps everything in `$PR_WATCH_DIR`, by default `${XDG_STATE_HOME:-$HOME/.local/state}/ds-pr-watch`. Set `PR_WATCH_DIR` to keep separate state per account:

- `config.json`: created on first use. `me` (the user's GitHub logins), `clones` (`"owner/repo": "/local/clone"`, needed to read code and ds-code-review state), `gh_account_by_owner` (which `gh` account reads which owner's PRs), `ignore_authors`, `keep_bots`, `auto_add_mine`, `max_5h_pct` (40), `max_7d_pct` (90), `runner`, `resume_max_tokens` (150000), `schedule_env` (extra variables a scheduled run keeps), `report_language`. When a PR's repo has no `clones` entry, ask the user for the clone path once and add it.
- `watch.json`: per PR its role, the `evaluated` mark (head and newest activity time already judged), the `notified` mark, the `conflict` record while a mine PR has a merge conflict, and the session a runner continues from.
- `unread/`: one file per PR listing its runner reports (`prw evaluate`, scheduled or manual) the user has not acknowledged. It outlives the PR's watch entry; `prw ack <PR>` deletes it.
- `inbox.md`: the PRs with news not yet evaluated, the PRs the last check stopped watching, a `## Merge conflicts` section, and an `## Unread reports` section; rewritten by every check, every scheduled run and `prw ack`.

What counts as new: comments, review comments and reviews by anyone other than `me`, `ignore_authors` and bots (GitHub's `Bot` type or a `[bot]` login; reviewer bots listed in `keep_bots`, by default GitHub Copilot, still count), newer than the `evaluated` mark; for a reviewed PR, also a head that moved since the head last evaluated. A notification without evaluation does not move the `evaluated` mark, so that news is still new the next time the user asks.

**Merge conflicts, on mine PRs only.** Only the author resolves a conflict. On a reviewed or watch PR that is someone else's job, and on a reviewed PR the commits that resolve it are news anyway. A conflict has nothing to evaluate, so it costs no tokens. `prw check` prints it once, and again only after a push to the PR or a switch to another base branch, not when the base branch gets new commits. `inbox.md` lists it until it is gone. `prw ack` and `prw mark-evaluated` do not clear it. GitHub works out mergeability on request, so the first read can come back unknown: the check reads such a PR once more, then says on stderr that the next check will.

**Merged or closed PRs leave the list.** The check that finds a PR merged or closed reports it one last time, with whatever news it has, and removes it from `watch.json`. A reviewed PR that still has news not yet evaluated stays (its line says `watched until evaluated`) for one last evaluation; once that moves its mark, the next check removes it. Mine and watch PRs are removed at once, news and all. `prw remove <PR>` drops it at once. A removed PR is never evaluated, and the user's own PRs come back only if reopened. The last runner report of a removed reviewed PR stays unread until `prw ack <PR>`.

## Add PRs

`scripts/prw add <PR…>` (URL or `owner/repo#n`) sets the role by itself: author in `me` → mine; a review by `me`, or a ds-code-review state in the clone → reviewed; otherwise watch, which you tell the user and offer `prw role <PR> reviewed`. With `auto_add_mine` (the default), every check also adds the user's own open PRs. Add others' PRs only when the user asks.

When the user adds a PR from inside the session that wrote or reviewed it, pass `--here`: with a runner that can name the current session, runner evaluations continue from it. `prw bind <PR> <session-id> [cwd]` pins another one. Otherwise the runner looks for one itself (`prw find-session`; the Claude Code runner checks Claude Code's PR links, then the transcript that mentions the PR most).

## Check now (the user asks)

1. `scripts/prw check [PR…]`. It prints one line per PR with news or that it stopped watching, and one per merge conflict not shown before, or `no news`; then a count of the conflicts it has already shown, if any; then, if any, a section of unread runner reports, one line per PR with its newest report's path (`evaluation failed` when that run failed).
2. Evaluate each PR with news whose role is mine or reviewed:
   - **In this session** (always works): `scripts/prw news <PR>` prints the context: the news file, the `reference` to follow (`references/evaluate-mine.md` or `references/evaluate-reviewed.md`), the previous report, the clone, the ds-code-review state, and the `report` path. Follow the reference, write the report to that path, then `scripts/prw mark-evaluated <PR> <news file> <report>`. Several PRs: one subagent per PR when you can dispatch subagents, each returning one line; otherwise one after another.
   - **With a runner** (Enhancement): `scripts/prw evaluate <PR>` in the background, one process per PR. Each prints one line with its report path; the report names the evaluation session, which the user can reopen to keep working. The report stays unread, like those in step 1.
3. Relay one line per PR, and each unread line with its report path. Once you have relayed an unread report and the user has seen it, run `scripts/prw ack <PR>`; until then every check lists it again. When the user picks items to act on, read that report, then:
   - reply drafts: show the exact text, post only what they approve (`gh api` or `gh pr comment`), one approval per message;
   - code changes on their own PR: in a worktree of the PR branch, or in the evaluation session the report names; ask before committing and before pushing.
4. Relay each merge conflict and offer to resolve it. That changes the PR branch, so wait for the user's go-ahead. Then merge the base branch into the PR branch in a worktree, since a rebase would need a force push.

A manual evaluation of a reviewed PR runs a ds-code-review Follow-up review when the clone holds ds-code-review state for it and the head moved. If the ds-code-review skill is missing, the run tells the user to install it (`npx skills add beards/skills -s ds-code-review`) and takes the lighter path: check the user's own earlier comments against the new head and scan the new diff.

## When asked "what is left" (a dispatcher or a status request)

Run `scripts/prw check` (no evaluation) and read `inbox.md`. Every time, report one line per PR with news, one per merge conflict in `inbox.md`, and one per PR with unread reports, with the report path; ask whether to evaluate the PRs with news. `prw ack <PR>` once the user has seen an unread report. Evaluation is long: a dispatcher hands it to a worker instead of running it itself.

## Schedule

`scripts/prw run-scheduled` is what a schedule runs. On macOS, `scripts/prw schedule install [seconds]` installs a launchd agent (default every 18000 s, five hours); `schedule status` and `schedule remove` manage it. Elsewhere, add a cron line such as `0 */5 * * * PR_WATCH_DIR=<dir> <skill dir>/scripts/prw run-scheduled`. Ask the user before installing either. Each run:

1. Checks every watched PR and shows one desktop notification for merge conflicts not reported before; the next `prw check` still prints them. No other news: stops, having spent no model tokens.
2. With a runner, reads plan usage (`prw usage`; the Claude Code runner reads the 5-hour and 7-day windows from a one-turn probe). Without a runner, or when usage cannot be read, it counts as over the limit.
3. Below both `max_5h_pct` and `max_7d_pct`: evaluates each PR with news through the runner, read-only (reviewed PRs take the light path), and shows a desktop notification. Each report stays unread in `prw check` and `inbox.md` until `prw ack <PR>`. PRs the check stopped watching are not evaluated.
4. Otherwise: only notifies about news not notified before, and about PRs the check stopped watching, and leaves them in `inbox.md` for the next time the user asks.

The schedule keeps `PR_WATCH_DIR`, the runner's own variables and `schedule_env`, so it watches with the same state and the same agent account it was installed from.
