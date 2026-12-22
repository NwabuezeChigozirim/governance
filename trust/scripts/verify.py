#!/usr/bin/env python3
"""The separate check: a second agent checks the same code in a clean checkout and records pass or fail.

The author's receipt says which code passed. The separate check runs the same contract's
commands again, somewhere the author's leftovers can't help:
- not in the checkout the receipt was made in;
- only in a clean checkout: nothing changed, nothing new, not even ignored files such as
  build output, so the checks start from the committed code alone;
- only on the exact code and contract the receipt names. Any other version is refused.

The verdict, pass or fail, is written to `plan/receipts/<slice>.check.json`, next to the
receipt it checked. Commit it and push it to the slice's branch. A new receipt or any change
to the code makes it stale.

    python verify.py run   [repo] <slice>   check the slice and record pass or fail
    python verify.py show  [repo] <slice>   the recorded verdict and whether it still matches

Like the receipt, the verdict isn't signed: it guards against mistakes, not forgery.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import approvals  # noqa: E402
import receipt as receiptlib  # noqa: E402

FORMAT = 1


class VerifyError(Exception):
    """A separate check that must not run, with the reason in plain words."""


def verdict_path(slice_id: str) -> Path:
    return receiptlib.RECEIPTS / f"{slice_id}.check.json"


def not_clean(root: Path) -> list[str]:
    """Anything in the checkout that isn't committed code: changes, new files and ignored files."""
    lines = receiptlib.git(root, "status", "--porcelain", "--untracked-files=all", "--ignored",
                           "--no-renames", "-z").split("\0")
    return sorted(line[3:] for line in lines if len(line) > 3)


def receipt_fingerprint(receipt: dict[str, Any]) -> str:
    return approvals.fingerprint(receipt)


def run(root: str | os.PathLike, slice_id: str, now: datetime | None = None) -> dict[str, Any]:
    """Check the slice's code against its receipt in this checkout and write the verdict."""
    root = approvals.project_root(root)
    try:
        made = receiptlib.read_receipt(root, slice_id)
        if made is None or made.get("slice") != slice_id:
            raise VerifyError(f"there's no receipt for {slice_id} here. The author runs the checks and "
                              "commits the receipt first")
        if not made.get("checkout"):
            raise VerifyError("the receipt doesn't say which checkout it was made in. The author runs the checks again")
        if made["checkout"] == receiptlib.checkout_id(root):
            raise VerifyError("this is the checkout the author's checks ran in. The separate check runs in a "
                              "clean checkout of its own, for example a fresh clone of the slice's branch")
        leftovers = not_clean(root)
        if leftovers:
            shown = ", ".join(leftovers[:5]) + (f" and {len(leftovers) - 5} more" if len(leftovers) > 5 else "")
            raise VerifyError(f"this checkout isn't clean ({shown}). Check in a fresh clone, so nothing but the "
                              "committed code can make the checks pass")
        code = receiptlib.code_version(root)
        if made.get("code") != code:
            raise VerifyError("this checkout holds a different version of the code from the one the receipt "
                              f"names (commit {str(made.get('commit'))[:12]}). Check out that version")
        contract_version = approvals.contract_version(root, slice_id)
        if contract_version is None or made.get("contract") != contract_version:
            raise VerifyError(f"{slice_id}'s contract here isn't the version the receipt was checked against")
        contract = json.loads((root / approvals.CONTRACTS / f"{slice_id}.json").read_text(encoding="utf-8"))
        commit = receiptlib.git(root, "rev-parse", "HEAD").strip()
    except receiptlib.ReceiptError as exc:
        raise VerifyError(str(exc)) from exc
    results = receiptlib.run_checks(root, contract)
    verdict = {
        "format": FORMAT,
        "slice": slice_id,
        "code": code,
        "commit": commit,
        "contract": contract_version,
        "receipt": receipt_fingerprint(made),
        "checkout": receiptlib.checkout_id(root),
        "at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
        "verdict": "pass" if results and all(row["result"] != "fail" for row in results) else "fail",
        "results": results,
    }
    target = root / verdict_path(slice_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(verdict, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return verdict


def read_verdict(root: Path, slice_id: str) -> dict[str, Any] | None:
    try:
        data = json.loads((root / verdict_path(slice_id)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def state(root: str | os.PathLike, slice_id: str) -> tuple[str, str]:
    """('pass' | 'fail' | 'missing' | 'stale', the reason in plain words) for the receipt and code as they are now."""
    root = approvals.project_root(root)
    verdict = read_verdict(root, slice_id)
    if verdict is None or verdict.get("slice") != slice_id:
        return "missing", f"there's no separate check for {slice_id} yet"
    made = receiptlib.read_receipt(root, slice_id)
    if made is None or verdict.get("receipt") != receipt_fingerprint(made):
        return "stale", "the receipt changed after the separate check, so it must be checked again"
    try:
        if verdict.get("code") != receiptlib.code_version(root):
            return "stale", "the code changed after the separate check, so it must be checked again"
    except receiptlib.ReceiptError as exc:
        return "missing", str(exc)
    if verdict.get("verdict") != "pass":
        failed = [str(row.get("id")) for row in verdict.get("results", []) if row.get("result") == "fail"]
        return "fail", f"the separate check failed ({', '.join(failed) or 'no checks ran'})"
    return "pass", f"the separate check passed on commit {str(verdict.get('commit'))[:12]}"


def render(verdict: dict[str, Any]) -> str:
    lines = [f"Separate check for {verdict.get('slice')}: {str(verdict.get('verdict')).upper()}",
             f"Commit {verdict.get('commit')}, checked {verdict.get('at')}", "",
             "| Criterion | Result | Command |", "|---|---|---|"]
    for row in verdict.get("results", []):
        command = str(row.get("command", "")).replace("|", "\\|")
        lines.append(f"| {row.get('id')} | {row.get('result')} | `{command}` |")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3) or argv[0] not in ("run", "show"):
        print("usage: verify.py run|show [repo] <slice>", file=sys.stderr)
        return 2
    verb, slice_id = argv[0], argv[-1]
    root = approvals.project_root(argv[1] if len(argv) == 3 else ".")
    if verb == "run":
        try:
            verdict = run(root, slice_id)
        except VerifyError as exc:
            print(f"Refused: {exc}.", file=sys.stderr)
            return 1
        print(render(verdict))
        print()
        print(f"Wrote {verdict_path(slice_id).as_posix()}. Commit it and push it to the slice's branch.")
        return 0 if verdict["verdict"] == "pass" else 1
    verdict = read_verdict(root, slice_id)
    if verdict is None:
        print(f"There's no separate check for {slice_id} yet.")
        return 1
    print(render(verdict))
    print()
    reason = state(root, slice_id)[1]
    print(reason[:1].upper() + reason[1:] + ".")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
