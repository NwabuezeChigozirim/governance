# Plan: the new Trust

The plan for rebuilding Trust, written with Trust's own method (see [docs/TRUST.md](../docs/TRUST.md)).

**Status:** Revision 2, approved by the owner on 2026-12-12. Revision 1 was approved on 2026-11-28. W1 is signed off and W2 has its go. Revision 2 adds the two approval modes (GAT-07, D-8, S4.6).

---

# Part 1: What we're building

## The problem

You describe a system and an agent builds it, but you can't see what it will do, in what order, or how far along it is. An agent can say something is finished without it being proven.

The current Trust tried to solve this, but:

- It has 88 skills, 4 hooks, 7 scripts and 3 docs, most of them borrowed, and you don't understand or use most of them.
- It starts from tickets. There's no plan you can read before work begins.
- It has never been used end to end.

## Who it's for

| Who | What they need |
|---|---|
| **The owner** (you) | The only decision-maker. Sees the whole route before work starts, approves at the gates, always knows where the build stands |
| **Agents** | One bounded piece of work at a time, with an objective finish line they can't fake |
| **Team readers** (business analyst, dev lead, project manager, testers) | A plan document they can read and track against. They don't operate Trust |

## Requirements

Each ID is permanent. These 50 requirements are the total the build is measured against.

### The path and how Trust talks

| ID | Requirement |
|---|---|
| PTH-01 | Work follows five steps in a fixed order: Describe, Plan part 1, Stack, Plan part 2, Build wave by wave. The owner needs three commands: `/start`, `/next`, `/approve` |
| PTH-02 | Every message on the path opens with where you are (step, and in Build the wave and slice) and ends with a `You:` line and a `Next:` line |
| PTH-03 | Every question to the owner goes through the question tool, never plain chat text, with options and the recommendation first |
| PTH-04 | Messages use plain language and name no internal parts unless the owner asks |
| PTH-05 | `/next` in any new chat works out where the build is from the repo and GitHub, never from chat memory, and carries on |

### Step 1: Describe

| ID | Requirement |
|---|---|
| DSC-01 | From a bare idea, Trust interviews the owner until nothing is assumed |
| DSC-02 | From a document someone else wrote (an FSD), Trust reads it, indexes its own requirement IDs, and asks only about gaps |
| DSC-03 | Agreed terms are kept in a glossary so the owner and agents mean the same thing |
| DSC-04 | Trust looks up facts in the code and documents itself and only asks the owner what only the owner can answer |

### Step 2: Plan part 1, what we're building

| ID | Requirement |
|---|---|
| PL1-01 | Part 1 holds the problem, who it's for, numbered requirements with permanent IDs, decisions, owner set-up items, testing decisions and what's out of scope |
| PL1-02 | With an FSD, part 1 uses the FSD's own IDs and records only the gaps and additions. It doesn't copy the FSD |
| PL1-03 | The requirement list fixes the total that progress is measured against |

### Step 3: Stack

| ID | Requirement |
|---|---|
| STK-01 | For new work, Trust recommends a stack with alternatives, judged against part 1. The owner accepts or changes it, and the choice is recorded |
| STK-02 | In existing code, Trust reads the stack from the repo and records it. The owner normally has nothing to do |

### Step 4: Plan part 2, how we'll build it

| ID | Requirement |
|---|---|
| PL2-01 | Each wave delivers one capability you can watch. It states why it comes now (the risk it removes), one exit demo a non-developer can judge, what it hands to later waves, and what it defers and to which wave |
| PL2-02 | Waves are ordered by risk ("what could sink this that we haven't proven yet?"), within the limits of dependencies |
| PL2-03 | Each slice works end to end and fits one session and one pull request. It depends only on earlier slices and names the requirements it serves, what becomes usable, and its tests and acceptance evidence, all before any code. An infrastructure slice names what it unlocks |
| PL2-04 | A coverage check proves every part-1 requirement is served by a slice and that no slice cites an unknown ID. The plan can't be approved until it passes |
| PL2-05 | A structure check proves: exactly one exit demo per wave, at least one slice per wave, unique IDs, dependencies only on earlier work, no cycles, and deferrals that point at real waves |
| PL2-06 | The plan reads at three zoom levels in Markdown: an overview with a dependency graph, wave briefs, and slice cards |
| PL2-07 | The plan's data is kept in strict, machine-checkable files. The Markdown is generated from them, so the two never disagree |
| PL2-08 | On request, Trust exports the plan as a Word or PDF document for a team |

### Gates

| ID | Requirement |
|---|---|
| GAT-01 | Only the owner can approve. An agent can't approve its own work, and this is enforced, not just asked for. The one exception is auto mode (GAT-07), which the owner switches on |
| GAT-02 | Plan approval is tied to the exact plan version the owner was shown |
| GAT-03 | A wave starts only when it gets its go, and only after the previous wave is signed off. The owner gives the go, or Trust does in auto mode |
| GAT-04 | Each slice's contract is approved before any code is written: by the owner, or by Trust in auto mode |
| GAT-05 | A wave can be signed off only when all its slices are merged with proof and the owner has watched the demo. A failed demo keeps the wave open |
| GAT-06 | Changing an approved plan shows what the change affects and needs approval again. Work already finished keeps its original proof |
| GAT-07 | Each project runs in manual mode (the default) or auto mode, and only the owner switches between them, by a typed command. In auto mode Trust approves a slice's contract only when the previous slice is verified, with every criterion accounted for and closed, and gives a wave its go only when the previous wave is signed off. Plan approval and wave sign-off always stay with the owner |

### GitHub

| ID | Requirement |
|---|---|
| GH-01 | Nothing is written to GitHub during steps 1 to 4 |
| GH-02 | Plan approval creates one GitHub Project for the build and one milestone per wave. Running it again creates no duplicates |
| GH-03 | A wave's go creates that wave's slice issues under its milestone and on the board. One slice = one issue = one contract = one pull request |
| GH-04 | The board shows each slice's status as Trust works it out from evidence. An issue closed by hand doesn't count as done |

### Building and proving a slice

| ID | Requirement |
|---|---|
| BLD-01 | The slice card becomes a contract: the goal, what must be true, and a command that proves each item. It's frozen when the owner approves it |
| BLD-02 | An agent can't edit project files until a contract is frozen, and this is enforced |
| BLD-03 | Every check runs on the final code, and a receipt records exactly which code passed |
| BLD-04 | A second agent checks the same code on its own and records pass or fail |
| BLD-05 | A check on GitHub fails a pull request that has no matching receipt and passing check |
| BLD-06 | Slice status comes from evidence only: planned → ticket open → in progress → proven → verified → merged |
| BLD-07 | A project can switch on human testers. It's off by default. When on, "verified" also needs a named tester's recorded verdict |

### Code rules

| ID | Requirement |
|---|---|
| RUL-01 | The project's own linter and type checker run on every change |
| RUL-02 | Existing problems are recorded once as a baseline. After that a file may get better but never worse, and only the owner can approve raising the baseline |
| RUL-03 | A correction the owner has to repeat becomes a check that every later agent meets |

### Bug fixes and one-off tasks

| ID | Requirement |
|---|---|
| FIX-01 | A bug fix or one-off task takes a short path with no plan: describe, reproduce, approve a contract, fix with proof, one pull request |
| FIX-02 | While a plan is active, short-path work shows beside it as unplanned work and doesn't change the plan's totals |

### Knowing where you are

| ID | Requirement |
|---|---|
| NXT-01 | `/next` reports the position (step, wave W of N, slice X of Y) and the verified and merged counts against the plan's total |
| NXT-02 | During planning `/next` reads the local plan files. After approval it also reads GitHub |

### The package itself

| ID | Requirement |
|---|---|
| PKG-01 | Every part of Trust is used by the path and explained in one guide. Nothing is in the package that the path doesn't use |
| PKG-02 | Trust installs with one command, and its tests run on Linux and Windows |
| PKG-03 | Once the new Trust works end to end, the old plugin's parts are removed from the repo |

## Decisions

| # | Decision |
|---|---|
| D-1 | The definition in docs/TRUST.md is the source for this plan |
| D-2 | Signed proof is dropped: no signing keys, signer setup or automatic re-proof after a rebase |
| D-3 | Code rules stay in the core but lean: the project's own tools plus the baseline. No custom rule engine |
| D-4 | Human testers are a per-project switch, off by default |
| D-5 | Bug fixes take a short path |
| D-6 | Trust is rebuilt fresh in this repository. Old parts come across only when a slice needs them, and the old plugin is removed at the end |
| D-7 | Trust is planned with its own method, and this plan is the first use of it |
| D-8 | Approvals have two modes. Manual (the default): the owner's typed `/approve` is recorded the moment it is sent, and the agent never runs an approval step. Auto: Trust may approve slice contracts and wave go, never the plan or a wave sign-off. Auto mode is built last in W4 (S4.6) (Owner's choice, 2026-12-12) |

## Owner set-up items

| Item | Needed by | Done when |
|---|---|---|
| GitHub CLI signed in with the `project` permission (`gh auth refresh -s project`) | The wave that creates the Project and milestones | `gh project list` works |
| A disposable GitHub repository for real trials | The first wave that writes to GitHub | Repository exists and this session can reach it |
| The editor or agent host Trust runs in (decided in step 3) | The first wave demo | A real session can run `/start` |

## Testing decisions

- Every script is tested with automated tests that use a fake GitHub, so they run offline on Linux and Windows.
- Every wave ends with a real demo on a disposable repository in a real session, because automated tests can't prove the editor hooks and GitHub work together.
- The coverage and structure checks (PL2-04, PL2-05) are tested against this plan itself and against deliberately broken plans.

## Out of scope

- Signed proof and protection against deliberate forgery
- A custom rule engine with its own rule kinds
- The borrowed skill library: principles, playbooks, swarm and autopilot tools, formal verification and research helpers
- Separate approvals by several people (for example a business owner signing part 1). The owner is the only decision-maker
- Moving projects from the old six-step Trust, since none were built end to end with it
- A multi-session question map (the old Wayfinder). Open questions sit in the plan beside the step they block

---

# Stack

| Choice | Decision | Why |
|---|---|---|
| Host | **Claude Code and Cursor, one shared core.** Skills, scripts and checks are written once. Each host gets a thin hook adapter and its own install | You work in both. Both offer the three hook points Trust needs: seeing your message, checking a tool call before it runs, and checking at the end of a turn |
| Language | **Python 3.10+, standard library only** | Nothing to install. Runs on Linux and Windows. Proven parts of today's scripts can be brought across |
| Plan data | Strict JSON, with the Markdown generated from it | Machine-checkable (PL2-07) and readable by Python without packages |
| GitHub | The GitHub CLI (`gh`), already signed in | Already required today. Projects need the extra `project` permission |
| Tests | Python's built-in test runner. CI on Ubuntu and Windows with Python 3.10 and 3.12 | Same as today |

---

# Part 2: How we'll build it

## How this plan is run before Trust exists

Trust can't manage its own build until its parts exist, so the early gates are kept by hand:

- **Plan approval, wave go and wave sign-off** are your answers in the question tool, written into this file until W2 and W4 can record them properly.
- **Slices in W1 and W2** are proven by their automated tests in CI plus a demo you watch. From W3 on, each slice is proven with Trust's own contract, receipt and separate check.
- **GitHub.** The build runs from a Claude Code session on the owner's VPS, where the agent uses the owner's `gh` login with the `project` permission. That session creates the "Trust rebuild" Project and the seven milestones, and each wave's issues at its go.
- **Branches.** Each slice is a pull request into this plan's branch, `claude/awesome-lamport-asse78`. Draft PR #29 carries the whole rebuild into `main`. (Owner's choice, 2026-11-29.)
- **Where the new parts live.** In `trust/`, beside the old plugin, until W7 settles the package layout and removes the old parts. (Owner's choice, 2026-11-29.)

## Overview

7 waves and 27 slices covering all 50 requirements.

| Wave | Capability you'll watch | Why now (the risk it removes) | Slices | Hands to later waves |
|---|---|---|---|---|
| W1 | See the whole plan before anything is built | Clarity is the reason for the rebuild. If the plan doesn't read clearly, nothing else matters | 5 | Plan file format, plan checker, local status reading |
| W2 | Only you can say yes | Approvals have never been enforced in a real session. Without that, every later "approved" is just words | 3 | Owner approval records used by every gate |
| W3 | One slice proven from card to merged pull request | "Done means proven" is Trust's core promise and has never run end to end | 5 | Contract, receipt and separate-check formats, and slice status from evidence |
| W4 | The whole build on GitHub | Outside API, permissions and duplicates; the "always know where you are" view | 6 | Project, milestones, issues and the build-time `/next` |
| W5 | Change course without losing proof | Real plans change. A change must not quietly loosen finished work | 2 | Revision records |
| W6 | Extra checks a project can switch on | Code quality and testers add value but build on the proof loop | 3 | Rule baseline, tester verdicts |
| W7 | Ready to use and share | Packaging and clean-up are only safe once everything works | 3 | The finished Trust |

## Dependency graph

```mermaid
graph LR
  W1 --> W2 --> W3 --> W4 --> W5
  W3 --> W6
  W4 --> W7
  W5 --> W7
  W6 --> W7
```

| Wave | Needs |
|---|---|
| W1 | — |
| W2 | W1 |
| W3 | W2 |
| W4 | W3 |
| W5 | W4 |
| W6 | W3 |
| W7 | W4, W5, W6 |

Waves still run one at a time in order, each after your go.

---

## W1 · See the whole plan before anything is built

**Why now.** The rebuild exists because Trust never showed you the route. This wave proves Trust can produce a plan you understand, before any effort goes into enforcement.

**Exit demo.** In a fresh chat in Claude Code, and again in Cursor, you type `/start` with a small idea and answer the questions. You then read a plan with an overview, wave briefs and slice cards, and the checker reports every requirement covered. Delete one slice and the checker names the requirement left uncovered. Open a new chat, type `/next`, and it tells you where you are. GitHub shows no change.

**Hands over.** The plan file format and its checker, and `/next` reading local files.
**Defers.** Approving the plan → W2. Anything on GitHub → W4. Word/PDF → W7.

| Slice | Outcome | Serves | Depends on | Tests | Acceptance evidence |
|---|---|---|---|---|---|
| S1.1 Plan files and checker | A plan stored as JSON is checked for coverage and structure and rendered as Markdown at three levels | PL1-03, PL2-04, PL2-05, PL2-06, PL2-07 | — | This plan converted to JSON passes. Broken copies fail with the right message (uncovered ID, unknown ID, forward dependency, two exit demos, empty wave) | Checker output for the good plan and each broken one |
| S1.2 Describe to part 1 | An interview, from an idea or an FSD, ends in part 1 with numbered requirements and a glossary | PTH-03, PTH-04, DSC-01, DSC-02, DSC-03, DSC-04, PL1-01, PL1-02 | S1.1 | One sample idea and one sample FSD each produce a part 1 that passes the checker. The FSD keeps its own IDs | The two part-1 files |
| S1.3 Stack step | New work gets a stack recommendation you accept. Existing code has its stack read and recorded | STK-01, STK-02 | S1.2 | An empty repo gets a recommendation. A Python repo and a TypeScript repo are each read correctly | The recorded stack for each |
| S1.4 Draft part 2 | Waves and slices are drafted by the method and pass the checker | PL2-01, PL2-02, PL2-03 | S1.1, S1.3 | Both sample projects get a part 2 that passes. Every wave has a reason and one demo | The two rendered plans |
| S1.5 The path and `/next` while planning | Every message carries the step line and You/Next. `/next` resumes from local files. Nothing touches GitHub. It loads in both hosts | PTH-01, PTH-02, PTH-05, NXT-02, GH-01 | S1.4 | `/next` is right at each of steps 1 to 4. A trap fails the test if any GitHub write happens during planning | A transcript of the demo in each host |

---

## W2 · Only you can say yes

**Why now.** Every gate after this depends on approvals that an agent can't fake. The old hooks were never seen working in a real session, and Claude Code has no adapter yet.

**Exit demo.** In each host: the agent tries to record an approval itself and is blocked. You type `/approve plan` and it is recorded against the exact plan version. Change one line of the plan and Trust reports the approval as out of date. The agent tries to edit a source file with no contract and is blocked.

**Hands over.** Owner approval records, used for contracts, wave go, sign-off and the baseline.
**Defers.** Contract approval → W3. Wave go and sign-off → W4.

| Slice | Outcome | Serves | Depends on | Tests | Acceptance evidence |
|---|---|---|---|---|---|
| S2.1 Owner-only approval | Only a message you typed creates an approval, recorded the moment you send it. Agents can't write one. Works through both host adapters | GAT-01 | S1.5 | Fake hook payloads for each host: a typed `/approve` is recorded once, when the message is sent. A replayed message records nothing. Agent writes to the records are blocked. A message the agent wrote can't approve | A blocked attempt and an accepted approval in each host |
| S2.2 Approve the plan | The approval names the plan version. Any later change makes it stale | GAT-02 | S2.1, S1.1 | Approve, edit, check: stale. Approve again: current | The approval record before and after the edit |
| S2.3 No edits without a contract | File edits are blocked until a contract is frozen. Planning files stay editable | BLD-02 | S2.1 | Edit tool calls to source files are blocked; plan files are allowed | A blocked edit in each host |

---

## W3 · One slice proven from card to merged pull request

**Why now.** This is the promise that makes "done" mean something, and it has never been run end to end.

**Exit demo.** On a disposable repo, one slice goes from its card to a merged pull request. You approve its contract, the checks pass, a second agent passes it, and the pull request is green. Change one line after the proof and the GitHub check turns red. Trust shows the slice's status at every step.

**Hands over.** The contract, receipt and separate-check formats, and slice status worked out from evidence.
**Defers.** Issues and board → W4. Tester verdicts → W6.

| Slice | Outcome | Serves | Depends on | Tests | Acceptance evidence |
|---|---|---|---|---|---|
| S3.1 Contract from the slice card | The card's criteria become a contract with a proving command per item, frozen by your `/approve` | BLD-01, GAT-04 | S2.1, S1.1 | Every card criterion appears in the contract. Freezing without approval is refused. A frozen contract can't change | A frozen contract for a sample slice |
| S3.2 Checks and receipt | Every check runs on the final code, and the receipt names exactly which code passed | BLD-03 | S3.1 | Editing after a check makes the receipt stale. Closing with a failing check is refused | A receipt and its matching code |
| S3.3 The separate check | A second agent checks the same code in a clean checkout and records pass or fail | BLD-04 | S3.2 | The author's own checkout is refused. A different code version is refused | A recorded pass and a recorded fail |
| S3.4 The GitHub gate | A pull request without a matching receipt and pass fails its check | BLD-05 | S3.3 | Gate runs in CI on Linux and Windows: matching passes, stale or missing fails | A green PR and a red PR on the disposable repo |
| S3.5 Status from evidence | Each slice's status (planned → merged) is worked out from files and GitHub, never typed in | BLD-06 | S3.4 | Each status reached from the right evidence only. Missing evidence never advances a slice | The status at each step of the demo |

---

## W4 · The whole build on GitHub

**Why now.** This is the "always know where you are" view, and it depends on an outside API with permissions and the risk of duplicates.

**Exit demo.** Approve a two-wave sample plan and GitHub shows one Project, two milestones and no issues. Run the publisher again and nothing is duplicated. Give W1 its go and its issues appear on the board. Merge its slices and `/next` offers the demo. Sign it off, and W2 still waits for your go. Close an issue by hand, and its status doesn't change.

**Hands over.** The Project, milestones and issues, and `/next` during the build.
**Defers.** Plan changes after approval → W5.
**Your set-up.** The `project` permission on your GitHub login, and the disposable repo.

| Slice | Outcome | Serves | Depends on | Tests | Acceptance evidence |
|---|---|---|---|---|---|
| S4.1 Project and milestones on approval | Approving the plan creates the Project and one milestone per wave, safely re-runnable | GH-02 | S2.2 | With a fake GitHub: created once, re-run creates nothing, a missing permission leaves the plan approved and says what to do | The Project and milestones on the disposable repo |
| S4.2 Wave go creates its issues | `/approve go W1` creates that wave's issues under its milestone and on the board, only after the previous wave is signed off | GH-03, GAT-03 | S4.1, S3.1 | Go out of order is refused. Issues are created once, each tied to one slice | The board after the go |
| S4.3 Board status from evidence | The board's status field follows each slice's real status | GH-04 | S4.2, S3.5 | A hand-closed issue and a dragged card don't change status. A merged slice with proof does | The board after the demo |
| S4.4 Wave demo and sign-off | When all slices are merged with proof, Trust gives you the demo steps. Your sign-off closes the wave; a failed demo keeps it open | GAT-05 | S4.3 | Sign-off refused with an unmerged slice. Failed demo recorded and wave left open | The sign-off record |
| S4.5 `/next` during the build | `/next` shows wave W of N, slice X of Y, and verified and merged counts against the total | NXT-01, PTH-05 | S4.3 | Correct report at every point of the demo, from a fresh chat | `/next` output at each point |
| S4.6 Auto mode | You switch a project to auto mode, and back, by typed command. In auto mode Trust approves the next slice's contract once the previous slice is verified and closed, and gives the next wave its go once the previous one is signed off | GAT-07 | S2.1, S4.3, S4.4 | Only a typed command switches mode. A contract is approved only after a verified, closed previous slice, and refused otherwise. A wave go only after sign-off. Plan approval and sign-off are never automatic | An automatic approval and a refusal on the disposable repo |

---

## W5 · Change course without losing proof

**Why now.** Plans change mid-build. This proves a change shows its impact and never loosens finished work.

**Exit demo.** After one slice is merged, add a requirement. Trust shows "1 merged of 2 → 1 merged of 3" and what is affected. You approve the change, and only the new issue is created; the merged slice keeps its proof. Then fix a bug on the short path: it ends in one proven pull request and shows beside the plan as unplanned, with the plan's totals unchanged.

**Hands over.** Revision records.
**Defers.** —

| Slice | Outcome | Serves | Depends on | Tests | Acceptance evidence |
|---|---|---|---|---|---|
| S5.1 Changing an approved plan | A change shows its effect on coverage, waves, open issues, frozen contracts and merged work, and needs your approval | GAT-06 | S4.4 | Added, removed and moved slices each handled. Merged and frozen work keeps its original contract and proof | The change review and the new revision |
| S5.2 The short path | A bug fix goes describe → reproduce → contract → proof → one pull request, and shows as unplanned work | FIX-01, FIX-02 | S3.5, S4.5 | Fix without a reproduction is refused. Plan totals unchanged | The fix's pull request and `/next` output |

---

## W6 · Extra checks a project can switch on

**Why now.** These add quality on top of the proof loop from W3. They don't change the route, so they come after it is proven.

**Exit demo.** A change that adds a linter error fails, even though the file already had old ones. The agent tries to raise the baseline and is blocked until you approve. After you correct the same mistake twice, a check catches it the third time. With testers switched on, a slice stays "proven" until a named tester records a verdict, then becomes "verified".

**Hands over.** The rule baseline and tester verdicts.
**Defers.** —

| Slice | Outcome | Serves | Depends on | Tests | Acceptance evidence |
|---|---|---|---|---|---|
| S6.1 Linter and type checker, never worse | The project's own tools run on every change against a baseline that only you can raise | RUL-01, RUL-02 | S3.2, S2.1 | New finding fails, old one passes, removed one shrinks the baseline. Agent raise blocked | A failing and a passing change |
| S6.2 Corrections become checks | A repeated correction is turned into a check with a proof that it catches the mistake | RUL-03 | S6.1 | The new check fails on the committed bad example | The new check catching the mistake |
| S6.3 Human testers | A per-project switch. When on, "verified" needs a named tester's recorded verdict | BLD-07 | S3.5 | Off: unchanged. On: proven until tester verdict | Status before and after the tester's verdict |

---

## W7 · Ready to use and share

**Why now.** Installing, documenting and removing the old plugin are only safe once everything works.

**Exit demo.** On a clean machine, one command installs Trust in Claude Code and Cursor. The guide explains every part that ships. The plan exports to Word and PDF. The repo holds only the new Trust, and the tests pass on Linux and Windows.

**Hands over.** The finished Trust.
**Defers.** —

| Slice | Outcome | Serves | Depends on | Tests | Acceptance evidence |
|---|---|---|---|---|---|
| S7.1 Team document | The plan exports to Word and PDF with approvals, overview, wave briefs, slice register and traceability | PL2-08 | S1.1 | Headings and tables present. A missing converter says which format can't be made and what to install | The exported files |
| S7.2 Install and guide | One command installs in either host. One guide explains every shipped part | PKG-01, PKG-02 | S4.5, S5.2, S6.3, S7.1 | A test fails if any shipped part isn't used by the path or named in the guide. CI on Linux and Windows | A clean install in each host |
| S7.3 Remove the old plugin | Old skills, scripts, hooks and docs the new Trust doesn't use are deleted | PKG-03 | S7.2 | The package test lists exactly the new parts | The final file list |

---

## Requirement → slice

| Requirement | Slice | | Requirement | Slice |
|---|---|---|---|---|
| PTH-01 | S1.5 | | GAT-04 | S3.1 |
| PTH-02 | S1.5 | | GAT-05 | S4.4 |
| PTH-03 | S1.2 | | GAT-06 | S5.1 |
| PTH-04 | S1.2 | | GAT-07 | S4.6 |
| PTH-05 | S1.5, S4.5 | | GH-01 | S1.5 |
| DSC-01 | S1.2 | | GH-02 | S4.1 |
| DSC-02 | S1.2 | | GH-03 | S4.2 |
| DSC-03 | S1.2 | | GH-04 | S4.3 |
| DSC-04 | S1.2 | | BLD-01 | S3.1 |
| PL1-01 | S1.2 | | BLD-02 | S2.3 |
| PL1-02 | S1.2 | | BLD-03 | S3.2 |
| PL1-03 | S1.1 | | BLD-04 | S3.3 |
| STK-01 | S1.3 | | BLD-05 | S3.4 |
| STK-02 | S1.3 | | BLD-06 | S3.5 |
| PL2-01 | S1.4 | | BLD-07 | S6.3 |
| PL2-02 | S1.4 | | RUL-01 | S6.1 |
| PL2-03 | S1.4 | | RUL-02 | S6.1 |
| PL2-04 | S1.1 | | RUL-03 | S6.2 |
| PL2-05 | S1.1 | | FIX-01 | S5.2 |
| PL2-06 | S1.1 | | FIX-02 | S5.2 |
| PL2-07 | S1.1 | | NXT-01 | S4.5 |
| PL2-08 | S7.1 | | NXT-02 | S1.5 |
| GAT-01 | S2.1 | | PKG-01 | S7.2 |
| GAT-02 | S2.2 | | PKG-02 | S7.2 |
| GAT-03 | S4.2 | | PKG-03 | S7.3 |

## Approvals

| Date | Gate | Revision | Record |
|---|---|---|---|
| 2026-11-28 | Plan approved | 1 | Owner's answer in the question tool |
| 2026-11-29 | W1 go | 1 | Owner's answer in the question tool. Issues [#30](https://github.com/NwabuezeChigozirim/governance/issues/30) to [#34](https://github.com/NwabuezeChigozirim/governance/issues/34) created for S1.1 to S1.5 |
| 2026-12-12 | W1 signed off | 1 | Owner's answer in the question tool: signed off without running the exit demo. The Claude Code half was shown in S1.5 ([#39](https://github.com/NwabuezeChigozirim/governance/pull/39)); the Cursor half is unproven |
| 2026-12-12 | W2 go | 1 | Owner's answer in the question tool. Issues [#40](https://github.com/NwabuezeChigozirim/governance/issues/40) to [#42](https://github.com/NwabuezeChigozirim/governance/issues/42) created for S2.1 to S2.3 |
| 2026-12-12 | Revision 2 approved | 2 | Owner's answer in the question tool. Adds the two approval modes: GAT-07, D-8, S4.6. The S4.6 issue is created when W4 gets its go |
| 2026-12-12 | W2 signed off | 2 | Owner's answer in the question tool: signed off on the Claude Code evidence in [#43](https://github.com/NwabuezeChigozirim/governance/pull/43) to [#45](https://github.com/NwabuezeChigozirim/governance/pull/45), without running the demo checklist (plan/W2-DEMO.md). The Cursor half is unproven |
| 2026-12-12 | W3 go | 2 | Owner's answer in the question tool. Issues [#46](https://github.com/NwabuezeChigozirim/governance/issues/46) to [#50](https://github.com/NwabuezeChigozirim/governance/issues/50) created for S3.1 to S3.5 |

### On GitHub

Created on 2026-11-29 from the approved revision 1. No issues exist until a wave gets its go.

**Project:** "Trust rebuild", number 1, https://github.com/users/NwabuezeChigozirim/projects/1 (linked to this repository)

| Wave | Milestone |
|---|---|
| W1 | [#1](https://github.com/NwabuezeChigozirim/governance/milestone/1) W1 · See the whole plan before anything is built |
| W2 | [#2](https://github.com/NwabuezeChigozirim/governance/milestone/2) W2 · Only you can say yes |
| W3 | [#3](https://github.com/NwabuezeChigozirim/governance/milestone/3) W3 · One slice proven from card to merged pull request |
| W4 | [#4](https://github.com/NwabuezeChigozirim/governance/milestone/4) W4 · The whole build on GitHub |
| W5 | [#5](https://github.com/NwabuezeChigozirim/governance/milestone/5) W5 · Change course without losing proof |
| W6 | [#6](https://github.com/NwabuezeChigozirim/governance/milestone/6) W6 · Extra checks a project can switch on |
| W7 | [#7](https://github.com/NwabuezeChigozirim/governance/milestone/7) W7 · Ready to use and share |

## Progress

| Wave | Gate | Slices verified |
|---|---|---|
| W1 | Go given 2026-11-29. S1.1 merged ([#35](https://github.com/NwabuezeChigozirim/governance/pull/35)), S1.2 merged ([#36](https://github.com/NwabuezeChigozirim/governance/pull/36)), S1.3 merged ([#37](https://github.com/NwabuezeChigozirim/governance/pull/37)), S1.4 merged ([#38](https://github.com/NwabuezeChigozirim/governance/pull/38)), S1.5 merged ([#39](https://github.com/NwabuezeChigozirim/governance/pull/39)). Signed off 2026-12-12 without the demo, by the owner's choice. Cursor not yet proven | 5 of 5 |
| W2 | Go given 2026-12-12. Issues [#40](https://github.com/NwabuezeChigozirim/governance/issues/40) to [#42](https://github.com/NwabuezeChigozirim/governance/issues/42). S2.1 merged ([#43](https://github.com/NwabuezeChigozirim/governance/pull/43)), Cursor not yet proven. S2.2 merged ([#44](https://github.com/NwabuezeChigozirim/governance/pull/44)), S2.3 merged ([#45](https://github.com/NwabuezeChigozirim/governance/pull/45)). Signed off 2026-12-12 on the Claude Code evidence, by the owner's choice. Cursor not yet proven | 3 of 3 |
| W3 | Go given 2026-12-12. Issues [#46](https://github.com/NwabuezeChigozirim/governance/issues/46) to [#50](https://github.com/NwabuezeChigozirim/governance/issues/50). S3.1 merged ([#51](https://github.com/NwabuezeChigozirim/governance/pull/51)), Cursor not yet proven. S3.2 merged ([#52](https://github.com/NwabuezeChigozirim/governance/pull/52)), S3.3 merged ([#53](https://github.com/NwabuezeChigozirim/governance/pull/53)), S3.4 merged ([#54](https://github.com/NwabuezeChigozirim/governance/pull/54)), S3.5 merged ([#57](https://github.com/NwabuezeChigozirim/governance/pull/57)) | 5 of 5 |
| W4 | Waiting | 0 of 6 |
| W5 | Waiting | 0 of 2 |
| W6 | Waiting | 0 of 3 |
| W7 | Waiting | 0 of 3 |
| **Total** | | **13 of 27** |
