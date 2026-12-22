#!/usr/bin/env python3
"""Each slice's status, worked out from evidence: never typed in, never taken from the chat.

    planned → ticket open → in progress → proven → verified → merged

A slice is at the furthest status whose own evidence is there:
- planned: the slice is in the plan;
- ticket open: GitHub has an issue for it, titled with the slice ("S3.5 ...");
- in progress: a branch or pull request names it (s3.5-... or "S3.5 ...");
- proven: at the tip of such a branch or pull request, the receipt is proven;
- verified: there, the receipt is proven and the separate check passed;
- merged: a merged pull request for it whose merged code was verified.

Nothing else counts. An issue closed by hand isn't "merged", and a merged pull request without
proof stops at whatever its proof shows. The proof is read from the commit itself, in a temporary
checkout of it, with the same rules the GitHub gate uses. When GitHub can't be read, the status
comes from the local files alone and says so: missing evidence never advances a slice.

    python status.py [repo] [--wave W3] [--offline] [--json]
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import approvals  # noqa: E402
import gate  # noqa: E402
import plan as planlib  # noqa: E402
import receipt as receiptlib  # noqa: E402
import verify as verifylib  # noqa: E402

STATUSES = ("planned", "ticket open", "in progress", "proven", "verified", "merged")


class GitHub:
    """Issues and pull requests, read with `gh api`. Tests pass a fake with the same two methods."""

    def __init__(self, repo: str):
        self.repo = repo

    def _get(self, path: str) -> list[dict[str, Any]]:
        done = subprocess.run(["gh", "api", "--paginate", f"repos/{self.repo}/{path}"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        if done.returncode != 0:
            raise RuntimeError(done.stderr.strip() or "gh api failed")
        # --paginate prints one JSON array per page.
        items: list[dict[str, Any]] = []
        decoder, text, at = json.JSONDecoder(), done.stdout.strip(), 0
        while at < len(text):
            page, at = decoder.raw_decode(text, at)
            items.extend(page)
            while at < len(text) and text[at].isspace():
                at += 1
        return items

    def issues(self) -> list[dict[str, Any]]:
        return [{"number": i["number"], "title": i["title"], "state": i["state"]}
                for i in self._get("issues?state=all&per_page=100") if "pull_request" not in i]

    def pulls(self) -> list[dict[str, Any]]:
        return [{"number": p["number"], "title": p["title"], "branch": p["head"]["ref"],
                 "sha": p["head"]["sha"], "state": p["state"], "merged": bool(p.get("merged_at"))}
                for p in self._get("pulls?state=all&per_page=100")]


def github_repo(root: Path) -> str | None:
    """owner/name from the origin remote, when it is on GitHub."""
    try:
        url = receiptlib.git(root, "remote", "get-url", "origin").strip()
    except receiptlib.ReceiptError:
        return None
    found = re.search(r"github\.com[:/]+([\w.-]+/[\w.-]+?)(?:\.git)?/?$", url)
    return found.group(1) if found else None


def local_branches(root: Path) -> dict[str, str]:
    """Every local and remote-tracking branch, by name, with the commit at its tip."""
    out = receiptlib.git(root, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads", "refs/remotes")
    tips = {}
    for line in out.splitlines():
        name, _, sha = line.partition(" ")
        if not name.endswith("/HEAD"):
            tips[name] = sha
    return tips


def has_commit(root: Path, sha: str) -> bool:
    for attempt in range(2):
        try:
            receiptlib.git(root, "cat-file", "-e", f"{sha}^{{commit}}")
            return True
        except receiptlib.ReceiptError:
            if attempt == 0:
                subprocess.run(["git", "-C", str(root), "fetch", "-q", "origin", sha], capture_output=True)
    return False


def proof_at(root: Path, sha: str, slice_id: str) -> tuple[str, str]:
    """('verified' | 'proven' | 'none', why) for the slice in a temporary clean checkout of the commit."""
    if not has_commit(root, sha):
        return "none", f"commit {sha[:12]} isn't available here"
    where = Path(tempfile.mkdtemp(prefix="trust-status-"))
    target = where / "code"
    try:
        receiptlib.git(root, "worktree", "add", "-q", "--detach", str(target), sha)
        receipt, why = receiptlib.state(target, slice_id)
        if receipt != "proven":
            return "none", f"receipt {receipt}: {why}"
        verdict, why_check = verifylib.state(target, slice_id)
        if verdict == "pass":
            return "verified", f"receipt proven and separate check passed on {sha[:12]}"
        return "proven", f"receipt proven on {sha[:12]}; separate check {verdict}: {why_check}"
    except receiptlib.ReceiptError as exc:
        return "none", str(exc)
    finally:
        subprocess.run(["git", "-C", str(root), "worktree", "remove", "--force", str(target)], capture_output=True)
        shutil.rmtree(where, ignore_errors=True)
        subprocess.run(["git", "-C", str(root), "worktree", "prune"], capture_output=True)


def plan_slices(root: Path, wave: str | None = None) -> list[tuple[str, str, str]]:
    plan = planlib.load(root / approvals.PLAN)
    return [(w["id"], s["id"], s["name"]) for w in plan.get("waves", []) for s in w.get("slices", [])
            if wave is None or w["id"] == wave]


def slice_status(root: Path, slice_id: str, issues: list[dict[str, Any]] | None,
                 pulls: list[dict[str, Any]] | None, branches: dict[str, str],
                 proof: Callable[[Path, str, str], tuple[str, str]] = proof_at) -> dict[str, Any]:
    """The slice's status and the evidence behind it. None for issues or pulls means GitHub wasn't read."""
    status, evidence = "planned", ["in the plan"]
    names = lambda title: gate.slice_named(None, title) == slice_id  # noqa: E731
    tickets = [i for i in issues or [] if names(i["title"])]
    if tickets:
        status = "ticket open"
        evidence.append(", ".join(f"issue #{i['number']} ({i['state']})" for i in tickets))
    mine = [p for p in pulls or [] if gate.slice_named(p["branch"], p["title"]) == slice_id]
    tips = {name: sha for name, sha in branches.items() if gate.slice_named(name, None) == slice_id}
    if mine or tips:
        status = "in progress"
        evidence.append(", ".join([f"pull request #{p['number']} ({'merged' if p['merged'] else p['state']})"
                                   for p in mine] + [f"branch {name}" for name in sorted(tips)]))
    checked: dict[str, tuple[str, str]] = {}
    for sha in [p["sha"] for p in mine] + list(tips.values()):
        if sha not in checked:
            checked[sha] = proof(root, sha, slice_id)
    rank = {"none": 0, "proven": 1, "verified": 2}
    best = max(checked.values(), key=lambda found: rank[found[0]], default=("none", ""))
    if best[0] != "none":
        status = best[0]
        evidence.append(best[1])
    elif checked:
        evidence.append(best[1] or next(iter(checked.values()))[1])
    merged = [p for p in mine if p["merged"] and checked.get(p["sha"], ("none",))[0] == "verified"]
    if merged:
        status = "merged"
        evidence.append(f"pull request #{merged[0]['number']} merged with its proof")
    elif any(p["merged"] for p in mine):
        evidence.append("merged without matching proof, so it doesn't count as merged")
    return {"slice": slice_id, "status": status, "evidence": evidence}


def statuses(root: str | os.PathLike, wave: str | None = None, github: Any = None,
             offline: bool = False) -> tuple[list[dict[str, Any]], str | None]:
    """Every slice's status, and a note when GitHub couldn't be read."""
    root = approvals.project_root(root)
    note, issues, pulls = None, None, None
    if not offline:
        if github is None:
            repo = github_repo(root)
            github = GitHub(repo) if repo else None
        if github is None:
            note = "GitHub isn't set up for this repository, so issues and pull requests weren't read"
        else:
            try:
                issues, pulls = github.issues(), github.pulls()
            except (RuntimeError, OSError, ValueError, KeyError) as exc:
                note = f"GitHub couldn't be read ({exc}), so issues and pull requests weren't counted"
    else:
        note = "offline: issues and pull requests weren't read"
    branches = local_branches(root)
    rows = []
    for wave_id, sid, name in plan_slices(root, wave):
        row = slice_status(root, sid, issues, pulls, branches)
        row.update(wave=wave_id, name=name)
        rows.append(row)
    return rows, note


def render(rows: list[dict[str, Any]], note: str | None) -> str:
    lines = ["| Slice | Status | Evidence |", "|---|---|---|"]
    for row in rows:
        lines.append(f"| {row['slice']} {row['name']} | {row['status']} | {'; '.join(row['evidence'])} |")
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in STATUSES}
    verified = counts["verified"] + counts["merged"]
    lines += ["", f"{verified} of {len(rows)} verified, {counts['merged']} of {len(rows)} merged."]
    if note:
        lines.append(f"Note: {note}.")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    args = list(argv)
    as_json = "--json" in args
    offline = "--offline" in args
    args = [a for a in args if a not in ("--json", "--offline")]
    wave = gate.option(args, "--wave")
    if len(args) > 1:
        print("usage: status.py [repo] [--wave W] [--offline] [--json]", file=sys.stderr)
        return 2
    try:
        rows, note = statuses(args[0] if args else ".", wave, offline=offline)
    except planlib.PlanError as exc:
        print(f"Refused: the plan can't be read ({exc}).", file=sys.stderr)
        return 1
    print(json.dumps({"slices": rows, "note": note}, indent=2) if as_json else render(rows, note))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
