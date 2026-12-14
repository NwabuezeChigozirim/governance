# W1 exit demo: see the whole plan before anything is built

**What W1 promised.** In a fresh chat in Claude Code, and again in Cursor, you type `/start` with a small idea and answer the questions. You then read a plan with an overview, wave briefs and slice cards, and the checker reports every requirement covered. Delete one slice and the checker names the requirement left uncovered. Open a new chat, type `/next`, and it tells you where you are. GitHub shows no change.

Run it once in each host. It takes about 15 minutes each. You need Python 3.10 or newer and a copy of this repo on the build branch (`claude/awesome-lamport-asse78`). Below, `<repo>` means the folder of that copy.

## 1. Make an empty project to plan

```bash
mkdir w1-demo && cd w1-demo && git init
```

Use a new folder for each host: `w1-demo-claude` and `w1-demo-cursor`.

## 2. Load Trust

**Claude Code:** start it with Trust loaded from your copy:

```bash
claude --plugin-dir <repo>/trust
```

The commands are `/trust:start` and `/trust:next`.

**Cursor:** copy Trust into the project, then open the folder in Cursor:

```bash
mkdir -p .cursor && cp -r <repo>/trust/skills <repo>/trust/commands <repo>/trust/scripts .cursor/
```

The commands are `/start` and `/next`.

## 3. Plan a small idea

Type `/start` followed by a small idea, for example:

> /start A shared shopping list for our household, so we stop buying things twice.

Answer its questions. Check as you go:

- [ ] Every message opens with the step line (`Step 1 of 5 · Describe`) and ends with `You:` and `Next:`.
- [ ] Every question comes through the question tool, with a recommendation first.
- [ ] It confirms part 1 with you, recommends a stack with alternatives, then drafts the waves and slices.

## 4. Read the plan

When it says the plan is ready, read the plan at three levels (the agent shows them, or run these yourself):

```bash
python .cursor/scripts/plan.py render plan/plan.json overview
python .cursor/scripts/plan.py render plan/plan.json wave W1
python .cursor/scripts/plan.py render plan/plan.json slice S1.1
python .cursor/scripts/plan.py check plan/plan.json
```

In Claude Code, use `<repo>/trust/scripts/` in place of `.cursor/scripts/`.

- [ ] The overview, wave brief and slice card read clearly.
- [ ] The check says every requirement is served.

## 5. Break it on purpose

Open `plan/plan.json`, delete one slice from a wave (its whole `{ ... }` entry), save, and run the check again.

- [ ] The check names the requirement that slice served as no longer served.

Undo the deletion.

## 6. Pick up in a new chat

Close the chat, open a new one in the same folder, and type `/next` (`/trust:next` in Claude Code).

- [ ] It tells you where you are (`Step 4 of 5 · … · plan ready`) without asking you to repeat anything.

## 7. GitHub shows no change

- [ ] No repository, issue, project or pull request was created. `git log` in the demo folder shows no commits Trust made, and nothing was pushed.

## Sign-off

When both hosts pass, tell Claude in the question it asks you. W1 is then signed off, and W2 waits for your go.
