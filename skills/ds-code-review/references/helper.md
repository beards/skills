# Optional Python 3 helper

Run `python3 <skill>/scripts/review.py ACTION request.json NEW_DIRECTORY`. Supply a JSON object with these keys. Success publishes result.json and any shards together. Read the summary and query details as needed. Nonzero exit means unavailable, never empty.

- collect takes repo (local path), head and base (fetched refs or SHAs). Resolve with git rev-parse and git merge-base, gather patch, files, commits and drift. The ranges file maps each diff header to inclusive patch line numbers, including rename and binary sections. Treat quoted names as display text. Use the NUL-delimited files list for paths. Check that the fetched SHAs match the PR metadata.
- github takes repo (owner/repo) and number. Use gh pr view and paginated APIs per entries.md. Separate metadata from comments before handing off. Keep the comments away from finders. An empty successful collection is valid.
- decide takes state (the absolute state directory), optional ids (one Review set member's entry IDs) and optional blocking (unresolved gaps that must hold the verdict open). It reads entries/ and verdicts/ itself and applies the verdict rules in report.md. A missing or incomplete verdict file, or a skip marker on anything but a nit or a suspicion, counts as UNVERIFIABLE and is listed under gaps. It checks that each verdict is complete, never that it is right.
- coverage (deep only) takes expected and results objects per deep.md, optional changed (ids whose dependents must be checked again, followed transitively) and evidence_dir (the absolute state directory). With evidence_dir a blank, missing, empty or out-of-tree path is a gap; without it any nonblank string passes. It returns gaps and the blocking rows among them.

## Focused reading

- `python3 <skill>/scripts/navigate.py FILE [--hunks] [--start N --end M] [--limit 5000]` prints numbered lines or a diff overview. If the first line starts with MORE, repeat with the same range and mode plus the printed `--cursor`. Line+offset handles long lines. Only END closes the selected range. A hunk header is a search hint, never a complete symbol inventory. Use direct searches for small inputs.
