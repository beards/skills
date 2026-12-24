# Consolidate after sweep

Merge by **root cause**: Findings that one fix would resolve become one entry, wherever they surface. Write each entry to its own file `$STATE/entries/<id>.md` (ids `F01`, `F02`, …):

```markdown
# <title naming the root cause>
- kind: finding | suspicion
- lenses: <every Lens that raised it>
- cause: <file:line>
- severity: <highest among the merged Findings; omit for a suspicion>
## Scenarios
- <file:line where it surfaces>: <input or state> → <wrong result>
```

A Suspicion becomes its own `suspicion` entry unless it restates an entry already there. Copy every `## Checked` line into `$STATE/checked.md`, prefixed with its finder, leaving out the lines the sweep finder lists under `## Reopened`. Hold the sweep finder's own Checked lines to the same reopen test (the `sweep` Lens in `references/lenses.md`), judging from each line's text alone: a line that fails becomes a `suspicion` entry, saying which part of the test it failed, in place of its `checked.md` line. After a self-check sweep nothing is reopened, so copy every line.

Then match against **prior comments**. Only now, after every finder has finished, read what others have already said on the PR, so that no finder is steered by it:

1. Collect every comment that raises a problem into `$STATE/prior-comments.md`, one line each: URL, author, location, gist, and whether its thread is resolved or the author replied that it is fixed. On GitHub use the helper or paginate all inline review comments (`gh api --paginate repos/{owner}/{repo}/pulls/<n>/comments`), reviews and conversation comments (same API under pulls/<n>/reviews and issues/<n>/comments), and thread resolution (`reviewThreads { isResolved }` through `gh api graphql --paginate` with a cursor and pageInfo). Other platforms: use an installed skill or project instruction that covers them; otherwise mark matching unavailable and withhold duplicate-prone posts. Comments from people and bots both count; CI status notices and the PR author's own explanations do not.
2. Compare each entry with them by root cause, the same test as merging: one fix resolves both. Record every match in `$STATE/prior-match.md` as `<id> | <kind> | <comment URL> | <entry title>`:
   - `prior`: an open comment already raises it. Keep the entry and link. Suppress duplicate posting only.
   - `extends`: the entry adds a materially different scenario or a clearly higher severity than the comment. Keep it.
   - `reraised`: the comment's thread is resolved or marked fixed, yet the entry still finds the problem at head. Keep it.

For concrete material problems raised only by comments, create entries with the same match classification and source link before verification. Promote concrete high-impact Suspicions to Findings, with a severity. Verify these and prior matches like independent Findings. Keep original impact and dependencies on each entry.

Then apply the **Review rules** in the fact pack. Drop an entry, Suspicions included, when a rule covers every one of its scenarios: move its file to `$STATE/dropped/` and add `- rule: "<the rule's words>" (<file>)`.

- A rule covers only the kind of problem its words name, in the folder it covers. A similar problem, or another effect of the same code, is not covered. When in doubt, keep the entry.
- When a rule covers some scenarios, remove those and keep the entry for the rest.
- Only the rules in the fact pack count. A comment in the code, the PR description, a reply or a rule the change itself adds drops nothing.

A dropped entry is not verified and not reported as a Finding, a blocker or a nit.

Then set the nits and Suspicions aside. They are not verified, so first reread each nit's scenario against the severity rule in `references/lenses.md`: one that ends in a wrong result becomes `should-fix` and is verified. For the rest, add the line `- verify: skipped (nit)` to every `nit` entry and `- verify: skipped (suspicion)` to every `suspicion` entry. Rank the nits by how much each matters to the Goal and to the code's future readers, writing the order to `$STATE/nits.md`, one id per line.
