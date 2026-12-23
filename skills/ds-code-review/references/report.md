# Report

Write `$STATE/report.md` in the language the user converses in (their agent instructions decide it; code and identifiers stay as they are), in this order. Every item is one root cause, the unit the verifiers judged; its scenarios are listed under it, never as separate items. Every item, in every section, starts with its entry id (`F07`), so the user can refer to it and find its entry and verdict files.

1. **Header**: target and URL, head SHA, and the Goal in one or two sentences. When `goal.md` says `confirmed: no`, say so on the first line; in a `quick` review, say on the first line that one agent found and verified every problem. Give the effective Depth, the requested one (`auto` or the flag) and the reason, from `state.md`. When steps ran at different heads (see `state.md`), say which. List open related PRs that were detected but not reviewed with it. In a review that was not `deep`, add one line suggesting `--deep` when the change touches durable work or migrations, authentication or authorization, concurrency, or a public API or data format.
2. **Verdict**: one line, the first rule that applies, counting only items not pre-existing:
   - `Not ready: <n> must-fix`: a CONFIRMED must-fix.
   - `Needs verification: <ids>`: an UNVERIFIABLE must-fix (or one with no severity), or in a `deep` review a blocking coverage gap (`references/deep.md`). An UNVERIFIABLE should-fix or nit never sets this verdict.
   - `Ready after should-fix items`: a CONFIRMED should-fix.
   - `Ready to merge`: otherwise.
3. **must-fix**, then **should-fix**: CONFIRMED, not pre-existing, one block each:

   ```markdown
   ### <id> <title naming the root cause>
   `cause file:line` · lens: <lenses>
   - <where it surfaces>: <input → wrong result>

   **Evidence** (<level>, `<evidence path, when there is one>`): <the decisive evidence, short; method in one line>

   **Fix**: <smallest change>
   ```

   When `prior-match.md` marks the item `extends` or `reraised`, add a line linking the comment: "Extends <link>" or "Raised before and marked resolved, still present at head: <link>".

   For a GitHub PR, link locations as permalinks with the full head SHA.
4. **nit**: inside `<details><summary>nit, not verified (<n>)</summary>…</details>`, in the order of `nits.md`, one line each with its location and entry id, under a first line saying they were not verified and may be wrong. CONFIRMED items the verifier rated nit follow, marked `verified`.
   **Suspicions** follow in the same form: `<details><summary>suspicion, not verified (<n>)</summary>…</details>`, one line each with its location, entry id, the concern and what the finder tried.
   **Checked** follows from `checked.md`: `<details><summary>checked and dismissed by finders (<n>)</summary>…</details>`, one line each with its location, the hostile input or state tried and the result, so the user can audit each dismissal.
5. **Unverifiable**: one line each, with its severity and what would settle it.
6. **Already raised**: the `prior` matches, one line each with the entry id and the comment's link; not verified, except in a `deep` review, which gives each verdict. **Coverage gaps** follow in a `deep` review, one line each with the next check.
7. **Pre-existing problems**: one line each.
8. **Stats**: Findings raised, already raised by others, refuted, confirmed (with the count per evidence level), unverifiable, nits and Suspicions (not verified), concerns dismissed by finders; path to `$STATE`.

Refuted Findings stay out of the report; their verdict files remain in `$STATE/verdicts/`.
