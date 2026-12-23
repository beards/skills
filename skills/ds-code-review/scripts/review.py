"""Optional deterministic operations for ds-code-review."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path


def branch(repo, ref, owner_repo=None):
    """Keep the repository and ref distinct even with slashes in either."""

    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).rstrip(
            "\n"
        )

    full = git("rev-parse", "--symbolic-full-name", "--verify", "--end-of-options", ref)
    if not full.startswith(("refs/heads/", "refs/remotes/")):
        raise ValueError("expected a branch ref")
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    return (owner_repo or str(Path(common).resolve())) + ":" + full


def key(snapshot):
    identities = json.dumps(sorted(snapshot["members"]), separators=(",", ":"))
    return hashlib.sha256(identities.encode()).hexdigest()


def compare(old, new):
    """Return all required actions. Empty means equal inputs only."""
    required = ("schema", "skill", "goal", "sources", "comments", "members")
    for snap in (old, new):
        if any(not snap.get(k) for k in required) or snap["schema"] != 2:
            return {"full": "incomplete or incompatible snapshot"}
        for member in snap["members"].values():
            if not all(member.get(k) for k in ("role", "head", "base", "sha", "merge")):
                return {"full": "incomplete member"}
    for field in ("skill", "goal"):
        if old[field] != new[field]:
            return {"full": field}
    if key(old) != key(new):
        return {"full": "membership"}
    actions = {}
    for name, current in new["members"].items():
        previous = old["members"][name]
        if current["role"] != previous["role"]:
            return {"full": "role"}
        if current["head"] != previous["head"]:
            actions.setdefault("delta", []).append(name)
        if any(current[k] != previous[k] for k in ("base", "sha", "merge")):
            actions.setdefault("drift", []).append(name)
    if old["sources"] != new["sources"]:
        actions["check_sources"] = True
    if old["comments"] != new["comments"]:
        actions["match"] = True
    return actions


def evidence_exists(base, pointer):
    if not isinstance(pointer, str) or not pointer.strip():
        return False
    if base is None:
        return True
    try:
        relative = Path(pointer)
        if relative.is_absolute():
            return False
        path = (base / relative).resolve(strict=True)
        return base in path.parents and path.is_file() and path.stat().st_size > 0
    except (OSError, RuntimeError, ValueError):
        return False


def reconcile(candidates, verdicts, evidence_dir):
    """Reject incomplete or contradictory records before counting confirmed roots."""
    base = Path(evidence_dir).resolve(strict=True)
    if not base.is_dir():
        raise ValueError("not an evidence directory")
    if not isinstance(candidates, list) or not all(
        isinstance(key, str) and key.strip() for key in candidates
    ):
        raise ValueError("expected a list of nonblank candidate IDs")
    if len(candidates) != len(set(candidates)):
        raise ValueError("duplicate candidate ID")
    seen = set()
    gaps = {}
    entries = []
    for row in verdicts:
        key = row["id"]
        if key not in candidates or key in seen:
            raise ValueError("unexpected or duplicate verdict: " + key)
        seen.add(key)
        status = row["verdict"]
        item = {"id": key, "verdict": status}
        if status in ("CONFIRMED", "REFUTED"):
            required = ["scenario", "counter", "evidence"]
            if status == "CONFIRMED":
                required.extend(["impact", "delta"])
                if row.get("severity") not in ("must-fix", "should-fix", "nit"):
                    gaps.setdefault(key, []).append("severity")
                if type(row.get("preexisting")) is not bool:
                    gaps.setdefault(key, []).append("preexisting")
                item.update(severity=row.get("severity"), preexisting=row.get("preexisting"))
            if row.get("level") not in ("reproduced", "ran", "traced", "pointed"):
                gaps.setdefault(key, []).append("level")
            for field in required:
                if not isinstance(row.get(field), str) or not row[field].strip():
                    gaps.setdefault(key, []).append(field)
            if "evidence" not in gaps.get(key, []) and not evidence_exists(
                base, row["evidence"]
            ):
                gaps.setdefault(key, []).append("evidence")
        elif status == "skipped":
            if row.get("kind") not in ("nit", "suspicion") or row.get("material") is not False:
                gaps[key] = ["cannot skip material or unclassified item"]
        elif status != "UNVERIFIABLE":
            gaps[key] = ["invalid verdict"]
        if key in gaps:
            item = {"id": key, "verdict": "UNVERIFIABLE"}
        entries.append(item)
    for key in sorted(set(candidates) - seen):
        gaps[key] = ["missing verdict"]
        entries.append({"id": key, "verdict": "UNVERIFIABLE"})
    return {"entries": entries, "gaps": gaps}


def decide(entries, gaps):
    blockers, unknown = set(), set()
    should = False
    for entry in entries:
        verdict = entry.get("verdict")
        if verdict in ("REFUTED", "skipped"):
            continue
        if verdict != "CONFIRMED":
            unknown.add(entry["id"])
        elif entry.get("preexisting", False) is not True:
            if entry["severity"] == "must-fix":
                blockers.add(entry["id"])
            elif entry["severity"] == "should-fix":
                should = True
            elif entry["severity"] != "nit":
                raise ValueError("invalid confirmed severity")
    if blockers:
        result = "Not ready"
    elif gaps or unknown:
        result = "Needs verification"
    elif should:
        result = "Ready after should-fix items"
    else:
        result = "Ready to merge"
    return {
        "result": result,
        "blockers": sorted(blockers),
        "unknown": sorted(unknown),
        "gaps": gaps,
    }


LENSES = ("goal", "regression", "edge", "design", "drift", "sweep")


def coverage(expected, results, changed=(), evidence_dir=None):
    """Expected rows are frozen before finding. Results are keyed by behaviour."""
    gaps = {}
    base = Path(evidence_dir).resolve(strict=True) if evidence_dir is not None else None
    dirty = set(changed)
    consumers = {}
    for name, row in expected.items():
        for dep in row["deps"]:
            consumers.setdefault(dep, set()).add(name)
    todo = list(dirty)
    while todo:
        for consumer in consumers.get(todo.pop(), ()):
            if consumer not in dirty:
                dirty.add(consumer)
                todo.append(consumer)
    for name, row in expected.items():
        actual = results.get(name, {})
        if (
            not row.get("version")
            or actual.get("version") != row["version"]
            or name in dirty
        ):
            gaps[name] = ["refresh"]
            continue
        missing = []
        for caller in sorted(set(row["callers"])):
            if not evidence_exists(base, actual.get("callers", {}).get(caller)):
                missing.append("caller:" + caller)
        for field in ("requirements", "tests", "boundaries"):
            for check in sorted(set(row.get(field, []))):
                if not evidence_exists(base, actual.get(field, {}).get(check)):
                    missing.append(field + ":" + check)
        for lens in LENSES:
            item = actual.get("lenses", {}).get(lens, {})
            if item.get("status") == "checked" and evidence_exists(base, item.get("evidence")):
                continue
            if (
                item.get("status") == "not-applicable"
                and isinstance(item.get("reason"), str)
                and item["reason"].strip()
                and lens == "drift"
            ):
                continue
            missing.append(lens)
        if missing:
            gaps[name] = missing
    return {
        "total": len(expected),
        "complete": len(expected) - len(gaps),
        "gaps": gaps if expected else {"inventory": ["missing"]},
    }


def write_ranges(directory):
    """Map complete file blocks to inclusive patch lines without parsing quoted paths."""
    with (directory / "diff").open("rb") as patch, (directory / "ranges").open("wb") as out:
        start = 0
        header = b""
        for n, line in enumerate(patch, 1):
            if line.startswith(b"diff --git "):
                if start:
                    out.write(f"{start}-{n-1} ".encode() + header)
                start, header = n, line
        if start:
            out.write(f"{start}-{n} ".encode() + header)


def collect(repo, head, base, directory):
    """Resolve local refs once and stream the heavy shards to disk."""

    def git(*args, output=None):
        proc = subprocess.run(
            ["git", "-C", repo, *args], check=True, stdout=output or subprocess.PIPE
        )
        if output is None:
            return proc.stdout.decode().strip()

    def resolve(ref):
        return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}")

    tip, sha = resolve(head), resolve(base)
    merge = git("merge-base", sha, tip)
    for name, args in {
        "diff": ["diff", "--no-ext-diff", "--no-textconv", "--binary", merge, tip],
        "files": ["diff", "--name-status", "-z", merge, tip],
        "commits": ["log", "--oneline", merge + ".." + tip],
        "drift": ["log", "--oneline", "--name-status", merge + ".." + sha],
    }.items():
        with (directory / name).open("wb") as output:
            git(*args, output=output)
    write_ranges(directory)
    return {"head": tip, "base": base, "sha": sha, "merge": merge}


THREADS = """query($owner:String!, $name:String!, $number:Int!, $endCursor:String) {
  repository(owner:$owner,name:$name) {
    pullRequest(number:$number) {
      reviewThreads(first:100,after:$endCursor) {
        nodes { id isResolved comments(first:1) { nodes { url } } }
        pageInfo { hasNextPage endCursor }
      }
    }
  }
}"""


def github(repo, number):
    owner, name = repo.split("/")
    number = str(int(number))

    def gh(*args):
        return json.loads(subprocess.check_output(["gh", *args]))

    metadata = gh(
        "pr",
        "view",
        number,
        "-R",
        repo,
        "--json",
        "title,body,state,author,headRefOid,baseRefName,baseRefOid,closingIssuesReferences",
    )
    data = {"metadata": metadata}
    for endpoint in ("pulls/{}/comments", "pulls/{}/reviews", "issues/{}/comments"):
        path = endpoint.format(number)
        pages = gh("api", "--paginate", "--slurp", f"repos/{repo}/{path}")
        if not pages or not all(isinstance(page, list) for page in pages):
            raise ValueError("missing pages for " + path)
        data[path] = [item for page in pages for item in page]
    pages = gh(
        "api",
        "graphql",
        "--paginate",
        "--slurp",
        "-f",
        "query=" + THREADS,
        "-f",
        "owner=" + owner,
        "-f",
        "name=" + name,
        "-F",
        "number=" + number,
    )
    if not pages or any(page.get("errors") for page in pages):
        raise ValueError("missing thread data")
    threads = [
        page["data"]["repository"]["pullRequest"]["reviewThreads"] for page in pages
    ]
    if threads[-1]["pageInfo"]["hasNextPage"]:
        raise ValueError("incomplete thread data")
    data["threads"] = [item for page in threads for item in page["nodes"]]
    return data


def depth(requested="auto", scope="unknown", risks=(), material=False, agents=False):
    """Use semantic classifications supplied by the reviewer."""
    if requested not in ("auto", "quick", "standard", "deep"):
        raise ValueError("choose one depth")
    if risks or scope not in ("local", "feature"):
        mode, reason = "deep", list(risks) or ["unknown impact"]
    else:
        mode, reason = ("quick" if scope == "local" else "standard"), [scope]
    if mode == "quick" and material:
        mode = "standard"
        reason.append("material concern")
    suggest = None
    if requested != "auto":
        order = ("quick", "standard", "deep")
        if order.index(mode) > order.index(requested):
            suggest = mode
        mode, reason = requested, ["explicit request", *reason]
    sweep = "independent" if agents and mode != "quick" else "self-check"
    return {"mode": mode, "reason": reason, "sweep": sweep, "suggest": suggest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=[
            "branch",
            "collect",
            "github",
            "compare",
            "coverage",
            "decide",
            "reconcile",
            "key",
            "depth",
        ],
    )
    parser.add_argument("request", type=Path, help="JSON object of named arguments")
    parser.add_argument("output", type=Path, help="new artifact directory")
    args = parser.parse_args()
    request = json.loads(args.request.read_text())
    out = args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        parser.error("choose a fresh output directory")
    staging = Path(tempfile.mkdtemp(dir=out.parent))
    try:
        if args.action == "collect":
            request["directory"] = staging
        result = globals()[args.action](**request)
        (staging / "result.json").write_text(
            json.dumps(result, sort_keys=True, indent=2)
        )
        staging.rename(out)
    except BaseException:
        shutil.rmtree(staging)
        raise
    print(args.action, "complete", out / "result.json")
    if args.action == "coverage":
        print(result["complete"], "of", result["total"], "complete")


if __name__ == "__main__":
    main()
