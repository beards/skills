# Goal and fact pack

You prepare the ground for a code review, doing both sections below in order, or only the one your task names. You record facts; you make no judgement about whether the change is good. Code is checked out at `$STATE/head/`.

## 1. Find the Goal

Read every source below; each one adds context. This section is complete when every reference found is either listed under Sources (fetched) or under Unresolved (with the reason):

1. **The PR itself**: title, description, linked issues (`gh pr view <n> --json title,body,closingIssuesReferences,commits`). For a branch with no PR: commit messages and the branch name.
2. **Tickets** referenced anywhere above (`#123`, `PROJ-456`, URLs). Fetch each one through, in order:
   - the project's `AGENTS.md` / `CLAUDE.md`, if it says how tickets are fetched;
   - an installed skill whose description says it fetches tickets or issues from a tracker;
   - a generic CLI that matches the reference (`gh issue view`, `glab issue view`);
   - otherwise list the reference as unresolved.
   Follow links one level further when a ticket points at a parent epic, a bug report or a design doc.
3. **Specs** in the repo matching the branch or ticket (`docs/`, `specs/`, `.scratch/`).

Write `$STATE/goal.md`:

```markdown
source: stated | inferred
confirmed: pending
kind: feature | bugfix | refactor | other
## Goal
<2-5 sentences: what the change must achieve. For a bug: the symptom, and the expected behaviour.>
## Acceptance
- <stable ID, quoted requirement and source reference>
## Sources
- <url or path and revision or digest> — <what it contributed>
## Unresolved
- <references you could not fetch>
```

`source: stated` when the PR description, a fetched ticket, a spec or a design doc says plainly what the change must achieve (for a bug: the symptom and the expected behaviour). Otherwise `source: inferred`: piece the Goal together from the title, commits and diff, and say so in the Goal section.

## 2. Build the fact pack

For an authorized tracker, read each linked issue once per revision and share only its acceptance clauses plus provenance. Offline, preserve unavailable requirements as unknown. If a local call graph already exists, check its version and look up actual changed symbols when this helps discover callers. Verify against pinned base and head. An absent edge is inconclusive. Fall back to scoped Git or ripgrep searches. Do not rebuild graphs or send source externally for discovery.

Write a fresh current fact-pack.md (aim for 1–3k tokens) listing refs, changed behaviours, risk surfaces, unknowns, test entry points and paths to details. Keep it factual. Store the following details under index/<member>/, with a symbol-to-shard map. Refresh affected shards only, referencing immutable unchanged ones by version. Never append historical diffs to the entry point.

- **Patch**: complete git diff --binary and git diff --name-status -z from merge-base to head. Record runner, versions and relevant environment without secret values.

- **Refs**: base, merge-base, head SHAs.
- **Diff**: the command that reproduces it (`git diff <merge-base> <head>`), `--stat` output, and the commit list.
- **Changed symbols**: per file, the functions, types, config keys or endpoints added, changed or removed.
- **Call sites**: for each changed or removed symbol, every place it is used across the repo, found by search: `file:line` plus the calling line quoted. Assign stable caller IDs. Start with git grep at old and new versions across members. Follow interfaces, aliases, dynamic registration, generated bindings and config to implementations. Zero hits alone cannot rule out callers. Record search scope, proven absence or unresolved reachability.
- **Conventions**: paths of files that document how code is written here (`AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `CODING_STANDARDS.md`, linters' configs).
- **Tests**: how the project runs its tests, and which tests touch the changed files.
- **Operational context**: for each changed job, pipeline or script that runs on its own: what triggers it, and who; which parameters come from upstream, and where they are set; which output names or paths are built from values that repeat on a rerun; every external exit (storage, NAS, mail, chat, console log) with its retention or tag; which step cleans up resources created mid-run. Write `none` when the change has no such thing, and `not found` for an item the repo does not show.
- **Base drift**: commits on the base since the merge-base (`git log <merge-base>..<base>`) that touch the same files or symbols, with a one-line summary each. Write `none` when there are none.

Facts only. Opinions about the change do not belong in either file.

## Coverage

Before finding, freeze expected.json from the union of acceptance IDs (including missing implementations), changed behaviours and caller inventory. Key by stable behaviour ID. Include member, version, requirement IDs, symbols, dependencies including provider versions, expected caller IDs, test paths and applicable drift. Reconcile discoveries by adding expectations before checking them. Never derive scope from completed work.

Keep results.json separately. For each behaviour record version, checked caller IDs with evidence paths, tests and outcomes, and goal, regression, edge, design, drift and sweep statuses. For high-risk paths include boundary IDs for distinct outcomes and recovery checks in expected.json. Record the evidence or specific gap for each. Start pending. Require checked with accessible versioned evidence, blocked with reason and next check, or not-applicable with proof (e.g. no relevant drift). For an inapplicable aspect of a required lens, document the check establishing that fact. Store per-finder files and merge centrally.

Use the coverage helper with evidence_dir when possible. Inspect all evidence contents. Compare expected minus evidenced caller IDs as sets per behaviour, plus missing rows, stale versions, invalid paths, unresolved reachability, missing acceptance, blocked tests and incomplete lenses. Recheck only gaps. Keep unfillable gaps and concrete next steps for the report.
