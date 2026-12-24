"""Page through a pinned file or unified diff, without losing the unread tail."""
import argparse
import hashlib
from pathlib import Path


def overview(lines):
    """Emit one indexed line per file, hunk, or non-text change. Never infer symbols."""
    for number, line in enumerate(lines, 1):
        if line.startswith(("diff --git ", "@@ ", "Binary files ", "GIT binary patch",
                            "rename ", "copy ", "old mode ", "new mode ",
                            "deleted file mode ", "new file mode ")):
            yield number, line


def page(path, *, start=1, end=None, limit=5000, cursor=None, hunks=False):
    if start < 1 or (end is not None and end < start) or limit < 64:
        raise ValueError("check range and page size")
    raw = path.read_bytes()
    mode = f"{start}:{end}:{hunks}".encode()
    stamp = hashlib.sha256(mode + b"\0" + raw).hexdigest()[:20]
    line, offset = start, 0
    if cursor:
        saved, n, col = cursor.split(":")
        if saved != stamp:
            raise ValueError("file or range changed, restart this read")
        line, offset = int(n), int(col)
        if line < start or offset < 0:
            raise ValueError("invalid cursor")
    text = raw.decode("utf-8", "backslashreplace")
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    last = min(len(lines), end if end is not None else len(lines))
    rows = overview(lines) if hunks else enumerate(lines, 1)
    result = []
    for n, content in rows:
        if n > last:
            break
        if n < line:
            continue
        if cursor and (n != line or offset > len(content)):
            raise ValueError("invalid cursor")
        cursor = None
        prefix = f"{n}" + (f"+{offset}" if offset else "") + " "
        room = limit - len(prefix) - 1
        if room < 1:
            return result, f"{stamp}:{n}:{offset}"
        piece = content[offset:offset + room]
        result.append(prefix + piece)
        limit -= len(result[-1]) + 1
        if offset + len(piece) < len(content):
            return result, f"{stamp}:{n}:{offset + len(piece)}"
        offset = 0
    if cursor:
        raise ValueError("cursor out of range")
    return result, None


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file", type=Path)
    cli.add_argument("--hunks", action="store_true")
    cli.add_argument("--start", type=int, default=1)
    cli.add_argument("--end", type=int)
    cli.add_argument("--limit", type=int, default=5000, help="characters of numbered text")
    cli.add_argument("--cursor")
    args = vars(cli.parse_args())
    try:
        rows, next_page = page(args.pop("file"), **args)
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
    print("MORE --cursor " + next_page if next_page else "END of selected range")
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
