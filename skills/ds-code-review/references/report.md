# Report

Write `$STATE/report.md` in the language the user converses in (their agent instructions decide it; code and identifiers stay as they are), in this order. Every item is one root cause, the unit the verifiers judged; its scenarios are listed under it, never as separate items. Every item, in every section, starts with its entry id (`F07`), so the user can refer to it and find its entry and verdict files.

1. **Header**: target and URL, snapshot link, reviewed head and base SHAs, and the Goal in one or two sentences. When `goal.md` says `confirmed: no`, say so on the first line. When steps ran at different heads (see `state.md`), say which. Give the requested depth, the effective depth and the reason. When an explicit depth is shallower than auto would have picked, add one line that suggests a deeper rerun and names the risk. List open related PRs that were detected but not reviewed with it.
2. **Verdict**: apply the first matching rule per reviewed member and across the union, once per root ID including prior and carried items. Exclude confirmed pre-existing problems and refutations. Confirmed must-fix → **Not ready**. Pending material concern, UNVERIFIABLE non-nit or required coverage gap → **Needs verification**. Confirmed should-fix → **Ready after should-fix items**. Otherwise **Ready to merge**. Always list blockers AND unknowns with reasons, original impact, pending ranges and how to resolve them.
3. **must-fix**, then **should-fix**: CONFIRMED, not pre-existing, one block each:

   ```markdown
   ### <id> <title naming the root cause>
   `cause file:line` · lens: <lenses>
   - <where it surfaces>: <input → wrong result>

   **Evidence** (<evidence level>): <the decisive evidence, short; method in one line>

   **Fix**: <smallest change>
   ```

   When `prior-match.md` marks the item `extends` or `reraised`, add a line linking the comment: "Extends <link>" or "Raised before and marked resolved, still present at head: <link>".

   For a GitHub PR, link locations as permalinks with the full head SHA.
4. **nit**: inside `<details><summary>nit, not verified (<n>)</summary>…</details>`, in the order of `nits.md`, one line each with its location and entry id, under a first line saying they were not verified and may be wrong. CONFIRMED items the verifier rated nit follow, marked `verified`.
   **Suspicions** follow in the same form: `<details><summary>suspicion, not verified (<n>)</summary>…</details>`, one line each with its location, entry id, the concern and what the finder tried.
   **Checked** links to checked.md, coverage records, index, usage and verdicts for full evidence.
5. **Unverifiable**: one line each, with what would settle it.
6. **Already raised**: the `prior` matches, one line each with the comment's link. Link to the verdict or skipped status by ID.
7. **Pre-existing problems**: one line each.
8. **Stats**: Show distinct confirmed current functional roots and integration blockers separately. A blocker still affects the merge decision. Keep tradeoffs, unknowns and prior behaviour out of the functional count. Then list Findings raised, already raised by others, refuted, confirmed (with the count per evidence level), unverifiable, nits and Suspicions (not verified), concerns dismissed by finders; path to `$STATE`.

Include a short base → head comparison or the violated acceptance clause and the strongest countercheck in each confirmed item. Link the detailed trace instead of copying it. Keep conditional release gates separate from defects in the current target.

Before delivery, verify every artifact link resolves and every reviewed identity and SHA matches the pinned manifest. Repair missing artifacts or mark the affected scope pending.

Refuted Findings stay out of the report; their verdict files remain in `$STATE/verdicts/`.
