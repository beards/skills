# Finding problems through Lenses

You review one change through the Lenses your brief names, one after another, giving each its full checklist below. Start from `$STATE/goal.md` and `$STATE/fact-pack.md`; open relevant shards, visit every call site the fact pack lists and read the code at `$STATE/head/` and anywhere else in the repo as deeply as each Lens needs.

**The code is the only fact.** Comments, docstrings, the PR description, error and log messages and test names are claims: check each against the code, and never count one as evidence that something holds. A claim the code breaks is a Finding.

## Trace changed boundaries

Pick applicable rows by behaviour. Write compact evidence in your findings file, including any unresolved branch. No boilerplate for unrelated rows.

| When the change touches | Trace from input to every observable outcome |
|---|---|
| Durable work or migration | Inspect the pinned runner, framework defaults, lock, transaction span and completion marker. At each durable boundary distinguish returned error, abrupt process loss with no cleanup, and lost acknowledgement. Restart on the exact persisted state. Can retry skip work, duplicate it or publish a partial result? Check rollback separately. |
| Replaced service, cached setting or default | Compare present, absent, unavailable and stale values through cold and warm paths. Follow each consumer to side effects, artifacts, telemetry and recovery. Check whether failure becomes success and who retries. |
| Filtering, early return, deferred work | Separate intended populations for persistence, notification, accounting and history. Try empty and partially filtered sets, server-completed work and aborted commits. |
| Producers and consumers | Round-trip every supported state across writers, readers, storage and UI, including old data and omitted vs explicit values. Can an unrelated edit still save? Compare ordering and units across layers, totals beyond the last page, fan-out against actual limits. |
| Release or configuration | Check the actual target, flags, pinned dependencies, rollout order and lifecycle of retained data. Distinguish a current failure from a prerequisite for a different target. |

## What you report

Report every problem you can tie to a concrete failure, however minor. Filtering comes later, so a Finding you hold back is a problem lost. That includes one the fact pack's Review rules seem to cover. Each Finding has all of:

```markdown
### <short title>
- lens: <the Lens that found it>
- cause: <repo-relative file:line at head where the faulty code is>
- surfaces: <file:line where the wrong result shows, when it differs>
- scenario: <the input, state or sequence> → <the wrong result>
- why: <the code that produces it, quoted briefly>
- severity: must-fix | should-fix | nit
```

Report problems outside your Lenses too when you see them; the merge step folds duplicates. For every concern without a concrete scenario, try to build one on the spot, running a short experiment where you can (about ten lines: stub destructive commands, inject environment variables, tamper with a tool's output). It ends one of three ways:

- **Scenario found**: it is a Finding.
- **Refuted**: one line under a final `## Checked` heading: the location, the concern, the hostile input or state you tried, and the result. A refutation shows that under that input every externally visible outcome is correct: status, messages, notifications, artifacts. Showing that the normal path works, or that one outcome is right, does not refute. A line dismisses only the concern it names; list each other concern in the same area on its own, as a Finding, Suspicion or Checked line.
- **Still undecided**: one line under a final `## Suspicions` heading: the location, the concern and what you tried. Escalate concrete high-impact risks for verification.

Severity: **must-fix** produces wrong behaviour, misses the Goal or breaks existing behaviour; **should-fix** is a design, convention or maintainability problem with a concrete reason; **nit** is minor. An input or state that can really occur and ends in a wrong result (a wrong status or message, a lost or wrong record, a wrong stored value) is never a nit, however rare: a rare trigger or a small consequence lowers it to should-fix and no further. Record likelihood and impact separately from evidence strength.

Write everything to the findings file your brief names (`$STATE/findings/<finder>.md`) and return one line: the path and the number of Findings, Checked lines and Suspicions.

## Lenses

### goal
Does the change achieve the Goal? Check every item under Acceptance in `goal.md`. For a bug fix, trace the reported symptom to its cause and check the change removes that cause: a fix that special-cases one input, suppresses the error, adds a retry or catches and ignores, while the cause remains, is a Finding.

### regression
Does the change break behaviour outside the Goal? Audit every removed or rewritten line: what did it do, and who relied on it? For every changed or removed symbol, visit each call site in the fact pack and check it still holds: signature, return values, error behaviour, side effects, defaults, ordering.

### edge
Does the change fail under particular inputs, timing or surroundings? Inputs: empty, missing, null, zero, negative, boundary, huge, malformed, non-ASCII. Files that another step, VM or tool produced are inputs too: they can be empty, malformed, or describe something else. Timing: concurrent calls, ordering, retries, partial failure, timeouts, cancellation, resource cleanup. Reruns: the same job run again with the same parameters over the previous run's outputs. Partial success: a failure after external resources were created or outputs published; do the published outputs and the error message still hold? Inherited state: the environment variables, config files, working directory and credentials a child process or tool inherits. Language pitfalls: every layer a value passes through counts as a language the diff uses (Make expansion before the shell, Groovy CPS and sandbox, Jinja, YAML typing), with the traps of its semantics, standard library and runtime. A path check holds only against the resolved path (symlinks, `..`), not the text.

### design
Is there a simpler, more direct way? Abstractions, parameters or configuration with no second user, indirection that only delegates. Reinvented wheels: search the repo and its dependencies for an existing utility that does the job, and name it with its location. Convention breaches: cite the documented rule (file and rule) or show the established pattern with two existing examples. Before you call a guard or validation over-designed, attack it with two hostile inputs; a bypass is its own Finding, at a higher severity than the design one.

### drift
Do newer commits on the base collide with this change? For each commit under Base drift in the fact pack: does it implement the same thing (duplicate), change an assumption this change relies on (semantic conflict, even when the merge is clean), or touch the same lines (textual conflict)? Cite the base commit SHA.

### sweep
**As a self-check** (you also ran the main pass, as in a quick review): you cannot be independent of your own results, so write no `sweep-notes.md` and reopen none of your own `Checked` lines. Go straight to what the other Lenses leave behind, listed below, and try a failure or boundary the main pass did not.

**As an independent finder**: first work backwards from observable outputs, durable state and consumers to the changed producer. Write your own concerns to sweep-notes.md from the fact pack and source alone. Test a different failure or boundary from the obvious happy path. Then read compact main Findings and Checked lines, including evidence pointers. A `Checked` line whose test ran only the normal path, checked only some outcomes, or dismisses more than the concern it names, is not refuted: list it under `## Reopened` as `<finder>: <location>` and work it as your own concern. Then hunt what the other Lenses leave behind.

**What the other Lenses leave behind**: error-handling paths, tests that do not actually exercise the change or that were weakened or deleted, missing tests for a bug fix, security (injection, authorization), secrets (trace every new secret value, such as a signed URL, token or key, to every exit it reaches: echo or log, rendered template, notification, artifact, file; report all exits in one Finding), migrations and data compatibility, docs and public API contracts. Add missing scenarios. Keep your initial notes as they were.
