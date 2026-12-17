# Optional Python 3 helper

Run `python3 <skill>/scripts/review.py ACTION request.json NEW_DIRECTORY`. Supply a JSON object with these keys. Success publishes result.json and any shards together. Read the summary and query details as needed. Nonzero exit means unavailable, never empty. Use fresh staging destinations and the same coordinator lock for manual and helper runs.

- branch takes repo (local path), ref and optional owner_repo (owner/repo for remote-backed branches). Use the returned identity verbatim.
- depth takes requested (auto, quick, standard or deep), scope (local, feature or unknown), risks (array of Deep triggers), material and agents (booleans). Supply semantic assessments from the depth table. Record actual execution separately.
- collect takes repo (local path), head and base (fetched refs or SHAs). Resolve with git rev-parse and git merge-base, gather patch, files, commits and drift. Match fetched SHAs to metadata and retain the logical base ref in the snapshot.
- github takes repo (owner/repo) and number. Use gh pr view and paginated APIs per entries.md. Separate metadata from comments before handing off. Hash relevant sorted comment fields including thread state. An empty successful collection is valid.
- key takes snapshot. compare takes old and new snapshots per follow-up.md. Empty actions only mean equal recorded inputs. Check artifacts, environment and depth separately.
- coverage takes expected and results objects per fact-pack.md and optional changed (transitive dependency IDs for invalidating old results before rechecking). Each expected row has version, callers (ID array) and deps (ID array). Each result has version, callers (ID to evidence path), lenses (name to status, evidence or reason object). The helper checks recorded IDs and nonempty pointers. Inspect their contents, tests and completeness manually.
- decide takes entries (one current row per root with id, verdict, final severity for confirmed items and optional boolean preexisting) and gaps (array of unresolved checks). Use skipped only for nits and ordinary suspicions. Run separately per member and for the union using the priority in report.md.
