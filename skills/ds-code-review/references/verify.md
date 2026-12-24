# Verifying Findings

Receive only IDs, relevant acceptance clauses, scenarios with locations, pinned versions and index paths. Try to refute each scenario directly from source. Form your own judgment before comparing any author objection. Reuse test logs only with identical SHA set, environment, command and inputs and sufficient assertions. Otherwise rerun. Keep every script, log and output you rely on in `$STATE/evidence/<id>/`: worktrees are deleted at the end, evidence is not.

**The code is the only fact.** Comments, docstrings, the PR description, error and log messages and test names are claims: check each against the code, and never count one as evidence for a verdict.

## Gather evidence

Pick the strongest evidence the Finding allows, and save it under `$STATE/evidence/<id>/`:

1. **Reproduce.** Write a failing test or a small script that shows the scenario. Work in your own worktree: `git worktree add --detach $STATE/worktrees/<id> <head sha>`. A verifier handling several entries makes one worktree named after the first entry's id. To compare with the old behaviour, add `$STATE/worktrees/<id>-base` at the merge-base. Add a line `<clone> | <path>` to `$STATE/worktrees.md` for each worktree before you use it; the main reviewer removes them at the end. A test that must sit in the source tree to run goes in the worktree, with a copy in `$STATE/evidence/<id>/`.
2. **Run** the existing tests, a local build, or the program itself. A missing runner can be installed inside your worktree (a virtualenv, `npx`, `uvx`); when that is not possible, say so under Method.
3. **Trace** the code path line by line, quoting each `file:line` that carries the scenario.
4. **Point at the thing itself**: the existing utility for a reinvented wheel, the documented rule for a convention breach, the base commit for drift.

To reach a real environment (a running service, a database, a device), use an installed skill or project instruction that covers it. Read-only access and anything local or isolated is fine. Ask the user before anything that changes a shared system: deploying, writing to a shared database, calling an external write API, commenting anywhere. The reviewed branch stays untouched.

## Compare and challenge

1. Establish a reachable input and actual runtime conditions. Name the externally observable consequence. Trace the same input through the merge-base and head including the former provider. For a replacement test both equivalent dependency failures and failures introduced by the new dependency. Identify the changed line that introduces or expands exposure, or the explicit requirement that is missed.
2. Actively seek the strongest disproof: validation, atomicity, retry, alternate output, feature flag, consumer invariant or upstream constraint. A test exercises only its asserted outcomes. An error return does not model sudden termination. Verify library semantics at the pinned version. Record how to distinguish remaining possibilities.
3. Separate a demonstrated malfunction from an inferred expectation. An intentional tradeoff is a defect only with a violated requirement or concrete unintended harm. When only the contract, deployment state or attribution is unknown, say exactly that. A reproduced unchanged defect is pre-existing unless newly exposed or contrary to the Goal.
4. Resolve each scenario separately before merging by the same fix. Preserve disputed and untested sibling scenarios even when another is confirmed. Never promote one successful trace into confirmation of a different outcome.

### Admission to the confirmed list

For a changed default, inspect both its stated purpose and an observable unintended failure. An explicit choice alone neither proves safety nor establishes a bug. A hypothetical deployment, unsupported input, unmeasured timeout or unknown retention obligation needs evidence before promotion. Put conflicting requirements under UNVERIFIABLE with a deciding question. A refuted defect can still merit a concise tradeoff note.

For a build or rollout gate, check the actual target and effective command. A verified blocker of the current target, such as a build that fails, is a must-fix, so the merge verdict counts it even when no runtime defect exists. The report's Stats count it separately. Never turn a future release dependency into a current blocker without evidence.

## Decide

- **CONFIRMED**: your evidence shows the scenario happens.
- **REFUTED**: the code, a test or a guard shows it cannot happen, or that nothing wrong comes of it. A wrong result with a small consequence is CONFIRMED at a lower severity, not REFUTED.
- **UNVERIFIABLE**: the evidence needed is out of reach. Say exactly what would settle it.

Record the **evidence level** (`level:`) your decisive evidence reached, the highest that applies:

- `reproduced`: shown in the running program or a real environment.
- `ran`: a test or script you ran against the real code fails, or passes, exactly as the verdict says.
- `traced`: you walked the code path line by line and quoted each step.
- `pointed`: you quoted the decisive line, rule, utility or commit.

A verdict with none of these is UNVERIFIABLE. When a higher level was within reach and you stopped short, say why under Method.

Then classify a CONFIRMED problem: **pre-existing** if the change neither introduced it, exposed it further, nor made it easier to trigger; otherwise it belongs to this change. Falling short of the Goal always belongs to this change. Re-assess severity from what you found, by the severity rule in `references/lenses.md`: a confirmed wrong result is at least should-fix.

When what you found shows that a Review rule in the fact pack covers the problem, by the test in `references/entries.md`, add the line `rule: "<the rule's words>" (<file>)` to the verdict's header. The main reviewer then moves the entry to `$STATE/dropped/`. A rule never makes a problem REFUTED.

## Write

`$STATE/verdicts/<id>.md`:

```markdown
verdict: CONFIRMED | REFUTED | UNVERIFIABLE
severity: must-fix | should-fix | nit      (CONFIRMED only)
pre-existing: yes | no                     (CONFIRMED only)
level: reproduced | ran | traced | pointed (CONFIRMED or REFUTED)
evidence: <path of a non-empty file, relative to $STATE, such as evidence/F03/run.log>
## Finding
<title, location, scenario as you now understand it>
## Method
<what you did, with the commands>
## Evidence
<command output, test results or quoted lines that decide the verdict; merge-base against head, or the acceptance clause it breaks; the strongest disproof you tried>
## Fix
<the smallest change that resolves it>
```

`evidence:` is required when the level is `reproduced` or `ran`. A verdict that lacks a header line it needs, or its Finding, Method or Evidence section, counts as UNVERIFIABLE.

Return one line: each entry id with its verdict.
