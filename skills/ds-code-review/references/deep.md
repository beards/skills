# Deep review

A `--deep` review adds three things to a standard one: a **Coverage inventory** that shows every changed behaviour was checked from every Lens, verification of high-impact Suspicions, and verification of `prior` matches. Everything in the other reference files still applies; this file says only what changes.

## Coverage inventory (fact-pack subagent, step 1)

Before any finder starts, write `$STATE/coverage/expected.json`: one row per changed behaviour, keyed by a stable id (`B1`, `B2`, …; in a Review set, `<member id>/B1`):

```json
{"B1": {"version": "<head sha>", "callers": ["C1", "C2"], "deps": ["B3"],
        "requirements": ["A1"], "tests": ["T1"], "boundaries": ["B1-retry"]}}
```

- `callers`: ids for the call sites the fact pack lists for this behaviour; write each id next to its line there.
- `deps`: ids of the behaviours or changed providers this one relies on.
- `requirements`: the Acceptance ids in `goal.md` this behaviour carries. Every Acceptance id belongs to some row, including a requirement nothing implements yet.
- `tests`, `boundaries`: optional; a boundary is one outcome row of the "Trace changed boundaries" table in `references/lenses.md` that applies here.

The rows are fixed before finding. A finder that discovers a behaviour adds its row first and then checks it; nobody removes a row.

## Coverage results (finders, step 2)

Each finder also writes `$STATE/coverage/<finder>.json` with, per row it worked: `version`; `callers`, `requirements`, `tests`, `boundaries` each mapping an id to the path, relative to `$STATE`, of the non-empty file that records the check (your findings file, or a log under `evidence/`); and `lenses` mapping each Lens it ran to `{"status": "checked", "evidence": "<path>"}`, `{"status": "blocked", "reason": "<why, and the next check>"}`, or for `drift` only `{"status": "not-applicable", "reason": "<proof, such as: no base commits touch these files>"}`. Leave an unfinished check out; never mark it checked.

The orchestrator merges the finder files into `$STATE/coverage/results.json`, then runs the helper's `coverage` action with `evidence_dir` set to `$STATE` (or compares by hand: every expected id present with a real file, every Lens checked, every row at the current version). It sends the gaps back to the finder that owns them once, asking it to recheck only those, and runs the comparison again. Gaps that remain go to the report under Coverage gaps. A **blocking** gap (a row at an old version, an unchecked caller or requirement, or an unchecked `goal` or `regression` Lens) makes the verdict at best `Needs verification`; pass the helper's `blocking` list to `decide`.

When the head moves, rows at the old version become gaps; a Follow-up review passes the delta's behaviour ids as `changed`, so the helper also reopens every row that depends on them.

## What else is verified

- A `suspicion` entry whose severity would be must-fix and whose scenario names a location and an input is verified with the must-fix group, not skipped. Other Suspicions are skipped as usual.
- A `prior` entry is verified in the group of its severity, not skipped, so the report can say whether the earlier comment still holds. It is still listed under Already raised, never as new.
