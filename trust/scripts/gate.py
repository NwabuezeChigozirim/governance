#!/usr/bin/env python3
"""The GitHub gate: a pull request passes only when its slice is proven and separately checked.

`check` runs in GitHub Actions on the pull request's own code. It works out which slice the
pull request is for, from its branch name (`s3.4-...`) or else its title (`S3.4 ...`), and
passes only when both of these match the code in the pull request:
- the slice's receipt: every check passed on this code, against this contract;
- the separate check: a second agent passed this same receipt and code.

Anything else fails: no slice named, no contract, a missing, stale or failing receipt, or a
missing, stale or failed separate check. Approvals are kept on the owner's machine, not in
the repository, so CI can't read them. It doesn't need to: a receipt can only be made against
a frozen contract, and the receipt names that contract's version, so any change to the
contract after the checks ran makes the receipt stale.

`install` writes the workflow, `.github/workflows/trust-gate.yml`, into a project. The
workflow runs the gate on Linux and Windows. It fetches Trust's own scripts from Trust's
repository at a fixed commit, so a pull request can't change the gate it is judged by.

    python gate.py check   [repo] [--slice S]   pass (exit 0) or fail (exit 1), with the reasons
    python gate.py install [repo] [--ref REF]   write the workflow into the project
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import approvals  # noqa: E402
import receipt as receiptlib  # noqa: E402
import verify as verifylib  # noqa: E402

WORKFLOW = Path(".github") / "workflows" / "trust-gate.yml"
TRUST_REPO = "NwabuezeChigozirim/governance"
FROM_BRANCH = re.compile(r"\A(?:[\w.-]+/)*[sS](\d+)\.(\d+)(?!\d)")
FROM_TITLE = re.compile(r"\A\s*\[?[sS](\d+)\.(\d+)(?!\d)")

TEMPLATE = """\
# Trust's gate. A pull request passes only when its slice's receipt and separate check
# both match the code in the pull request. Written by Trust's gate.py install.
#
# Trust's scripts come from Trust's repository at a fixed commit, not from the pull
# request, so a pull request can't change the gate it is judged by. Make "Trust gate"
# a required check in the branch's protection rules so a red gate blocks the merge.
name: Trust gate

on:
  pull_request:

permissions:
  contents: read

jobs:
  gate:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest]
    runs-on: ${{{{ matrix.os }}}}
    timeout-minutes: 10
    steps:
      - name: Check out the pull request's code
        uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4
        with:
          ref: ${{{{ github.event.pull_request.head.sha }}}}
          path: project
          persist-credentials: false
      - name: Check out Trust
        uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4
        with:
          repository: {repo}
          ref: {ref}
          path: trust-tools
          persist-credentials: false
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5
        with:
          python-version: '3.12'
      - name: Receipt and separate check
        run: python -B trust-tools/trust/scripts/gate.py check project
"""


def slice_named(branch: str | None, title: str | None) -> str | None:
    """The slice a pull request names: its branch first (s3.4-...), then its title (S3.4 ...)."""
    for pattern, text in ((FROM_BRANCH, branch), (FROM_TITLE, title)):
        found = pattern.match(text or "")
        if found:
            return f"S{int(found.group(1))}.{int(found.group(2))}"
    return None


def pull_request(env: dict[str, str]) -> tuple[str | None, str | None]:
    """The pull request's branch and title, as GitHub Actions gives them."""
    title = None
    try:
        event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        title = (event.get("pull_request") or {}).get("title")
    except (KeyError, OSError, ValueError, AttributeError):
        pass
    return env.get("GITHUB_HEAD_REF") or None, title


def check(root: str | os.PathLike, slice_id: str | None) -> tuple[bool, list[str]]:
    """(passed, the lines that say why) for the slice, on the code as committed in this checkout."""
    if slice_id is None:
        return False, ["This pull request doesn't say which slice it is for. Name its branch after the "
                       "slice (s3.4-short-name) or start its title with it (S3.4 ...)."]
    root = approvals.project_root(root)
    if approvals.contract_version(root, slice_id) is None:
        return False, [f"{slice_id}: there's no contract in plan/contracts/{slice_id}.json, so nothing was agreed to prove."]
    receipt, why_receipt = receiptlib.state(root, slice_id)
    verdict, why_verdict = verifylib.state(root, slice_id)
    lines = [f"{slice_id}, receipt: {receipt}. {why_receipt[:1].upper() + why_receipt[1:]}.",
             f"{slice_id}, separate check: {verdict}. {why_verdict[:1].upper() + why_verdict[1:]}."]
    passed = receipt == "proven" and verdict == "pass"
    return passed, lines


def summary(passed: bool, lines: list[str]) -> str:
    head = "Trust gate: passed" if passed else "Trust gate: failed"
    return "\n".join([head, *(f"- {line}" for line in lines)])


def trust_commit() -> str | None:
    """The commit of the Trust checkout this script runs from, if it's a Git checkout."""
    try:
        done = subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"],
                              capture_output=True, text=True)
    except OSError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def install(root: str | os.PathLike, ref: str, repo: str = TRUST_REPO) -> Path:
    """Write the gate's workflow into the project and return its path."""
    if not re.fullmatch(r"[\w./-]+", ref) or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError(f"{ref!r} or {repo!r} isn't a plain Git ref or owner/name")
    target = approvals.project_root(root) / WORKFLOW
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(TEMPLATE.format(repo=repo, ref=ref), encoding="utf-8")
    return target


def option(args: list[str], name: str) -> str | None:
    if name in args:
        at = args.index(name)
        if at + 1 >= len(args):
            raise SystemExit(f"{name} needs a value")
        value = args[at + 1]
        del args[at:at + 2]
        return value
    return None


def main(argv: list[str], env: dict[str, str] | None = None) -> int:
    env = dict(os.environ) if env is None else env
    args = list(argv)
    if not args or args[0] not in ("check", "install"):
        print("usage: gate.py check [repo] [--slice S] | gate.py install [repo] [--ref REF]", file=sys.stderr)
        return 2
    verb = args.pop(0)
    if verb == "install":
        ref = option(args, "--ref") or trust_commit()
        if not ref:
            print("Refused: say which commit of Trust the gate should use, with --ref.", file=sys.stderr)
            return 1
        path = install(args[0] if args else ".", ref)
        print(f"Wrote {WORKFLOW.as_posix()}, using Trust at {ref}. Commit it, push it, and make "
              "\"Trust gate\" a required check on the branch you merge into.")
        return 0
    slice_id = option(args, "--slice") or slice_named(*pull_request(env))
    passed, lines = check(args[0] if args else ".", slice_id)
    text = summary(passed, lines)
    print(text)
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write(text.replace("Trust gate: ", "### Trust gate: ", 1) + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
