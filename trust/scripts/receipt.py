#!/usr/bin/env python3
"""A slice's checks, run on the final code, and the receipt that names exactly which code passed.

`run` takes the slice's frozen contract and runs every criterion's command in the project's
root, one after another. The code must be committed first: a check on code that isn't
committed proves nothing anyone can find again. The receipt, `plan/receipts/<slice>.json`,
records:
- the code's fingerprint: every committed file's path and content, except the receipts;
- the commit it was run on, and the frozen contract's version;
- which checkout it ran in, as a fingerprint of the folder rather than its name, so the
  separate check (verify.py) can refuse to run in the same one;
- each criterion's command, exit code and the end of its output, and whether all passed.

Evidence the contract shows rather than runs ("show:") is listed as shown, not run.

The receipt is stale when the code or the contract changes after the checks ran. `close`
refuses a slice whose receipt is missing, stale or failing, and otherwise says the slice is
proven. The receipt is committed with the code: leaving receipts out of the fingerprint lets
it travel with the code it describes.

    python receipt.py run   [repo] <slice>   run the checks and write the receipt
    python receipt.py close [repo] <slice>   proven, or refused with the reason (exit 1)
    python receipt.py show  [repo] <slice>   the receipt as the owner reads it

The receipt isn't signed. It guards against mistakes and false "done" claims, not forgery.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import approvals  # noqa: E402
import contract as contractlib  # noqa: E402

FORMAT = 1
RECEIPTS = Path("plan") / "receipts"
TIMEOUT = 900
OUTPUT_TAIL = 2000


class ReceiptError(Exception):
    """A check that can't run or a slice that can't close, with the reason in plain words."""


def git(root: Path, *args: str) -> str:
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ReceiptError(f"Git can't be run here ({exc})") from exc
    if done.returncode != 0:
        raise ReceiptError(f"git {' '.join(args)} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout


def receipt_path(slice_id: str) -> str:
    return (RECEIPTS / f"{slice_id}.json").as_posix()


def is_receipt(path: str) -> bool:
    return path.startswith(RECEIPTS.as_posix() + "/")


def uncommitted(root: Path) -> list[str]:
    """Files whose content isn't committed, receipts aside: changed, staged, deleted or new."""
    lines = git(root, "status", "--porcelain", "--untracked-files=all", "--no-renames", "-z").split("\0")
    paths = [line[3:] for line in lines if len(line) > 3]
    return sorted(p for p in paths if not is_receipt(p))


def code_version(root: Path) -> str:
    """The fingerprint of every committed file's path, mode and content, receipts aside.
    Git stores content with normalised line endings, so it's the same on every system."""
    rows = []
    for line in git(root, "ls-tree", "-r", "-z", "HEAD").split("\0"):
        if not line:
            continue
        meta, path = line.split("\t", 1)
        if not is_receipt(path):
            mode, _, blob = meta.split()
            rows.append(f"{mode} {blob} {path}")
    return "sha256:" + hashlib.sha256("\n".join(sorted(rows)).encode("utf-8")).hexdigest()


def tail(text: str) -> str:
    return text if len(text) <= OUTPUT_TAIL else "…" + text[-OUTPUT_TAIL:]


def run_one(root: Path, command: str) -> dict[str, Any]:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
    try:
        done = subprocess.run(command, shell=True, cwd=str(root), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=TIMEOUT, env=env)
        return {"exit": done.returncode, "output": tail((done.stdout or "") + (done.stderr or ""))}
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", "replace")
        return {"exit": None, "output": tail(out + f"\n(stopped after {TIMEOUT} seconds)")}


def run_checks(root: Path, contract: dict[str, Any]) -> list[dict[str, Any]]:
    """Each criterion's command run in the project's root, in order. "show:" evidence is listed, not run."""
    results = []
    for item in contract.get("criteria", []):
        command = str(item.get("command", "")).strip()
        row = {"id": item.get("id"), "kind": item.get("kind"), "text": item.get("text"), "command": command}
        if command.lower().startswith(contractlib.SHOW):
            row.update(result="shown")
        else:
            outcome = run_one(root, command)
            row.update(outcome, result="pass" if outcome["exit"] == 0 else "fail")
        results.append(row)
    return results


def checkout_id(root: Path) -> str:
    """Which folder the code was checked in, without naming it: the same folder gives the same id."""
    place = os.path.normcase(str(Path(root).resolve()))
    return "sha256:" + hashlib.sha256(place.encode("utf-8")).hexdigest()


def frozen_contract(root: Path, slice_id: str) -> tuple[dict[str, Any], str]:
    if slice_id not in approvals.frozen_contracts(root):
        raise ReceiptError(f"{slice_id}'s contract isn't frozen, so there's nothing agreed to check against. "
                           f"The owner freezes it by typing /approve {slice_id}")
    path = root / approvals.CONTRACTS / f"{slice_id}.json"
    return json.loads(path.read_text(encoding="utf-8")), str(approvals.contract_version(root, slice_id))


def run(root: str | os.PathLike, slice_id: str, now: datetime | None = None) -> dict[str, Any]:
    """Run the slice's checks on the committed code and write its receipt."""
    root = approvals.project_root(root)
    contract, contract_version = frozen_contract(root, slice_id)
    dirty = uncommitted(root)
    if dirty:
        shown = ", ".join(dirty[:5]) + (f" and {len(dirty) - 5} more" if len(dirty) > 5 else "")
        raise ReceiptError(f"some changes aren't committed ({shown}). Commit the final code first, "
                           "so the receipt names code that can be found again")
    results = run_checks(root, contract)
    receipt = {
        "format": FORMAT,
        "slice": slice_id,
        "code": code_version(root),
        "commit": git(root, "rev-parse", "HEAD").strip(),
        "contract": contract_version,
        "checkout": checkout_id(root),
        "at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
        "passed": all(row["result"] != "fail" for row in results) and bool(results),
        "results": results,
    }
    target = root / RECEIPTS / f"{slice_id}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return receipt


def read_receipt(root: Path, slice_id: str) -> dict[str, Any] | None:
    try:
        data = json.loads((root / RECEIPTS / f"{slice_id}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def state(root: str | os.PathLike, slice_id: str) -> tuple[str, str]:
    """('proven' | 'missing' | 'stale' | 'failing', the reason in plain words) for the code as committed now."""
    root = approvals.project_root(root)
    receipt = read_receipt(root, slice_id)
    if receipt is None or receipt.get("slice") != slice_id:
        return "missing", f"there's no receipt for {slice_id} yet. Run its checks first"
    if receipt.get("contract") != approvals.contract_version(root, slice_id):
        return "stale", f"{slice_id}'s contract changed after the checks ran, so the receipt is stale"
    try:
        if receipt.get("code") != code_version(root):
            return "stale", "the code changed after the checks ran, so the receipt is stale. Run the checks again"
        dirty = uncommitted(root)
    except ReceiptError as exc:
        return "missing", str(exc)
    if dirty:
        return "stale", (f"there are changes that aren't committed ({', '.join(dirty[:5])}), so the receipt "
                         "doesn't describe this code. Commit them and run the checks again")
    failed = [str(row.get("id")) for row in receipt.get("results", []) if row.get("result") == "fail"]
    if failed or not receipt.get("passed"):
        return "failing", f"{len(failed)} check{'' if len(failed) == 1 else 's'} failed ({', '.join(failed)})"
    return "proven", f"every check passed on commit {str(receipt.get('commit'))[:12]}"


def close(root: str | os.PathLike, slice_id: str) -> str:
    """The proven line, or ReceiptError when the slice can't close."""
    status, reason = state(root, slice_id)
    if status != "proven":
        raise ReceiptError(f"{slice_id} can't close: {reason}")
    return f"{slice_id} is proven: {reason}."


def render(receipt: dict[str, Any]) -> str:
    lines = [f"Receipt for {receipt.get('slice')}: {'passed' if receipt.get('passed') else 'FAILED'}",
             f"Commit {receipt.get('commit')}, checked {receipt.get('at')}",
             f"Code {receipt.get('code')}", "",
             "| Criterion | Result | Command |", "|---|---|---|"]
    for row in receipt.get("results", []):
        command = str(row.get("command", "")).replace("|", "\\|")
        lines.append(f"| {row.get('id')} | {row.get('result')} | `{command}` |")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3) or argv[0] not in ("run", "close", "show"):
        print("usage: receipt.py run|close|show [repo] <slice>", file=sys.stderr)
        return 2
    verb, slice_id = argv[0], argv[-1]
    root = approvals.project_root(argv[1] if len(argv) == 3 else ".")
    try:
        if verb == "run":
            receipt = run(root, slice_id)
            print(render(receipt))
            print()
            print(f"Wrote {receipt_path(slice_id)}. Commit it with the code it describes.")
            return 0 if receipt["passed"] else 1
        if verb == "close":
            print(close(root, slice_id))
            return 0
        receipt = read_receipt(root, slice_id)
        if receipt is None:
            print(f"There's no receipt for {slice_id} yet.")
            return 1
        print(render(receipt))
        print()
        reason = state(root, slice_id)[1]
        print(reason[:1].upper() + reason[1:] + ".")
        return 0
    except ReceiptError as exc:
        print(f"Refused: {exc}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
