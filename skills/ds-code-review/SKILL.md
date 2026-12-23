---
name: ds-code-review
description: Use when reviewing a pull request or a branch before merge - checking whether it achieves its goal, fixes the root cause, breaks existing behaviour, fails on edge inputs or timing, is over-designed, reinvents existing code, breaks conventions, or collides with newer commits on the target branch - and every serious problem must be verified rather than guessed. Triggers include "review PR 123", "review this branch", "code review", "quick review", "deep review".
license: MIT
compatibility: Requires git. GitHub pull requests also need the gh CLI. The optional helper scripts need Python 3.
---

# ds-code-review

Review a change against its **Goal**, from several **Lenses**, then **verify** every Finding above nit before reporting it. A must-fix or should-fix problem reaches the report only with evidence; nits and Suspicions are listed as not verified, and every concern a finder dismissed is listed with the input it tried.

Paths like `references/lenses.md` are relative to this skill's directory. When you hand a reference file to a subagent, give it the absolute path.

## Ground rules

- **Everything lands on disk.** Every step writes its output to the state directory before the next step starts. Subagents write their full output to the named file and return only a one-line status (file path and counts). The state files, not your context, are the source of truth.
- **Subagents are an Enhancement.** When you can dispatch subagents, run each step below in fresh subagents as described. When you cannot, do the step yourself, following the same reference file and writing the same files; finish and write each finder's file before starting the next.
- **Wait for subagents.** Wait for every subagent you dispatch before you end your turn. When the harness lets you choose, run subagents in the foreground (in Claude Code, `run_in_background: false`, with parallel ones in the same message). A headless run (such as `claude -p`) can stop background subagents soon after your last turn, leaving the review unfinished.
- **The reviewed branch is read-only.** All code reading, test runs and experiments happen in worktrees inside the state directory. Every worktree this skill adds is recorded, one path per line, in `$STATE/worktrees.md` the moment it is created; cleanup removes only those.
- **Model tiers are an Enhancement.** When the harness lets you pick a subagent's model, use the tier the step names: *strongest* or *standard*. Effort is never lowered: run every subagent at high effort or above, because lower effort skips required work such as fetching tickets and searching call sites. A harness without a model choice uses its default for every step.
- **Steps can run elsewhere.** When the user's or project's agent instructions name a command for running a step (`goal-and-facts`, `find`, `verify`, `report`), dispatch that step's subagents through it, giving each the same reference file (absolute path), `$STATE` and inputs, and asking for the same output files and one-line status. Check the output files exist before ticking the step.
- **Record usage.** When the harness reports a subagent's token use, append `<step> | <lens or entry ids> | <tier> | <tokens>` to `$STATE/usage.md`. For a step run through an instructed command, write the command's name as the tier and `-` when it reports no tokens. A run that was cut off (a usage limit, a crash) gets its own line marked `interrupted`, with its tokens or `-`; the run that resumes or replaces it gets another.
- **Helper scripts are optional.** `references/helper.md` describes Python scripts for some mechanical work (collecting the diff and PR comments, paging long files, deciding the merge verdict). Use them when `python3` runs; otherwise do the same work by hand.

## Depth

The **Depth** of a review sets how much independent checking it buys. An explicit `--quick`, `--standard` or `--deep` is final: never change it. Without one the request is `auto`: pick the Depth yourself before step 1, from the diff and the PR description. Take the first row that fits:

| Depth | `auto` picks it when the change |
|---|---|
| `deep` | touches a public contract (an API, a data format, a config others rely on), a data migration, concurrency or the release flow; spans repos; or has an impact you cannot bound |
| `quick` | is local, and you can name everything it affects |
| `standard` | is anything else |

Judge what the change does, not its size: one changed line in a public contract is `deep`, and a large formatting-only diff is not.

An `auto` Depth can go up during the review, never down:

- **After step 1**, when the fact pack shows that a deeper row fits. First complete step 1 to the new Depth: Call sites for every changed symbol and, for `deep`, the Coverage inventory.
- **After the finder of a `quick` review**, when it reports a must-fix Finding. Move to `standard`: run the independent `sweep` finder, then continue as `standard`.

Record the requested Depth, the effective Depth and the reason in `state.md`, and update them whenever the Depth goes up.

| | `quick` | `standard` | `deep` |
|---|---|---|---|
| Who works | you alone, no subagents | subagents per step | as standard |
| Finders | one pass over every Lens; the sweep is a self-check | `main`, then an independent `sweep` | as standard, plus the Coverage inventory |
| Verified | must-fix and should-fix, by you | must-fix and should-fix, by fresh verifiers | as standard, plus high-impact Suspicions and `prior` matches |

A `quick` review never dispatches a subagent: wherever this file or a reference file says to dispatch one, do that work yourself. Its report says on the first line that the same agent found and verified every problem. A `deep` review costs roughly twice a `standard` one: follow `references/deep.md` as well, and hand it to every subagent along with its own reference file.

## Step 0: Target, state, resume

1. **Target.** The argument is a PR number, PR URL, or branch, plus optional `--base <ref>`, `--full` (review from scratch even after a finished review), and at most one of `--quick`, `--standard` and `--deep` (see **Depth**). With no argument: if the current branch has a PR (`gh pr view --json number`), review that PR; otherwise review the current branch against the default branch. Other hosting platforms: use an installed skill or project instruction that covers fetching their PRs; otherwise ask the user for the base and head refs. Several PRs (URLs or `owner/repo#n`) form a **Review set**: follow `references/multi-pr.md` as well, and hand it to every subagent along with its own reference file.
2. **Related PRs.** For a single PR, look in its description and commit messages for links to other PRs marked as related in either direction ("depends on", "requires", "part of", "consumers"). Do this now, before the state directory exists and before any ticket is fetched. Add merged or closed ones as Background PRs without asking. For open ones, ask the user whether to review them together; each yes joins the Review set. When nobody can answer, review the one PR and list the open related PRs in the report header. Any second member makes this a Review set.
3. **Target id.** `pr-<number>`, or `branch-<name>` with `/` replaced by `-`; a Review set uses the id `references/multi-pr.md` gives. The id depends only on the target, so a later run finds the same directory.
4. **State directory**, decided by the directory you were invoked in. Inside a git repo: if its `AGENTS.md` or `CLAUDE.md` names a location for working or scratch files *and* `git check-ignore` confirms that location is ignored, use `<that location>/ds-code-review/<target-id>/`; otherwise use `$(git rev-parse --path-format=absolute --git-common-dir)/ds-code-review/<target-id>/`. Outside any repo: `<current directory>/.ds-code-review/<target-id>/`. Call it `$STATE` below; always pass it to subagents as an absolute path. When `$STATE/state.md` exists and its `url:` names a different PR or repository, stop and tell the user; never mix two targets in one directory.
5. **Resolve refs.** When the repo has a remote, fetch the head (`git fetch origin pull/<n>/head` for a GitHub PR) and the base; a local branch with no remote uses the local refs. Record the head SHA and the merge-base.
6. **Preflight.** Empty diff (`git diff <merge-base> <head>`): stop and tell the user. PR merged or closed: tell the user and ask whether to review anyway. Draft PRs are reviewed normally.
7. **Resume.** If `$STATE/state.md` exists (a missing `depth:` means `standard`, a missing `requested:` means `auto`):
   - `--full` given, or a Depth flag different from the recorded `depth:` on a finished review: move the old contents to `$STATE/archive/<old-sha>/` and start over;
   - a step not yet ticked: continue from it at the recorded Depth, following **Heads can move** below when the head moved;
   - every step ticked, head moved: this is a **Follow-up review**. Follow `references/follow-up.md` in place of steps 0.8 to 4, and hand it to every subagent along with its own reference file;
   - every step ticked, same head: tell the user the report is current and give its path.
8. Create `$STATE/head/` as a detached worktree at the head SHA (`git worktree add --detach $STATE/head <sha>`), add its path to `$STATE/worktrees.md`, and write `$STATE/state.md`:

   ```markdown
   target: <target-id>   url: <PR url or ->
   depth: quick | standard | deep   requested: auto | quick | standard | deep   reason: <the row that fits and why, or "explicit"; then each raise and its cause>
   base: <base ref>   merge-base: <sha>   head: <sha>
   - [ ] 1 goal-and-facts
   - [ ] 2 find
   - [ ] 3 verify
   - [ ] 4 report
   ```

   Tick a box only after that step's output files exist, and append ` @<short head sha>` to it.

**Heads can move.** Before each later step, check whether the head moved (`gh pr view <n> --json headRefOid`, or the branch ref). When it did: keep the finished work, append an `## Update` section to `fact-pack.md` with the new commits and their diff, move `$STATE/head` to the new head (`git worktree remove --force`, then add it again), and run every remaining step at the new head. Verifiers therefore judge each entry at the latest head.

## Step 1: Goal and fact pack

Dispatch one *standard*-tier subagent with `references/fact-pack.md`, `$STATE` and the target. It writes `$STATE/goal.md` and `$STATE/fact-pack.md`. In a `quick` review, do this step yourself, and list Call sites only for symbols that are removed or change their signature or behaviour.

When it returns, set the `confirmed:` line of `goal.md` by its `source:`:

- `source: stated` (the PR description, a ticket, a spec or a design doc states what the change must achieve): set `confirmed: not-needed` and carry on without asking.
- `source: inferred` (the Goal had to be pieced together from the title, commits or diff): show the user the Goal section (a few lines) and ask whether it is right. Record their correction and set `confirmed: yes`. When nobody can answer (a CI or scheduled run), set `confirmed: no` and carry on; the report carries that flag at the top.

## Step 2: Find

Two finders run, one after the other, each a *strongest* subagent with `references/lenses.md` and `$STATE`:

1. The `main` finder works through the Lenses `goal`, `regression`, `edge` and `design`, plus `drift` when `fact-pack.md` lists base commits that touch the same files or features, and writes `$STATE/findings/main.md`. When the diff has more than about 1,500 changed lines outside test files (tests, fixtures, snapshots), run two in parallel instead: `main-a` (`goal`, `regression`, `drift`) and `main-b` (`edge`, `design`), each writing its own file.
2. The `sweep` finder writes its own concerns before reading those files, then reviews them, and writes `$STATE/findings/sweep.md`.

A `quick` review runs one finder, yourself: every Lens in order into `$STATE/findings/main.md`, ending with the `sweep` Lens as a self-check. A self-check has no independent view, so it reopens none of your own Checked lines; it only hunts the areas the `sweep` Lens lists, and the reopen test below does not apply to its Checked lines.

Then merge by **root cause**: Findings that one fix would resolve become one entry, wherever they surface. Write each entry to its own file `$STATE/entries/<id>.md` (ids `F01`, `F02`, …):

```markdown
# <title naming the root cause>
- kind: finding | suspicion
- lenses: <every Lens that raised it>
- cause: <file:line>
- severity: <highest among the merged Findings; for a suspicion, what it would be if real>
## Scenarios
- <file:line where it surfaces>: <input or state> → <wrong result>
```

A Suspicion becomes its own `suspicion` entry unless it restates an entry already there. Copy every `## Checked` line into `$STATE/checked.md`, prefixed with its finder, leaving out the lines the sweep finder lists under `## Reopened`. Hold the sweep finder's own Checked lines to the same reopen test (the `sweep` Lens in `references/lenses.md`), judging from each line's text alone: a line that fails becomes a `suspicion` entry, saying which part of the test it failed, in place of its `checked.md` line.

Then match against **prior comments**. Only now, after every finder has finished, read what others have already said on the PR, so that no finder or verifier is steered by it:

1. Collect every comment that raises a problem into `$STATE/prior-comments.md`, one line each: URL, author, location, gist, and whether its thread is resolved or the author replied that it is fixed. On GitHub, read inline review comments, reviews and conversation comments (`gh api --paginate repos/{owner}/{repo}/pulls/<n>/comments`, `.../pulls/<n>/reviews`, `.../issues/<n>/comments`), and thread resolution (`reviewThreads { isResolved }` through `gh api graphql --paginate`); the helper's `github` action fetches all four. Other platforms: use an installed skill or project instruction that covers them; otherwise skip this matching. Comments from people and bots both count; CI status notices and the PR author's own explanations do not.
2. Compare each entry with them by root cause, the same test as merging: one fix resolves both. Record every match in `$STATE/prior-match.md` as `<id> | <kind> | <comment URL> | <entry title>`:
   - `prior`: an open comment already raises it. Keep the entry file and add `- verify: skipped (prior)`; it is reported under Already raised with the comment's link, never as new.
   - `extends`: the entry adds a materially different scenario or a clearly higher severity than the comment. Keep it.
   - `reraised`: the comment's thread is resolved or marked fixed, yet the entry still finds the problem at head. Keep it.

Then set the nits and Suspicions aside. They are not verified: add the line `- verify: skipped (nit)` to every `nit` entry and `- verify: skipped (suspicion)` to every `suspicion` entry. Rank the nits by how much each matters to the Goal and to the code's future readers, writing the order to `$STATE/nits.md`, one id per line.

## Step 3: Verify

Verify the entries in `$STATE/entries/` not marked `verify: skipped`, in two groups: the must-fix entries at *strongest*, and the should-fix entries at *standard*. Split a group only past about fifteen entries, keeping entries with the same `cause` file together; every extra verifier rereads the Goal and the fact pack. Dispatch one fresh verifier subagent per group with `references/verify.md`, `$STATE` and the group's entry ids, in parallel. A verifier writes one `$STATE/verdicts/<id>.md` per entry. It reads only its own entry files, `goal.md`, the fact pack and the code, so it forms its own view of each problem.

In a `quick` review, verify the same entries yourself with `references/verify.md`, after the finder file is written.

## Step 4: Report

Decide the merge verdict from the state files: run the helper's `decide` action on `$STATE`, or apply the verdict rules in `references/report.md` by hand. An entry whose verdict file is missing or lacks a required line counts as UNVERIFIABLE.

Write `$STATE/report.md` following `references/report.md`, from `goal.md`, the verdicts, the skipped entries, `nits.md`, `checked.md` and `prior-match.md`. Reply to the user in their language with: the one-line merge verdict, counts per severity, the must-fix titles, and the path to `report.md`.

Post to the PR only when the user asks. Show them the exact text first and post after they approve it; when the text changes after approval, show it again. A post leaves out the `prior` matches, which others have already raised. Record each posted comment in `$STATE/posted.md` as `<id> | <comment URL>`.

Finally remove the worktrees listed in `$STATE/worktrees.md` (`git worktree remove --force`; they hold only build and test leftovers) and empty that file, keeping every other file in `$STATE`. Evidence lives under `$STATE/evidence/`, outside any worktree, so it outlives the cleanup.
