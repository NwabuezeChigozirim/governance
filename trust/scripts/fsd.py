"""Index the requirement IDs in a document someone else wrote (an FSD).

Trust keeps an FSD's own IDs. This finds every requirement the FSD defines: an
ID such as FR-01, NFR-2 or REQ-4.1 at the start of a table row, heading, list
item or line. An ID merely mentioned inside a sentence is not a definition.

    python fsd.py index <fsd.md>
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+(?:\.\d+)*"
_DEFINITION = re.compile(
    rf"^\s*(?:\|\s*|#{{1,6}}\s+|[-*+]\s+|\d+[.)]\s+)?(?:\*\*|__)?({ID})(?:\*\*|__)?(?=[\s|:.)\]—–-]|$)[\s|:.)\]—–-]*(.*)$"
)


def index(text: str) -> tuple[list[dict], list[str]]:
    """Return (requirements in order, IDs defined more than once)."""
    found: list[dict] = []
    seen: set[str] = set()
    duplicates: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        match = _DEFINITION.match(line)
        if not match:
            continue
        rid, rest = match.group(1), match.group(2)
        if line.lstrip().startswith("|"):
            rest = rest.split("|")[0]
        rest = rest.strip().strip("*_").strip()
        if rid in seen:
            if rid not in duplicates:
                duplicates.append(rid)
            continue
        seen.add(rid)
        found.append({"id": rid, "text": rest, "line": number})
    return found, duplicates


def index_file(path: str | Path) -> tuple[list[dict], list[str]]:
    return index(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    if len(argv) != 2 or argv[0] != "index":
        print("usage: fsd.py index <fsd.md>", file=sys.stderr)
        return 2
    try:
        found, duplicates = index_file(argv[1])
    except OSError as exc:
        print(f"Can't read the FSD {argv[1]}: {exc.strerror or exc}.", file=sys.stderr)
        return 2
    json.dump({"requirements": found, "duplicates": duplicates}, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
