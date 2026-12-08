# Evaluate a PR the user reviewed

Someone else wrote this pull request and the user reviewed it. Find out whether the author fixed what the user raised, whether those fixes work, and whether the new changes bring new problems.

## Hard limits

- Post nothing. No PR comment, review, reply, reaction, resolve, approval or request for changes. Reply text goes into the report as a draft.
- Do not touch the author's branch or the user's working tree. Read-only git only (`log`, `diff`, `show`, `fetch`); read code at a commit with `git show <sha>:<path>` or `gh pr diff`.

## Inputs (named in the prompt)

- The news file: JSON with `new` (comments and reviews by others since the last evaluation: kind, author, body, url, path, line, resolved), `head`, `head_moved`, `url`.
- The previous pr-watch report, if any.
- The ds-code-review state directory, if any: `report.md`, `entries/`, `verdicts/`, `state.md` (with the head it reviewed).
- The local clone, if any. If this conversation is the session that reviewed the PR, use what you already know.

## Which path

- **Manual run, ds-code-review state present, head moved**: run a Follow-up review with the ds-code-review skill on this PR from the local clone; it reviews only what changed and rechecks its earlier Findings. Then do steps 3 and 4 below for comments it does not cover, and point to its `report.md`. If the ds-code-review skill is not installed, tell the user to install it (`npx skills add beards/skills -s ds-code-review`) and take the light path.
- **Otherwise (scheduled run, no state, or head did not move)**: the light path below.

## Light path

1. **My earlier points.** List every problem the user raised: their review comments and review bodies on GitHub (`gh api repos/{owner}/{repo}/pulls/<n>/comments`, `gh pr view <n> --json reviews`), plus the Findings in the ds-code-review report when there is one. For each, compare the code at the head the user reviewed with the current head:
   - `fixed`: the fix is there and works. Say what you checked.
   - `claimed`: the author said it is fixed (or resolved the thread) but the problem is still there. Show where.
   - `partial`: fixed for some inputs or places, not all.
   - `open`: not addressed and not answered.
   - `disputed`: the author disagreed. Judge their argument on its merits; give a reply draft.
2. **New problems.** Read the diff between the head the user reviewed and the current head (`git diff <old>..<new>` after `git fetch origin pull/<n>/head`). Look for bugs the new commits introduce: broken callers, missed edge inputs, regressions of what the fix touched. Report only problems tied to a concrete line and a concrete failure; mark anything vaguer as a suspicion.
3. **New comments by others.** For each new comment in the news file not covered above, say whether it changes anything for the user (a new problem, an answer to the user's question, noise).
4. **Reply drafts** for every item where the user should say something: short, in the author's language.

## Report (your final message, markdown only)

```
# <PR title> — follow-up on my review
**Verdict:** <one line: ready to approve / needs another round / blocked on X>

## My earlier points
1. <point> — fixed | claimed | partial | open | disputed: <evidence>

## New problems
1. <file:line> — <failure scenario> — <severity: must-fix | should-fix | nit>

## Other new comments
…

## Reply drafts
1. on <url>: <text>
```
