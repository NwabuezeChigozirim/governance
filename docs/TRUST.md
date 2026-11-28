# What Trust is

The definition the new Trust is planned from. It is not a design and not a description of the current plugin.

## In one sentence

Trust turns what you want into a plan you can read before anything is built, then builds it one proven slice at a time. At any moment you know what's done, what's left, and that what's done really works.

**Clear intent + a visible plan + proof = a build you never have to recheck.**

## The problem it solves

You describe a system, and an agent goes off and builds it. You can't see what it will do, in what order, or how far along it is. Agents may say something is finished when it isn't. A to-do list grows and never ends.

Trust fixes this three ways:

- **Before building:** you read the whole route and approve it.
- **During the build:** you always know your position against a fixed total.
- **Done means proven:** nothing counts as done until it is proven.

Clarity is the test. If you can't follow the flow, Trust has failed.

## The path

Five steps, always in this order. Three commands: `/start` to begin, `/next` to continue from anywhere, `/approve` to say yes.

| Step | What happens | Your part |
|---|---|---|
| 1. Describe | An interview until nothing is assumed. It starts from a bare idea or from a document someone else wrote (an FSD), which Trust reads before asking about the gaps | Answer |
| 2. Plan, part 1: What we're building | The problem, who it's for, numbered requirements, decisions, what you must set up yourself, what's out of scope | Read and correct |
| 3. Stack | A recommended stack with alternatives, chosen against part 1. In existing code the stack is read from the repo instead | Accept or change |
| 4. Plan, part 2: How we'll build it | Waves and slices, ordered by risk, covering every requirement | Approve the plan |
| 5. Build, wave by wave | You give a wave its go. Its slices are built and proven one at a time, then you watch the wave's demo | Give each wave its go, approve each slice's contract, merge, sign off each wave |

Every message on the path opens with where you are (`Step 5 of 5 · Wave 2 of 6 · slice 3 of 4`) and ends with two lines:

- `You:` what you must do now, or "Nothing".
- `Next:` what happens next.

Trust asks you every question through the question tool, never as plain text in chat. That covers anything it needs from you, whether an answer, a decision or a choice. Each question offers options with Trust's recommendation first, and you pick.

## The plan

The plan is the heart of Trust. It is one document in two parts.

**Part 1, what we're building.** This is the full list of requirements, each with a permanent ID. It fixes the total that progress is measured against. When an FSD is given, part 1 uses the FSD's own IDs and records only the gaps and additions.

**Part 2, how we'll build it.**

- **Waves.** A wave delivers one capability you can watch working. Each wave has:
  - **Why now:** the biggest risk not yet proven goes first. ("What could sink this that we haven't proven yet?")
  - **An exit demo:** one scene a non-developer can watch and judge.
  - **A hand-off:** what it fixes in place for later waves.
  - **Deferrals:** what it leaves out, and which wave picks that up.
- **Slices.** A slice is a thin piece that works end to end, cut backwards from the wave's demo. Each slice:
  - is small enough for one session and one pull request
  - depends only on earlier slices
  - names the requirements it serves
  - says what becomes usable, and how it will be tested and proven, before any code exists

  An infrastructure slice must name what it unlocks.
- **Coverage.** Every requirement in part 1 belongs to a slice. A check proves it, and approval needs nothing missing.

The plan can be read at three zoom levels:

1. **Overview:** every wave with its demo, plus a dependency graph.
2. **Wave brief:** one wave's purpose, risk, demo, hand-offs and deferrals.
3. **Slice card:** one slice's outcome, requirements, tests and evidence.

The plan is always in Markdown. A Word or PDF copy for a team is made on request.

## How a slice is built and proven

1. **Contract.** Before any code, the slice card becomes a contract: the goal, what must be true, and the command that proves each item. You approve it, and the agent cannot approve its own.
2. **Build.** The agent builds inside that contract.
3. **Proof tied to the code.** Every check runs on the final code. A receipt records which exact code passed.
4. **A separate check.** A second agent checks the same code on its own and records pass or fail.
5. **A tester, if switched on.** A project can require a named human tester's recorded verdict as well. This is off by default.
6. **Merge.** The pull request carries the proof. A check on GitHub fails a pull request that has no matching proof. You merge.

The proof is not signed. It guards against mistakes and false "done" claims, not against forgery.

## Code rules

Every slice is also held to rules for the code itself. They run on every change.

- **The project's own linter and type checker.** These are the standard tools for the project's language.
- **Never worse.** A rule can be switched on in old code. Existing problems are recorded once, and after that a file may improve but never get worse.
- **Corrections become rules.** When you have to correct an agent twice for the same thing, the fix becomes a check that every later agent meets.

A slice's status comes from evidence, never from someone saying it's finished:

**planned → ticket open → in progress → proven → verified → merged.**

Verified means the receipt and the separate check both pass. When testers are switched on, it also needs the tester's verdict.

When every slice in a wave is merged, you watch the demo. If it fails, the wave stays open. Only your sign-off closes a wave, and the next wave still waits for your go.

## Where it lives

- **Planning (steps 1 to 4):** only files in the repository. Nothing goes to GitHub.
- **On plan approval:** one GitHub Project for the whole build, and one milestone per wave. The whole route is visible on GitHub from day one.
- **At a wave's go:** its slices become issues under its milestone and on the board.
- **Throughout:** one slice = one issue = one contract = one pull request.

`/next` works out where you are from the plan files, the proof records and GitHub, never from the chat's memory. Any new chat can pick up the work.

## Your gates

| Gate | When | What it means |
|---|---|---|
| Approve the plan | End of step 4 | This is the route. A later change shows what it affects and needs your approval again |
| Wave go | Start of each wave | Build this wave now. Its issues are created |
| Approve a contract | Start of each slice | This is what will be built and how it will be proven |
| Merge | End of each slice | The proven change goes in |
| Wave sign-off | After the wave's demo | I watched it work |

## Bug fixes and one-off tasks

These take a short path with no plan and no waves:

1. Describe the problem.
2. Reproduce it.
3. Approve a contract.
4. Fix it with proof.
5. One pull request.

The proof is the same as a slice's. If a plan is active, the fix appears beside it as unplanned work, so the plan's totals stay honest.

## What Trust is not

- **Not a skill library.** Trust is one path. A part belongs only if the path needs it and you understand what it does.
- **Not just a requirements tool.** The interview matters, but the reason for Trust is the visible plan and the proof.
- **Not a to-do list.** The plan has a fixed total and a finish line.
- **Not a guard against a determined attacker.** It stops mistakes and false "done" claims. It does not stop someone who deliberately forges proof.

## Decided

| Question | Decision |
|---|---|
| Signed proof | Dropped. No signing keys, signer setup or automatic re-proof after a rebase |
| Code rules | Core, kept lean: the project's own linter and type checker, the "never worse" baseline, and corrections becoming rules. No custom rule engine unless a real need appears |
| Human testers | A per-project switch, designed in and off by default |
| Bug fixes and one-off tasks | A short path with a contract and proof, shown beside the plan as unplanned work |
