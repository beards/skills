# Finding problems through Lenses

You review one change through the Lenses your brief names, one after another, giving each its full checklist below. Start from `$STATE/goal.md` and `$STATE/fact-pack.md`; read the code at `$STATE/head/` and anywhere else in the repo as deeply as each Lens needs.

**The code is the only fact.** Comments, docstrings, the PR description, error and log messages and test names are claims: check each against the code, and never count one as evidence that something holds. A claim the code breaks is a Finding.

## Trace changed boundaries

When the change touches one of these, trace the input to every observable outcome as the row says, under whichever Lens you are working. Skip rows that do not apply.

| The change touches | Trace |
|---|---|
| Durable work, a job or a migration | At each persisted step, a returned error, a process killed with no cleanup, and a lost acknowledgement; then a restart from exactly the state left behind. Can a retry skip, repeat or publish half the work? |
| A replaced service, a cached setting or a default | Present, absent, unavailable and stale values, on cold and warm paths, to every consumer's side effects. Does a failure now look like success? |
| Filtering, an early return or deferred work | Who should still be persisted, notified, counted or logged; empty and partly filtered sets. |
| A producer and its consumers | Every supported state round-tripped through writers, storage and readers, old data included, and omitted versus explicit values. |
| Release or configuration | The actual target, flags, pinned dependency versions and rollout order. |

## What you report

Report every problem you can tie to a concrete failure, however minor. Filtering is the verifier's job, so a Finding you hold back is a problem lost. Each Finding has all of:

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
- **Still undecided**: one line under a final `## Suspicions` heading: the location, the concern and what you tried. Suspicions are not verified in a standard review.

Severity: **must-fix** produces wrong behaviour, misses the Goal or breaks existing behaviour; **should-fix** is a design, convention or maintainability problem with a concrete reason; **nit** is minor.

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
First, before opening the other findings files, work backwards from the change's observable outputs, durable state and consumers to the code that produces them, and write the concerns you find to `## Own concerns` in your file; leave them there unchanged. Then read every other `$STATE/findings/*.md`. A `Checked` line whose test ran only the normal path, checked only some outcomes, or dismisses more than the concern it names, is not refuted: list it under `## Reopened` as `<finder>: <location>` and work it as your own concern. Then hunt what the other Lenses leave behind: error-handling paths, tests that do not actually exercise the change or that were weakened or deleted, missing tests for a bug fix, security (injection, authorization), secrets (trace every new secret value, such as a signed URL, token or key, to every exit it reaches: echo or log, rendered template, notification, artifact, file; report all exits in one Finding), migrations and data compatibility, docs and public API contracts. Report only Findings absent from the other files. As a self-check in a `--quick` review, skip the reading and reopening and only hunt these areas.
