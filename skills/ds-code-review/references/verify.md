# Verifying Findings

You receive a group of entries, `$STATE/entries/<id>.md`, often in different files. Judge each entry on its own: your job is to **try to refute it**. Start from `$STATE/goal.md` and `$STATE/fact-pack.md`, and read the actual code at head yourself.

**The code is the only fact.** Comments, docstrings, the PR description, error and log messages and test names are claims: check each against the code, and never count one as evidence for a verdict.

## Gather evidence

Pick the strongest evidence the Finding allows:

1. **Reproduce.** Write a failing test or a small script that shows the scenario. Work in your own worktree: `git worktree add --detach $STATE/worktrees/<id> <head sha>`. A verifier handling several entries makes one worktree named after the first entry's id. To compare with the old behaviour, add `$STATE/worktrees/<id>-base` at the merge-base. Append each worktree's path to `$STATE/worktrees.md` as soon as you add it; the orchestrator removes them at the end. Keep every script, command and log that backs a verdict in `$STATE/evidence/<id>/`, never only inside a worktree, so it survives the cleanup.
2. **Run** the existing tests, a local build, or the program itself. A missing runner can be installed inside your worktree (a virtualenv, `npx`, `uvx`); when that is not possible, say so under Method.
3. **Trace** the code path line by line, quoting each `file:line` that carries the scenario.
4. **Point at the thing itself**: the existing utility for a reinvented wheel, the documented rule for a convention breach, the base commit for drift.

To reach a real environment (a running service, a database, a device), use an installed skill or project instruction that covers it. Read-only access and anything local or isolated is fine. Ask the user before anything that changes a shared system: deploying, writing to a shared database, calling an external write API, commenting anywhere. The reviewed branch stays untouched.

## Compare and challenge

- Run the scenario's input through the merge-base as well as the head. When both behave the same, the problem is pre-existing unless the change exposes it further or the Goal requires it fixed. For a replaced dependency or default, try the failures the old one had and the ones the new one brings.
- Look for the strongest disproof before you confirm: validation upstream, a guard, a retry, a transaction, a feature flag, a consumer that tolerates it. A test proves only what it asserts; an error return is not a crash.
- Settle each scenario of the entry on its own. One confirmed scenario does not confirm another; list the ones you could not settle under Evidence.

## Decide

- **CONFIRMED**: your evidence shows the scenario happens.
- **REFUTED**: the code, a test or a guard shows it cannot happen, or it does not matter.
- **UNVERIFIABLE**: the evidence needed is out of reach. Say exactly what would settle it.

Record the **evidence level** (`level:`) your decisive evidence reached, the highest that applies:

- `reproduced`: shown in the running program or a real environment.
- `ran`: a test or script you ran against the real code fails, or passes, exactly as the verdict says.
- `traced`: you walked the code path line by line and quoted each step.
- `pointed`: you quoted the decisive line, rule, utility or commit.

A verdict with none of these is UNVERIFIABLE. When a higher level was within reach and you stopped short, say why under Method.

Then classify a CONFIRMED problem: **pre-existing** if the change neither introduced it, exposed it further, nor made it easier to trigger; otherwise it belongs to this change. Falling short of the Goal always belongs to this change. Re-assess severity (must-fix, should-fix, nit) from what you found. For a REFUTED or UNVERIFIABLE entry, keep the entry's severity: it says how much is at stake if the entry were right.

## Write

`$STATE/verdicts/<id>.md`:

```markdown
verdict: CONFIRMED | REFUTED | UNVERIFIABLE
severity: must-fix | should-fix | nit
pre-existing: yes | no                     (CONFIRMED only)
level: reproduced | ran | traced | pointed (CONFIRMED or REFUTED)
evidence: <path under $STATE>              (required when level is reproduced or ran)
## Finding
<title, location, scenario as you now understand it>
## Method
<what you did, with the commands>
## Evidence
<command output, test results or quoted lines that decide the verdict>
## Fix
<the smallest change that resolves it>
```

The header lines and the `## Finding`, `## Method` and `## Evidence` sections are required: a verdict missing one counts as UNVERIFIABLE. `evidence:` is a path relative to `$STATE`, such as `evidence/F03/run.log`, to a non-empty file.

Return one line: each entry id with its verdict.
