"""Optional deterministic operations for ds-code-review."""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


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
    if set(old["members"]) != set(new["members"]):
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


LEVELS = ("reproduced", "ran", "traced", "pointed")
SEVERITIES = ("must-fix", "should-fix", "nit")


def parse(path):
    """Split a state file into its `key: value` header lines and its `## ` sections."""
    header, sections, current = {}, {}, None
    for line in path.read_text().splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = ""
        elif current is not None:
            sections[current] += line + "\n"
        else:
            name, sep, value = (line[2:] if line.startswith("- ") else line).partition(":")
            if sep and " " not in name:
                header[name] = value.strip().strip("`")
    return header, {name: body.strip() for name, body in sections.items()}


def check_verdict(header, sections, base):
    """Return what a verdict file lacks; an empty list means it can be counted."""
    status = header.get("verdict")
    if status == "UNVERIFIABLE":
        return []
    if status not in ("CONFIRMED", "REFUTED"):
        return ["verdict"]
    lacks = [name for name in ("Finding", "Method", "Evidence") if not sections.get(name)]
    if header.get("level") not in LEVELS:
        lacks.append("level")
    elif header["level"] in ("reproduced", "ran") and not evidence_exists(base, header.get("evidence")):
        lacks.append("evidence")
    if status == "CONFIRMED":
        if header.get("severity") not in SEVERITIES:
            lacks.append("severity")
        if header.get("pre-existing") not in ("yes", "no"):
            lacks.append("pre-existing")
    return lacks


def judge(path, base):
    """Return the row for one entries/<id>.md and what its verdict file lacks."""
    entry, _ = parse(path)
    row = {"id": path.stem, "verdict": "UNVERIFIABLE", "severity": entry.get("severity")}
    # The skip marker is appended to the entry, so it sits below the sections.
    if re.search(r"^- verify: *skipped", path.read_text(), re.M):
        if entry.get("kind") == "suspicion" or row["severity"] == "nit":
            return dict(row, verdict="skipped"), []
        return row, ["only a nit or a suspicion may skip verification"]
    verdict = base / "verdicts" / path.name
    if not verdict.is_file():
        return row, ["missing verdict"]
    header, sections = parse(verdict)
    lacks = check_verdict(header, sections, base)
    if lacks:
        return row, lacks
    row["verdict"] = header["verdict"]
    if row["verdict"] == "CONFIRMED":
        row.update(severity=header["severity"], preexisting=header["pre-existing"] == "yes",
                   level=header["level"])
    return row, []


def decide(state, ids=None, blocking=()):
    """Apply report.md's verdict rules to entries/ and verdicts/ under the state directory."""
    base = Path(state).resolve(strict=True)
    found = {path.stem: path for path in (base / "entries").glob("*.md")}
    if ids is None:
        ids = sorted(found)
    elif not isinstance(ids, list) or len(set(ids)) != len(ids) or set(ids) - set(found):
        raise ValueError("ids must be distinct ids of files in entries/")
    rows, gaps = [], {}
    for name in ids:
        row, lacks = judge(found[name], base)
        rows.append(row)
        if lacks:
            gaps[name] = lacks
    current = [r for r in rows if r["verdict"] == "CONFIRMED" and not r["preexisting"]]
    unknown = [r for r in rows if r["verdict"] == "UNVERIFIABLE"]
    blockers = [r["id"] for r in current if r["severity"] == "must-fix"]
    should = [r["id"] for r in current if r["severity"] == "should-fix"]
    if blockers:
        result = "Not ready"
    elif blocking or any(r["severity"] not in ("should-fix", "nit") for r in unknown):
        result = "Needs verification"
    elif should:
        result = "Ready after should-fix items"
    else:
        result = "Ready to merge"
    return {"result": result, "blockers": blockers, "should": should,
            "unknown": [r["id"] for r in unknown], "blocking": sorted(blocking),
            "gaps": gaps, "entries": rows}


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
            "collect",
            "github",
            "compare",
            "coverage",
            "decide",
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
    if args.action == "decide":
        print(result["result"])


if __name__ == "__main__":
    main()
