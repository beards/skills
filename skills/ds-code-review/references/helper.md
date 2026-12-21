# Helper scripts

Optional Python 3 scripts for mechanical work. Each one only reads the repository, the PR or `$STATE`; none of them judges the change. When one is unavailable or fails, do the same work by hand: a nonzero exit means no result, never an empty one.

## review.py

`python3 <skill>/scripts/review.py ACTION REQUEST.json OUT_DIR` reads the action's arguments from the JSON object in `REQUEST.json` and writes `OUT_DIR/result.json`. `OUT_DIR` must not exist yet; the output appears all at once or not at all, so a failed run leaves nothing to clean up.

| Action | Arguments | Result |
|---|---|---|
| `collect` | `repo` (local path), `head`, `base` (refs or SHAs already fetched) | `head`, `sha` (base), `merge` (merge-base). Also writes `diff`, `files` (`--name-status -z`), `commits`, `drift` (base commits since the merge-base, with files) and `ranges` (the patch line range of each file's section in `diff`) into `OUT_DIR`. |
| `github` | `repo` (`owner/repo`), `number` | PR metadata plus every inline comment, review, conversation comment and review thread with its `isResolved`, all pages fetched. |
| `decide` | `state` (absolute `$STATE`); optional `ids` (a Review set member's entry ids); optional `blocking` (from `coverage`) | `result` (the verdict line's rule from `references/report.md`), `blockers`, `should`, `unknown`, `gaps` (what each unknown verdict file lacks) and `entries`. |
| `coverage` | `expected`, `results` (the JSON objects themselves, `references/deep.md`); optional `changed` (behaviour ids the delta touches); optional `evidence_dir` (`$STATE`) | `total`, `complete`, `gaps` per row, and the `blocking` rows. |

`decide` reads `entries/*.md` and `verdicts/*.md` itself. It skips entries marked `verify: skipped`, and counts as UNVERIFIABLE a missing verdict file or one that lacks a header line or section `references/verify.md` requires, or whose `evidence:` path is not a non-empty file inside `$STATE`. It checks that each verdict is complete, not that it is right.

## navigate.py

`python3 <skill>/scripts/navigate.py FILE [--hunks] [--start N --end M] [--limit 5000] [--cursor C]` prints numbered lines of a long file or diff, or with `--hunks` one line per file and hunk header of a diff. When the first line starts with `MORE`, run it again with the same arguments plus the printed `--cursor`; only `END` means the range is done. A hunk header is a hint for where to search, not a list of changed symbols.
