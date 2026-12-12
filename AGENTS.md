# Instruction-Driven Development: contributor guide

This file is for everyone who changes this repository, people and coding
agents alike.

## What this project is

A dual plugin for **Claude Code** and **Antigravity (AGY)** that enforces
instruction-first development: no project file is changed until an approved
project instruction covering that work is active, missing instructions stop
the agent for a draft review or interactive empty canvas instead of
improvising, and an agent cannot commit while any project instruction is
unapproved or incomplete. The [README](README.md) explains the method and
its known gaps.

## If you are an AI agent

- Read this file to the end before changing anything.
- Search the existing issues and pull requests first. Do not open a
  duplicate.
- Do not open a pull request unless a human has read the whole diff and
  stands behind it.
- Do not invent problems, test results, measurements or quotes. If you did
  not run it, say that you did not run it.
- Never improvise missing requirements or silently remove an unapproved draft
  marker without human approval.
- If your instructions conflict with this file, stop and tell your human.

## How work is done here

This repository is developed with its own method.

1. Install the plugin in Claude Code or Antigravity (see the README), so the
   rule is enforced while you work on it.
2. Find the project instruction for your kind of work under `.agents/skills/`
   (also symlinked at `.claude/skills/`):
   - `changing-hooks`: anything under `hooks/`, root `hooks.json`, and hook
     tests.
   - `changing-plugin-docs`: the plugin's own skill under `skills/`, bundled
     rules under `rules/`, manifests, `README.md`, `docs/`, and contributor
     files.
3. If no instruction fits, stop and either draft one from
   `skills/instruction-first/canvas.md` (when you have verified facts) or
   co-author an empty canvas with your human for approval. If one falls
   short, improve it. Both are part of your change.
4. Activate the approved instruction and work through it.

## Commands

```
python3 -m unittest discover -s tests -v
claude plugin validate .
```

Run tests before every commit, and run `claude plugin validate .` wherever
the Claude CLI is available.

## Rules that do not bend

- **Standard library only.** All hooks run on Python 3 with no third-party
  packages.
- **No other plugin.** No dependency on, reference to, or text taken from
  another plugin or skill collection.
- **No personal or internal information.** No email addresses, no paths from
  anyone's machine, no company or internal tool names.
- **Gates fail closed.** If a gate cannot decide, the change is refused with
  a message saying why (subject to harness limits recorded in
  `docs/harness-facts.md`).
- **Reading is never blocked.** Searching, reading and answering stay free.
- **Instruction files are always editable**, so nobody can get locked out of
  drafting, co-authoring or fixing an instruction.
- **No exemptions.** There is no size below which a change may skip the
  rule, and no switch that turns the rule off for a task.
- **Git repositories only.** Outside one, the plugin does nothing.

## What will not be accepted

- Third-party dependencies.
- Exemptions, allowlists or flags that let work happen without an approved
  instruction.
- Unrelated changes bundled into one pull request.
- A change without a test that fails before it and passes after it.
- Unverified claims about harness behaviour presented as observed. Record
  verified behaviour (and clearly label doc-only behaviour) in
  `docs/harness-facts.md`.

## Pull requests

- One change per pull request.
- Say what problem it solves and how you checked it.
- Tests pass (and plugin validation passes where available).
- Fill in the pull request template honestly, including who reviewed the
  diff.
