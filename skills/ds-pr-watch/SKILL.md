---
name: ds-pr-watch
description: Use when the user wants to keep track of GitHub pull requests - their own PRs waiting on reviewers, or others' PRs they reviewed - and be told about new comments or new commits since they last looked, with each new comment judged (is it right, should the code change, how) and each fix to their review checked. Also sets up a schedule that checks every few hours and evaluates only while plan usage is low. Triggers include "watch this PR", "any new comments on my PRs", "did they fix what I raised", "check my PRs", "PR 有新 comment 嗎", "追蹤這個 PR".
license: MIT
compatibility: Requires bash, jq and an authenticated gh CLI (GitHub only). Evaluation runs and the usage gate need the Claude Code CLI; the schedule needs macOS launchd.
---

# ds-pr-watch

Track a set of pull requests, notice what is new on them, and evaluate it:

- **mine** (the user wrote it): judge each new reviewer comment: is it right, should the code change, and how.
- **reviewed** (someone else wrote it, the user reviewed it): did the author fix what the user raised, do the fixes work, did the new commits bring new problems.
- **watch** (neither): only report that something is new.

Paths like `scripts/prw` are relative to this skill's directory. Run `scripts/prw help` for every command.

## Ground rules

- **Nothing reaches another person without the user.** Never post, reply, review, resolve, approve or request changes on a PR. Reply drafts go in reports; post one only after the user approves that exact text. Editing code, committing or pushing to the user's own PR branch also needs the user's go-ahead in this conversation. Never force push, rebase or reset --hard.
- **Checking is free; evaluating costs.** `scripts/prw check` uses only `gh` and spends no model tokens. Evaluate only PRs that have news.
- **Reports live on disk.** Each evaluation writes `<state>/reports/<owner>-<repo>-<n>/<time>.md`. Relay one line per PR and the path; do not paste reports into the conversation.
- **Continue the original session when possible.** An evaluation forks the session that wrote or reviewed the PR (`claude -p --resume <id> --fork-session`), so it starts with that context and leaves the original untouched. It starts fresh when no such session is found, the session is too large (`resume_max_tokens`), or its folder is gone.

## State

`prw` keeps everything in `${PR_WATCH_DIR:-${CLAUDE_CONFIG_DIR:-$HOME/.claude}/pr-watch}`:

- `config.json`: created on first use. `me` (the user's GitHub logins), `clones` (`"owner/repo": "/local/clone"`, needed to read code and ds-code-review state), `gh_account_by_owner` (which `gh` account reads which owner's PRs), `ignore_authors`, `auto_add_mine`, `max_5h_pct` (40), `max_7d_pct` (90), `resume_max_tokens` (150000), `report_language`. When a PR's repo has no `clones` entry, ask the user for the clone path once and add it.
- `watch.json`: per PR its role, the `evaluated` mark (head and newest activity time already judged), the `notified` mark, and the session evaluations continue from.
- `inbox.md`: the PRs with news not yet evaluated, rewritten by every check.

What counts as new: comments, review comments and reviews by anyone other than `me` and bots, newer than the `evaluated` mark; for a reviewed PR, also a head that moved since the head last evaluated. A notification without evaluation does not move the `evaluated` mark, so that news is still new the next time the user asks.

## Add PRs

`scripts/prw add <PR…>` (URL or `owner/repo#n`) sets the role by itself: author in `me` → mine; a review by `me`, or a ds-code-review state in the clone → reviewed; otherwise watch, which you tell the user and offer `prw role <PR> reviewed`. With `auto_add_mine` (the default), every check also adds the user's own open PRs. Add others' PRs only when the user asks.

When the user adds a PR from inside the session that wrote or reviewed it, pass `--here` so evaluations continue from this session. `prw bind <PR> <session-id> [cwd]` pins another one. Otherwise `prw find-session` looks for Claude Code's own PR link (written when Claude creates a PR), then for the session that mentions the PR most.

## Check now (the user asks)

1. `scripts/prw check [PR…]`. It prints one line per PR with news, or `no news`.
2. For each PR with news whose role is mine or reviewed, run `scripts/prw evaluate <PR>` in the background (several PRs: one per process, in parallel). Each prints one line with its report path.
3. Relay those lines. When the user picks items to act on, read that report, then:
   - reply drafts: show the exact text, post only what they approve (`gh api` or `gh pr comment`), one approval per message;
   - code changes on their own PR: continue in the forked session the report names (`cd <dir> && claude --resume <id>`), or do it here in a worktree of the PR branch, and ask before committing and before pushing.

A manual evaluation of a reviewed PR runs a ds-code-review Follow-up review when the clone holds ds-code-review state for it and the head moved. If the ds-code-review skill is missing, the run tells the user to install it (`npx skills add beards/skills -s ds-code-review`) and takes the lighter path: check the user's own earlier comments against the new head and scan the new diff.

## When asked "what is left" (a dispatcher or a status request)

Run `scripts/prw check` (no evaluation) and read `inbox.md`. Report one line per PR with news and ask whether to evaluate them. Evaluation is long: a dispatcher hands it to a worker instead of running it itself.

## Schedule

`scripts/prw schedule install [seconds]` installs a launchd agent (default every 18000 s, five hours) that runs `prw run-scheduled`; `schedule status` and `schedule remove` manage it. Ask the user before installing it. Each run:

1. Checks every watched PR. No news: stops, having spent no model tokens.
2. Reads plan usage (`prw usage`: a one-turn `claude -p` whose `rate_limit_event` reports the 5-hour and 7-day windows).
3. Below both `max_5h_pct` and `max_7d_pct`: evaluates each PR with news, read-only (`--permission-mode dontAsk` and a read-only tool list; reviewed PRs take the light path), and shows a macOS notification.
4. Otherwise, or when usage cannot be read: only notifies about news not notified before and leaves it in `inbox.md` for the next time the user asks.

The schedule covers the config dir it was installed from; install it once per account that should be watched.
