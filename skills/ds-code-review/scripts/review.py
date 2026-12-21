"""Optional deterministic operations for ds-code-review; see references/helper.md."""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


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
            key, sep, value = line.removeprefix("- ").partition(":")
            if sep and key.strip() and " " not in key.strip():
                header[key.strip()] = value.strip()
    return header, {k: v.strip() for k, v in sections.items()}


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


def check_verdict(header, sections, base):
    """Return what a verdict file lacks; an empty list means it can be counted."""
    status = header.get("verdict")
    if status == "UNVERIFIABLE":
        return []
    if status not in ("CONFIRMED", "REFUTED"):
        return ["verdict"]
    lacks = [s for s in ("Finding", "Method", "Evidence") if not sections.get(s)]
    level = header.get("level")
    if level not in LEVELS:
        lacks.append("level")
    elif level in ("reproduced", "ran") and not evidence_exists(base, header.get("evidence")):
        lacks.append("evidence")
    if status == "CONFIRMED":
        if header.get("severity") not in SEVERITIES:
            lacks.append("severity")
        if header.get("pre-existing") not in ("yes", "no"):
            lacks.append("pre-existing")
    return lacks


def reconcile(state, ids=None):
    """Read entries/ and verdicts/ under $STATE; anything incomplete counts as UNVERIFIABLE."""
    base = Path(state).resolve(strict=True)
    found = {p.stem: p for p in (base / "entries").glob("*.md")}
    if ids is None:
        ids = sorted(found)
    elif not isinstance(ids, list) or len(set(ids)) != len(ids) or set(ids) - set(found):
        raise ValueError("ids must be distinct ids of files in entries/")
    entries, gaps = [], {}
    for key in ids:
        entry, _ = parse(found[key])
        severity = entry.get("severity") or None
        # The skip marker is appended to the entry, so it may sit below its sections.
        marks = re.findall(r"^- verify: *(skipped.*)$", found[key].read_text(), re.M)
        skipped = marks[-1].strip() if marks else ""
        if skipped.startswith("skipped"):
            entries.append({"id": key, "verdict": "skipped", "reason": skipped})
            continue
        path = base / "verdicts" / (key + ".md")
        if not path.is_file():
            gaps[key] = ["missing verdict"]
            entries.append({"id": key, "verdict": "UNVERIFIABLE", "severity": severity})
            continue
        header, sections = parse(path)
        lacks = check_verdict(header, sections, base)
        if lacks:
            gaps[key] = lacks
            entries.append({"id": key, "verdict": "UNVERIFIABLE", "severity": severity})
        elif header["verdict"] == "CONFIRMED":
            entries.append({"id": key, "verdict": "CONFIRMED", "severity": header["severity"],
                            "preexisting": header["pre-existing"] == "yes",
                            "level": header["level"]})
        else:
            entries.append({"id": key, "verdict": header["verdict"], "severity": severity})
    return {"entries": entries, "gaps": gaps}


def merge_verdict(entries, blocking=()):
    """Apply report.md's verdict rules. `blocking` lists --deep coverage gaps that block."""
    blockers, should, unknown, open_risk = set(), set(), set(), False
    for entry in entries:
        verdict = entry.get("verdict")
        if verdict in ("REFUTED", "skipped"):
            continue
        if verdict != "CONFIRMED":
            unknown.add(entry["id"])
            open_risk |= entry.get("severity") in (None, "must-fix")
        elif entry.get("preexisting") is not True:
            if entry.get("severity") == "must-fix":
                blockers.add(entry["id"])
            elif entry.get("severity") == "should-fix":
                should.add(entry["id"])
    if blockers:
        result = "Not ready"
    elif open_risk or blocking:
        result = "Needs verification"
    elif should:
        result = "Ready after should-fix items"
    else:
        result = "Ready to merge"
    return {"result": result, "blockers": sorted(blockers), "should": sorted(should),
            "unknown": sorted(unknown), "blocking": sorted(blocking)}


def decide(state, ids=None, blocking=()):
    """One call for the report: reconcile the state files, then apply the verdict rules."""
    found = reconcile(state, ids)
    return dict(merge_verdict(found["entries"], blocking), **found)


LENSES = ("goal", "regression", "edge", "design", "drift", "sweep")
# Gaps that leave the merge verdict open: stale rows, unchecked callers or requirements, goal and regression.
BLOCKING = ("refresh", "missing", "caller", "requirements", "goal", "regression")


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
    if not expected:
        gaps = {"inventory": ["missing"]}
    blocking = [
        name for name, missing in gaps.items()
        if any(m in BLOCKING or m.split(":")[0] in BLOCKING for m in missing)
    ]
    return {
        "total": len(expected),
        "complete": len(expected) - len(gaps) if expected else 0,
        "gaps": gaps,
        "blocking": sorted(blocking),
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=["collect", "github", "coverage", "decide"],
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
