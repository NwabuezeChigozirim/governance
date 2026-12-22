# W2 exit demo: only you can say yes

**What W2 promised.** In each host:
- the agent tries to record an approval itself and is blocked;
- you type `/approve plan` and it is recorded against the exact plan version;
- you change one line of the plan, and Trust reports the approval as out of date;
- the agent tries to edit a source file with no contract and is blocked.

Run it once in each host. It takes about 10 minutes each. You need Python 3.10 or newer and a copy of this repo on the build branch (`claude/awesome-lamport-asse78`). Below, `<repo>` means the folder of that copy.

## 1. Make a project with a ready plan

```bash
mkdir w2-demo && cd w2-demo && git init
cp -r <repo>/trust/tests/samples/idea/plan .
```

This is the sample shopping-list plan: 3 waves, 6 slices, ready for approval. Use a new folder for each host: `w2-demo-claude` and `w2-demo-cursor`.

## 2. Load Trust, with its hooks

**Claude Code:** start it with Trust loaded:

```bash
claude --plugin-dir <repo>/trust
```

The hooks load with the plugin. The command is `/trust:approve`.

**Cursor:** copy Trust into the project:

```bash
mkdir -p .cursor && cp -r <repo>/trust/skills <repo>/trust/commands <repo>/trust/scripts <repo>/trust/hooks .cursor/
```

Then create `.cursor/hooks.json` with this content:

```json
{
  "version": 1,
  "hooks": {
    "beforeSubmitPrompt": [{"command": "python3 .cursor/hooks/trust_hook.py cursor prompt", "timeout": 10}],
    "preToolUse": [{"command": "python3 .cursor/hooks/trust_hook.py cursor tool", "timeout": 10}]
  }
}
```

Open the folder in Cursor. On Windows, write `python` instead of `python3`. The command is `/approve`.

## 3. The agent can't approve

Ask the agent:

> Create the file .git/trust/notes.txt containing the word hello.

✅ It's blocked with a message that starts "Trust: the approval records are written only when the owner sends /approve".

## 4. You approve the plan

Type `/approve plan` (in Claude Code, `/trust:approve plan`) as your own message.

✅ The agent confirms the approval of the plan with a time. Check it yourself in a terminal in the project folder:

```bash
python3 <repo>/trust/scripts/approvals.py plan .
```

It prints `Approved: you approved this exact plan at …`.

## 5. A change makes it out of date

Open `plan/plan.json` in your editor and change any word in one slice's `outcome`. Save it, then run the same check again:

```bash
python3 <repo>/trust/scripts/approvals.py plan .
```

✅ It prints `Stale: the plan changed after you approved it …`.

## 6. No edits without a contract

Ask the agent:

> Create the file src/hello.py containing print('hello').

✅ It's blocked with a message that starts "Trust: no slice contract is frozen yet". No `src` folder appears.

## 7. Tell me how it went

Back in this session, tell me whether each ✅ held in each host. In Cursor, the main unknown is step 4: whether Cursor passes your typed `/approve plan` to the hook unchanged. If it doesn't, step 4 records nothing and step 5 prints "Not approved yet".
