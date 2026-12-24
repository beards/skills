# Reviewing a Review set

A **Review set** is several PRs reviewed together, usually one change split across repos (a library and its consumers). Members that are merged or closed are **Background PRs**: they give context, and no problem is reported against them. Everything in the other reference files still applies; this file says only what changes.

## Setting up (orchestrator)

1. **Members.** Each argument is a PR URL or `owner/repo#n`; a bare number means the repo of the current directory. A member that is merged or closed is a Background PR.
2. **Ids.** Give each member the id `<repo>-pr-<n>` (`<owner>-<repo>-pr-<n>` when two members would share one). With several reviewed members, the target id is `group-` followed by their ids, sorted and joined by `+`, so the same set finds the same state directory whatever order it was named in. With one reviewed member and only Background PRs beside it, the target id stays that PR's own `pr-<n>`. First look for a `group-…` directory whose `state.md` lists the same PRs: a set keeps its directory, name included, when a member has merged since and is now a Background PR.
3. **Clones.** For each repo, use a clone in the current directory or a sibling directory whose `origin` remote matches. When there is none, run `gh repo clone <owner/repo> $STATE/clones/<owner>/<repo>` without asking. Reviewed members then get the normal preflight; drop one with an empty diff and tell the user, but keep the target id.
4. **Worktrees.** Every member, Background PRs included, gets `git -C <clone> worktree add --detach $STATE/head/<member id> <its head sha>`, recorded in `$STATE/worktrees.md` with its own clone.
5. **`state.md`** keeps its first line (with `url: -` when the target id starts with `group-`) and lists one line per member, in place of the single target lines: `<member id> | <url> | review or background | base ref and SHA | merge-base | head`. On resume, check each member's URL as for a single PR.

## goal.md and the fact pack

- `goal.md` keeps its template. `## Goal` holds the shared Goal; add `## Per PR` with one line per member saying its part in it, Background PRs marked as such. `source:` is `inferred` when any part had to be inferred.
- `fact-pack.md` gets one `## <member id>` section per member, each pointing to its shards. Search call sites across every member's worktree, so a symbol one PR adds is traced into the PRs that use it. A Background PR's section needs only Refs, Diff and Changed symbols. Each member has its own Review rules, and they apply only to entries whose `cause` is in that member.

## For every subagent

- Code for a member is at `$STATE/head/<member id>/`.
- Write every location as `<member id>/<repo-relative path>:<line>`.
- Finders review all non-background members together, and look hard at where the PRs meet: an API one PR adds and another calls, a config one writes and another reads.
- A verifier makes one worktree per member that holds a `cause` in its group, from that member's clone: `git -C <clone> worktree add --detach $STATE/worktrees/<first id>-<member id> <that member's head>`.

## Attribution and report (orchestrator)

- An entry belongs to the member holding its `cause`. A cause in a Background PR or outside the set belongs to the member whose change exposes it; when none does, it is pre-existing.
- Match prior comments per member, against that PR's own comments. For stacked or sibling changes to shared files, inspect ancestry, simulate integration in isolation and check dependency pins. A clean textual merge does not establish compatibility. Distinguish the supported merge order from arbitrary permutations.
- `report.md`: one header for the whole set (shared Goal, every member with its head, Background PRs listed), then one `## <member id>` section per reviewed member with its own verdict line and all of its own parts: must-fix, should-fix, nit, Suspicions, Checked, Unverifiable, Already raised and Pre-existing. A Suspicion or a Checked line belongs to the member its location is in. One Stats part closes the report.
- Posting to a PR uses only that PR's section.
