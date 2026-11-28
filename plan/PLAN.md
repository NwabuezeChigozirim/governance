# Plan: the new Trust

The plan for rebuilding Trust, written with Trust's own method (see [docs/TRUST.md](../docs/TRUST.md)).

**Status:** Part 1 drafted, waiting for the owner to read it. Stack and Part 2 come next. Nothing is built and nothing goes to GitHub until the whole plan is approved.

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

Each ID is permanent. These 42 requirements are the total the build is measured against.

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
| GAT-01 | Only the owner can approve. An agent can't approve its own work, and this is enforced, not just asked for |
| GAT-02 | Plan approval is tied to the exact plan version the owner was shown |
| GAT-03 | A wave starts only when the owner gives it its go, and only after the previous wave is signed off |
| GAT-04 | Each slice's contract is approved by the owner before any code is written |
| GAT-05 | A wave can be signed off only when all its slices are merged with proof and the owner has watched the demo. A failed demo keeps the wave open |
| GAT-06 | Changing an approved plan shows what the change affects and needs approval again. Work already finished keeps its original proof |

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

## Open for step 3: Stack

- **Host.** Today's hooks are written for Cursor. Should the new Trust run in Cursor, Claude Code, or both? This decides how approvals and edit blocking are enforced (GAT-01, BLD-02).
- **Language for the scripts.** Today it's Python using only the standard library.
