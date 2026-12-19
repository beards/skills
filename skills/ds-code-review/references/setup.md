## Step 0: Target, state, resume

1. **Target.** The argument is a PR number, PR URL, or branch, plus an optional `--base <ref>` and an optional `--full` (review from scratch even after a finished review). With no argument: if the current branch has a PR (`gh pr view --json number`), review that PR; otherwise review the current branch against the default branch. Other hosting platforms: use an installed skill or project instruction that covers fetching their PRs; otherwise ask the user for the base and head refs. Several PRs (URLs or `owner/repo#n`) form a **Review set**: follow `references/multi-pr.md` as well, and hand it to every subagent along with its own reference file.
2. **Target id.** Use the snapshot key from `references/follow-up.md` for every target. Finalize after related PR discovery.
3. **State directory**, decided by the directory you were invoked in. Inside a git repo: if its `AGENTS.md` or `CLAUDE.md` names a location for working or scratch files *and* `git check-ignore` confirms that location is ignored, use `<that location>/ds-code-review/<target-id>/`; otherwise use `$(git rev-parse --path-format=absolute --git-common-dir)/ds-code-review/<target-id>/`. Outside any repo: `<current directory>/.ds-code-review/<target-id>/`. Call it `$STATE` below; always pass it to subagents as an absolute path.
4. **Resolve refs.** When the repo has a remote, fetch the head (`git fetch origin pull/<n>/head` for a GitHub PR) and the base; a local branch with no remote uses the local refs. Record the head SHA and the merge-base.
5. **Preflight.** Empty diff (`git diff <merge-base> <head>`): stop and tell the user. PR merged or closed: tell the user and ask whether to review anyway. Draft PRs are reviewed normally.
   **Related PRs.** For a single PR, look in its description and commit messages for links to other PRs marked as related in either direction ("depends on", "requires", "part of", "consumers"). Do this now, before any ticket is fetched. Add merged or closed ones as Background PRs without asking. For open ones, ask the user whether to review them together; each yes joins the Review set. When nobody can answer, review the one PR and list the open related PRs in the report header. Any second member makes this a Review set.
6. **Pin and refresh.** Apply the snapshot and resume rules in follow-up.md on every run, including before returning a completed report, between steps and immediately before publishing a conclusion. Resolve the Goal in step 1 before deciding reuse. Work in a detached worktree at each pinned head under `$STATE/head/`. Record the round, targets and step checklist in state.md.

## Step 1: Goal and fact pack

Prepare goal.md, fact-pack.md and the expected coverage inventory following `references/fact-pack.md`.

After extracting the Goal, set the `confirmed:` line of `goal.md` by its `source:`:

- `source: stated` (the PR description, a ticket, a spec or a design doc states what the change must achieve): set `confirmed: not-needed` and carry on without asking.
- `source: inferred` (the Goal had to be pieced together from the title, commits or diff): show the user the Goal section (a few lines) and ask whether it is right. Record their correction and set `confirmed: yes`. When nobody can answer (a CI or scheduled run), set `confirmed: no` and carry on; the report carries that flag at the top.
