# Setting up a review

## Step 0: Target, state, resume

1. **Target.** The argument is a PR number, PR URL, or branch, plus optional `--base <ref>`, `--full` (review from scratch even after a finished review) and at most one of `--quick`, `--standard` and `--deep` (see Choose depth in `SKILL.md`). With no argument: if the current branch has a PR (`gh pr view --json number`), review that PR; otherwise review the current branch against the default branch. Other hosting platforms: use an installed skill or project instruction that covers fetching their PRs; otherwise ask the user for the base and head refs. Several PRs (URLs or `owner/repo#n`) form a **Review set**: follow `references/multi-pr.md` as well, and hand it to every subagent along with its own reference file.
2. **Related PRs.** For a single PR, look in its description and commit messages for links to other PRs marked as related in either direction ("depends on", "requires", "part of", "consumers"). Do this first, because it decides the target id, and before any ticket is fetched. Add merged or closed ones as Background PRs without asking. For open ones, ask the user whether to review them together; each yes joins the Review set. When nobody can answer, review the one PR and list the open related PRs in the report header. Any second member makes this a Review set.
3. **Target id.** `pr-<number>` for a PR, or `branch-<name>` with `/` replaced by `-`; a Review set uses the id `references/multi-pr.md` gives. The id depends only on the target, so a later run, and any tool that looks for `pr-<number>`, finds the same directory.
4. **State directory**, decided by the directory you were invoked in. Inside a git repo: if its `AGENTS.md` or `CLAUDE.md` names a location for working or scratch files *and* `git check-ignore` confirms that location is ignored, use `<that location>/ds-code-review/<target-id>/`; otherwise use `$(git rev-parse --path-format=absolute --git-common-dir)/ds-code-review/<target-id>/`. Outside any repo: `<current directory>/.ds-code-review/<target-id>/`. Call it `$STATE` below; always pass it to subagents as an absolute path. When the `url:` in its `state.md` names another PR, repository or branch, stop and tell the user: never mix two targets in one directory.
5. **Resolve refs.** When the repo has a remote, fetch the head (`git fetch origin pull/<n>/head` for a GitHub PR) and the base; a local branch with no remote uses the local refs. Record the head SHA and the merge-base.
6. **Preflight.** Empty diff (`git diff <merge-base> <head>`): stop and tell the user. PR merged or closed: tell the user and ask whether to review anyway. Draft PRs are reviewed normally.
7. **Resume**, when `$STATE/state.md` already exists:
   - **`--full`**, or every step ticked and, on the same head, a depth flag other than the recorded depth: start a full review in a new round (`references/follow-up.md`, Set up, item 1).
   - **A step not ticked**: continue from it at the recorded depth, or at the depth a flag now names. When the head moved since, follow **When the head moves** below.
   - **Every step ticked**, and the head moved, a ticket or the description changed what the change must achieve, or someone replied in a reported thread: a **Follow-up review**. Follow `references/follow-up.md`. It runs at the depth a flag names. Without a flag it keeps the last round's `requested:`, and `auto` picks again from what the delta does.
   - **Every step ticked** otherwise: tell the user the report is current and give its path. When the base gained commits that touch the same files, add a `drift` check of those commits first.
8. **Create** `$STATE/head/` as a detached worktree at the head SHA (`git worktree add --detach $STATE/head <sha>`), record it in `$STATE/worktrees.md`, and write `$STATE/state.md`:

   ```markdown
   target: <target-id>   url: <PR url, or owner/repo:<branch>>
   depth: quick | standard | deep   requested: auto | quick | standard | deep   reason: <one line; add each raise and its cause>
   base: <base ref>   merge-base: <sha>   head: <sha>   round: <n>
   - [ ] 1 goal and fact pack
   - [ ] 2 find
   - [ ] 3 verify
   - [ ] 4 report
   ```

   Tick a step only once its output files exist, and append ` @<short head sha>`.

**When the head moves** during a review: check the PR's head (`gh pr view <n> --json headRefOid`) or the branch ref before steps 2, 3 and 4, and before posting. When it moved, keep the finished work, move `$STATE/head` to the new head, bring the fact pack up to it (`references/fact-pack.md`), review those commits through every Lens and run the remaining steps there. Verify again each verdict the new commits touch. When the head keeps moving, stop at one SHA and name it in the report. Never state a result for a revision nobody read.

## Step 1: Goal and fact pack

Prepare goal.md and fact-pack.md following `references/fact-pack.md`.

After extracting the Goal, set the `confirmed:` line of `goal.md` by its `source:`:

- `source: stated` (the PR description, a ticket, a spec or a design doc states what the change must achieve): set `confirmed: not-needed` and carry on without asking.
- `source: inferred` (the Goal had to be pieced together from the title, commits or diff): show the user the Goal section (a few lines) and ask whether it is right. Record their correction and set `confirmed: yes`. When nobody can answer (a CI or scheduled run), set `confirmed: no` and carry on; the report carries that flag at the top.
