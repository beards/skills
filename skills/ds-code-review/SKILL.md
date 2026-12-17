---
name: ds-code-review
description: Use when reviewing a pull request or a branch before merge - checking whether it achieves its goal, fixes the root cause, breaks existing behaviour, fails on edge inputs or timing, is over-designed, reinvents existing code, breaks conventions, or collides with newer commits on the target branch - and every serious problem must be verified rather than guessed. Triggers include "review PR 123", "review this branch", "code review".
license: MIT
compatibility: Requires git. GitHub pull requests also need the gh CLI.
---

# ds-code-review

Review a change against its **Goal**, from several **Lenses**, then **verify** every Finding above nit before reporting it. A must-fix or should-fix problem reaches the report only with evidence; nits and Suspicions are listed as not verified, and dismissed concerns retain their inputs in the audit log.

Paths like `references/lenses.md` are relative to this skill's directory. When you hand a reference file to a subagent, give it the absolute path.

## Ground rules

- **Everything lands on disk.** Every step writes its output to the state directory before the next step starts. Subagents write their full output to the named file and return only a one-line status (file path and counts). The state files, not your context, are the source of truth.
- **Optional enhancements.** Use fresh agents for independent work where available and permitted. Parallelize disjoint modules or verification groups only. Otherwise perform the same passes sequentially, save each output before continuing and label sweep and verification as self-checks in the report. Use available models, preferring stronger reasoning for complex or disputed scenarios.
- **The reviewed branch is read-only.** All code reading, test runs and experiments happen in worktrees inside the state directory.
- **Steps can run elsewhere.** When the user's or project's agent instructions name a command for running a step (`goal-and-facts`, `find`, `verify`, `report`), dispatch that step's subagents through it, giving each the same reference file (absolute path), `$STATE` and inputs, and asking for the same output files and one-line status. Check the output files exist before ticking the step.
- **Record usage.** For each pass including solo work append `<step> | <lens or entry ids> | <tier> | <tokens>` to `$STATE/usage.md`. Use - for unavailable metrics. For a step run through an instructed command, write the command's name as the tier and `-` when it reports no tokens. A run that was cut off (a usage limit, a crash) gets its own line marked `interrupted`, with its tokens or `-`; the run that resumes or replaces it gets another.

Use [scripts/review.py](scripts/review.py) when Python 3 is available for repeatable collection and comparisons. See [references/helper.md](references/helper.md) for JSON formats. The steps below and their references also work manually.

## Step 0: Target, state, resume

1. **Target.** The argument is a PR number, PR URL, or branch, plus an optional `--base <ref>` and an optional `--full` (review from scratch even after a finished review). With no argument: if the current branch has a PR (`gh pr view --json number`), review that PR; otherwise review the current branch against the default branch. Other hosting platforms: use an installed skill or project instruction that covers fetching their PRs; otherwise ask the user for the base and head refs. Several PRs (URLs or `owner/repo#n`) form a **Review set**: follow [references/multi-pr.md](references/multi-pr.md) as well, and hand it to every subagent along with its own reference file.
2. **Target id.** Use the snapshot key from [references/follow-up.md](references/follow-up.md) for every target. Finalize after related PR discovery.
3. **State directory**, decided by the directory you were invoked in. Inside a git repo: if its `AGENTS.md` or `CLAUDE.md` names a location for working or scratch files *and* `git check-ignore` confirms that location is ignored, use `<that location>/ds-code-review/<target-id>/`; otherwise use `$(git rev-parse --path-format=absolute --git-common-dir)/ds-code-review/<target-id>/`. Outside any repo: `<current directory>/.ds-code-review/<target-id>/`. Call it `$STATE` below; always pass it to subagents as an absolute path.
4. **Resolve refs.** When the repo has a remote, fetch the head (`git fetch origin pull/<n>/head` for a GitHub PR) and the base; a local branch with no remote uses the local refs. Record the head SHA and the merge-base.
5. **Preflight.** Empty diff (`git diff <merge-base> <head>`): stop and tell the user. PR merged or closed: tell the user and ask whether to review anyway. Draft PRs are reviewed normally.
   **Related PRs.** For a single PR, look in its description and commit messages for links to other PRs marked as related in either direction ("depends on", "requires", "part of", "consumers"). Do this now, before any ticket is fetched. Add merged or closed ones as Background PRs without asking. For open ones, ask the user whether to review them together; each yes joins the Review set. When nobody can answer, review the one PR and list the open related PRs in the report header. Any second member makes this a Review set.
6. **Pin and refresh.** Apply the snapshot and resume rules in follow-up.md on every run, including before returning a completed report, between steps and immediately before publishing a conclusion. Resolve the Goal in step 1 before deciding reuse. Work in a detached worktree at each pinned head under `$STATE/head/`. Record the round, targets and step checklist in state.md.

## Step 1: Goal and fact pack

Prepare goal.md, fact-pack.md and the expected coverage inventory following [references/fact-pack.md](references/fact-pack.md).

After extracting the Goal, set the `confirmed:` line of `goal.md` by its `source:`:

- `source: stated` (the PR description, a ticket, a spec or a design doc states what the change must achieve): set `confirmed: not-needed` and carry on without asking.
- `source: inferred` (the Goal had to be pieced together from the title, commits or diff): show the user the Goal section (a few lines) and ask whether it is right. Record their correction and set `confirmed: yes`. When nobody can answer (a CI or scheduled run), set `confirmed: no` and carry on; the report carries that flag at the top.

## Choose depth

Default to auto. Accept at most one of `--quick`, `--standard`, `--deep`. `--full` independently disables cached review work. Record requested and effective depth, risk evidence, assignments and escalation reasons in state.md and summarize in the report. Classify by behaviour before finding and reassess as evidence arrives. Use line counts only to partition work.

| Depth | Auto selection | Assignment |
|---|---|---|
| Deep | Public contract, migration, concurrency, release flow, cross-repo or unclear impact | Assign modules and a cross-module contract owner. Use independent sweep and independent verification for every non-nit Finding. |
| Quick | Otherwise local with bounded impact | Main reviewer prepares facts, reviews, performs a second sweep and verifies. Escalate material concerns to at least Standard. |
| Standard | Other feature work | Independent sweep and independent attempts to refute high-impact or disputed entries. Main verifies the rest individually. |

Even for explicit shallow requests, escalate high-risk scope to Deep. Keep every lens, applicable drift, sweep and coverage in all modes. If resources run out, checkpoint outstanding IDs and steps, report gaps and resume later. Never truncate necessary checks to meet a token budget.

## Step 2: Find

Run two passes using [references/lenses.md](references/lenses.md) and the current inventory. Check the snapshot between passes.

1. Main covers goal, regression, edge, design and applicable drift. Write findings/main.md or distinct files per module, plus compact Findings and Checked lines.
2. The `sweep` finder records independent concerns first, then checks compact main results and writes `$STATE/findings/sweep.md`.

Follow [references/entries.md](references/entries.md) to merge roots, handle prior comments and rank nits. Compare expected coverage with actual evidence and dispatch only missing checks, including sweep on newly covered scope. Reconcile new entries after repairs.

## Step 3: Verify

Group non-skipped scenarios by shared root and dependencies. Follow [references/verify.md](references/verify.md) for each. Check all verdict files and coverage again before reporting. Preserve unresolved gaps.

## Step 4: Report

Write `$STATE/report.md` following [references/report.md](references/report.md), from `goal.md`, the verdicts, the skipped entries, `nits.md` and `prior-match.md`. Reply to the user in their language with: the one-line merge verdict, counts per severity, the must-fix titles, and the path to `report.md`.

Post to the PR only when the user asks. Show them the exact text first and post after they approve it. A post leaves out the `prior` matches, which others have already raised. Record each posted comment in `$STATE/posted.md` as `<id> | <comment URL>`.

Finally remove only worktrees logged as created by this round, after saving evidence. Preserve unrelated files and worktrees.
