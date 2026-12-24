# Coverage inventory (deep only)

A deep review also keeps a **Coverage inventory**: every changed behaviour, fixed before finding, with a record of who checked what. It shows what nobody looked at. A filled row shows only that a check was recorded, so read the evidence as well.

## Before finding

Write `$STATE/coverage/expected.json` before any finder starts, one row per changed behaviour with a stable id (`B1`, `B2`, …; in a Review set `<member id>/B1`):

```json
{"B1": {"version": "<head sha>", "callers": ["C1", "C2"], "deps": ["B3"],
        "requirements": ["A1"], "tests": ["T1"], "boundaries": ["B1-retry"]}}
```

- `callers`: ids of the call sites the fact pack lists for the behaviour. Write each id next to its line there.
- `deps`: ids of the behaviours or changed providers it relies on.
- `requirements`: ids under Acceptance in `goal.md`. Each belongs to some row, including one nothing implements yet.
- `tests`, `boundaries`: optional. A boundary is one outcome from the table in `references/lenses.md`.

Never build the rows from work already done. A finder that discovers a behaviour adds its row first, then checks it. Nobody removes a row.

## While finding

Each finder writes `$STATE/coverage/<finder>.json`, with these fields for every row it worked on:

- `version`: the head SHA it read.
- `callers`, `requirements`, `tests`, `boundaries`: id → path, relative to `$STATE`, of a non-empty file that shows that check.
- `lenses`: Lens → `{"status": "checked", "evidence": "<path>"}` or `{"status": "blocked", "reason": "<why, and the next check>"}`. Only `drift` may be `{"status": "not-applicable", "reason": "<proof, such as: no base commits touch these files>"}`.

Leave out what you did not finish.

## After finding

Merge the finder files into `$STATE/coverage/results.json` and run the helper's `coverage` action with `evidence_dir` set to `$STATE`, or compare the two files by hand. Send each gap back once to the finder that owns it, then compare again. When the head moves, and in a follow-up (which carries `coverage/` over), run `coverage` with the ids the new commits touch as `changed`: it lists those rows and every row that depends on them. Set the new head as `version` on these rows only, and check them again.

A gap that remains goes in the report. It is **blocking** when a row is at an old version, or a caller, a requirement, or the `goal` or `regression` Lens is unchecked: pass the helper's `blocking` list to `decide`, and the verdict is at best Needs verification.
