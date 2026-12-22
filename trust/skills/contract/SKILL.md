---
name: contract
description: "Step 5 of Trust, for each slice: turn the slice's card into a contract with a command that proves each criterion, have the owner freeze it with /approve before any code is written, then prove it on the final code with a receipt and a separate check, so its pull request passes the GitHub gate."
---

# Contract

Before any code for a slice, its card in the plan becomes a contract: the goal, what must be true, and the command that proves each item. The owner freezes it by typing `/approve <slice>`. Until a contract is frozen, Trust blocks edits outside `plan/`.

The script is `scripts/contract.py` in the Trust package. The contract lives in `plan/contracts/<slice>.json`.

## Every message

Open every message with the step line that `python scripts/where.py plan/plan.json` prints, and end with its `You:` and `Next:` lines. Run it again whenever the step may have changed.

## 1. Draft it from the card

Run `python scripts/contract.py draft plan/plan.json <slice>`. It copies the card's goal, and turns each sentence of the card's tests and acceptance evidence into one criterion, word for word. Don't reword, merge or drop criteria: the check compares them with the card.

## 2. Give each criterion its proof

Fill in each criterion's `command`:
- **A test criterion** needs a command that runs and passes only when the criterion holds, for example a single test (`python -m pytest tests/test_list.py::test_two_browsers`). Name the test you will write, so the command is exact before the code exists.
- **An evidence criterion** is either a command that produces the evidence, or a line starting with `show:` saying what the owner will be shown, for example `show: a recording of two phones, tick to greyed, with the time`.

## 3. Check it

Run `python scripts/contract.py check plan/plan.json <slice>` and fix every problem it lists.

## 4. Show it to the owner

Run `python scripts/contract.py show plan/plan.json <slice>` and show the owner the table. Ask, through the question tool with your recommendation first, whether anything should change. When they're happy, they freeze it themselves by typing `/approve <slice>` as their own message. Never record it yourself, and never send `/approve` from a command.

## 5. Once it's frozen

The contract can't change: Trust blocks edits to a frozen contract. If it turns out to be wrong, stop and tell the owner what and why. They decide whether a new version is drafted and approved.

## 6. Prove it on the final code

When the code is written, commit it, then run `python scripts/receipt.py run <slice>`. It runs every criterion's command on the committed code and writes the receipt, `plan/receipts/<slice>.json`, naming the exact code that passed. Commit the receipt with the code.

- Any later change to the code or the contract makes the receipt stale. Run the checks again after the last change.
- `python scripts/receipt.py close <slice>` says whether the slice is proven. It refuses a missing, stale or failing receipt. Never call a slice done until it says proven.
- Never write or edit a receipt yourself: Trust blocks it. If a check fails, fix the code, or tell the owner if the contract is wrong.

## 7. The separate check

Once the receipt is committed and pushed, a second agent checks the same code. Never do this yourself in your own checkout: Trust refuses it.

Start a second agent (a subagent, or a new chat) and give it only the slice, the branch and these steps:
1. Clone the branch fresh into an empty temporary folder, and change into it.
2. Run `python <Trust>/scripts/verify.py run <slice>`. It refuses the author's checkout, a checkout with any leftovers, and any code or contract other than the one the receipt names.
3. Commit `plan/receipts/<slice>.check.json` and push it to the slice's branch, whether the verdict is pass or fail.
4. Report the verdict and, for a fail, which criteria failed and their output.

Pull the verdict into your checkout. A fail means the code passes only where you built it: find out why, fix it, and prove it again from step 6. Any new code makes the verdict stale, so the separate check runs again after the last change.

## 8. The pull request

Open the pull request from the slice's branch. Name the branch after the slice (`s3.4-short-name`) or start the title with it (`S3.4 ...`), so the gate knows which slice it is.

The "Trust gate" check on GitHub passes only when the receipt is proven and the separate check passed, both on the code in the pull request. Any change pushed after them turns it red: prove it again from step 6.

If the project has no gate yet, run `python scripts/gate.py install` once, commit `.github/workflows/trust-gate.yml`, and ask the owner, through the question tool, to make "Trust gate" a required check on the branch they merge into. `python scripts/gate.py check --slice <slice>` gives the same answer locally.

## Where a slice stands

`python scripts/status.py [--wave W3]` shows each slice as planned, ticket open, in progress, proven, verified or merged, with the evidence for it. Report a slice's status from it, never from memory or from what anyone says: a closed issue or a merge without proof doesn't make a slice merged.
