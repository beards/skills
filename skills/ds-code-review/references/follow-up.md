# Follow-up review

A **Follow-up review** reviews a change again after a finished review. It covers the **delta** (what changed since the last round) and the problems the last round left open. Everything in the other reference files still applies; this file says only what changes. Whoever the Depth assigns to a step does it here as well: a follow-up adds no subagents of its own.

## Set up

1. **Rounds.** Remove any worktree still listed in `$STATE/worktrees.md`, then move everything in `$STATE` except `rounds/` and `clones/` into `$STATE/rounds/<n>/`, where `<n>` is one more than the highest round already there. Call that directory `$PREV`. When posted comments are missing from `$PREV/posted.md`, rebuild it from the PR's comments by the reviewing account, matching each to an entry by location and title.
2. **Goal.** Fetch the PR description and every ticket `goal.md` cites again. Copy `$PREV/goal.md` and compare what the change must achieve, by reading, not by hash: a description that only reports progress, fixes, tests or wording leaves the Goal as it was.
3. **Delta**, from the merge-base and head in `$PREV/state.md`, per member in a Review set:
   - Merge-base unchanged: `git diff <old head> <new head>`.
   - Merge-base moved: `git range-diff <old merge-base>..<old head> <new merge-base>..<new head>`. The delta is the new, edited and dropped commits. Commits that changed only by the rebase are not delta. The base's own new commits go to the `drift` lens.
4. **Full review instead** only when what the change must achieve differs, or `range-diff` cannot pair most old commits with new ones. Tell the user which. The delta's size alone is no reason, and neither is an edited description. In a Review set, one such member makes the whole set a full review. A full review started this way, or by `--full`, does steps 1 to 4 from scratch. It uses `$PREV` only to continue the ids and to find posted threads.
5. **Carry over.** Copy `entries/`, `verdicts/`, `evidence/`, `checked.md`, `prior-comments.md`, `prior-match.md`, `dropped/` and `index/` from `$PREV` to `$STATE`. Then delete the copied verdict of every item the table below verifies again, so that one nobody gets to counts as UNVERIFIABLE. Write a new `fact-pack.md` for the new head, never a copy of the old one, with a `## Delta` section that names the delta's commits and changed symbols and links to its diff and call sites. The copied shard folders keep every older link valid. Apply the new fact pack's Review rules to the copied items too: a dropped one that no rule covers any more goes back to `entries/` and is verified.
   A round by an older version of this skill has no `depth:` (treat it as `standard`), and its verdicts name the level under `evidence:` and have no evidence file. Rewrite the header of each verdict you carry over to the format in `references/verify.md`, and save the evidence it quotes to `$STATE/evidence/<id>/`.

## Find

Run both passes on the delta and what depends on it. Look hardest at whether a fix for a previous problem breaks something else.

- A new Finding belongs here only when its cause is in the delta or the delta exposes it.
- New ids continue from the highest id in any round.
- Reopen a `Checked` line, a REFUTED item or a pre-existing item when the delta changes the code, guard, config or test it rests on, directly or through a dependency.
- Match only comments and replies that `$PREV/prior-comments.md` does not have. Leave out the review's own comments in `$PREV/posted.md`.

## Verify previous items

| Last round | This round |
|---|---|
| CONFIRMED must-fix or should-fix, `prior` matches included | verify again |
| UNVERIFIABLE | verify again when the delta touches it or the missing evidence is now available; otherwise carry over |
| REFUTED or pre-existing | carry over unless reopened |
| nit (verified or not) or skipped suspicion | carry over; note whether the delta touches its `cause` |

A member with no delta carries every item over, except one whose thread gained a reply: verify that one again. A resolved thread or a reply that says "fixed" is a claim to check, never evidence.

Give the verifier the entry, `$PREV/verdicts/<id>.md` and the comment thread with its replies. It judges the scenarios at the new head first and reads the replies after. It writes the usual verdict file, plus one header line:

| `status:` | Meaning | `verdict:` |
|---|---|---|
| `fixed` | no scenario happens at the new head | REFUTED |
| `accepted` | the author declined the change, and the reason holds | REFUTED |
| `still-present` | the scenario happens as before | CONFIRMED |
| `partial` | some scenarios remain | CONFIRMED |
| `disputed` | the author declined the change, and the reason does not hold; quote it next to your evidence | CONFIRMED |

## Report

- The header says "Follow-up review, round `<n>`, against `<old head>`" and links `$PREV/report.md`.
- **Previous items** comes before the severity parts: one line each with status, title and comment link. A carried-over item says `carried over`; a nit or suspicion says whether its cause was touched. `still-present`, `partial` and `disputed` items then get the usual block under their severity, once.
- The verdict counts every open item, carried-over ones included. Stats add the count per status.

When the user asks to post, answer each previous item in its own thread from `$PREV/posted.md`: one line for `fixed` or `accepted`, evidence and fix for the rest. New items get new comments. Copy the old lines into the new `$STATE/posted.md`, so the next round finds every thread.
