---
name: instruction-first
description: Use before changing any file in a project, however small the change. Explains the instruction-first loop, including how to find a project instruction, stop and propose a draft or empty canvas for user approval when none exists, work strictly within it, and review it when done.
---

# Instruction first

In this project every change is governed by a written, approved instruction.
An agent may read to gather facts and ask to resolve ambiguity, but must never
improvise steps or modify project files without an approved project
instruction covering that work.

A project instruction is either:
- a **skill** (`.agents/skills/<name>/SKILL.md` or `.claude/skills/<name>/SKILL.md`)
- a **scoped rule or task instruction** (`.agents/rules/*.md`,
  `.agents/instructions/*.md`, `.claude/rules/*.md`, or
  `.claude/instructions/*.md`) declaring `covers:`

Hooks enforce the rule: file edits are refused until an approved instruction
(without `IDD-DRAFT`) covering the target file is active in the session. There
is no exemption for small changes. Reading, searching and answering questions
need no instruction.

## The loop

1. **Find.** Check the project's existing skills and scoped rules/instructions
   for one that covers this work.
2. **None fits — stop, do not improvise.** Open [canvas.md](canvas.md) and
   [writing-instructions.md](writing-instructions.md):
   - **You have enough verified facts** from the repository and request:
     write a proposed instruction marked `IDD-DRAFT` and present it to the
     user for approval.
   - **Facts or decisions are missing:** present an empty canvas from
     [canvas.md](canvas.md) and fill it in iteratively with the user. Never
     guess requirements, architecture, or commands.
3. **Wait for approval.** Do not start changing project files while
   `IDD-DRAFT` is present; hooks will refuse the edit. Remove `IDD-DRAFT`
   only after the user approves the instruction.
4. **One fits but falls short:** update it with what is missing (confirming
   non-trivial changes with the user) before relying on it.
5. **Activate and follow.** Invoke the skill (or read the scoped
   rule/instruction) and follow what it says. Replace `IDD-TODO` lines as real
   work teaches concrete steps or pitfalls.
6. **Review at the end of the turn.** For each instruction you used, either
   record what this work taught in the right place or state plainly that the
   instruction was enough.
7. **Finish before committing.** Every `IDD-DRAFT` and `IDD-TODO` marker must
   be resolved and removed before `git commit` or `git push`.

## Where a lesson belongs

The active instruction is the entry point, not the only place to write things
down. Put each lesson where it will be found again:

| What you learned | Where it goes |
|---|---|
| How this kind of work is done: steps, order, commands, pitfalls | A project skill (`.agents/skills/` or `.claude/skills/`) |
| Constraints tied to specific files or a layer | A scoped rule (`.agents/rules/` or `.claude/rules/`) with `covers:` |
| Requirements or design for one concrete change | A task instruction (`.agents/instructions/`) |
| A fact that holds for the whole project, whatever the work | Project instructions (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`) |
| Something that must never happen | A hook. Propose it to the user; do not add one on your own |
| A mechanical step repeated every time | A script next to the skill, referenced by the skill |

When a lesson goes somewhere other than the active instruction, link to it in
one line. Do not duplicate the same text in two places.

## When things do not go as described

- **An edit is refused because `IDD-DRAFT` is present.** Present the draft or
  canvas to the user, incorporate their feedback, and remove `IDD-DRAFT` only
  after they approve it.
- **A file is "not covered by the approved instructions in use".** The active
  instructions declare `covers:` patterns and this file is outside them. Load
  or invoke an approved instruction that covers it, or stop and draft one.
- **A shell command changed uncovered files.** Shell commands are checked by
  comparing repository snapshots before and after they run. Activate an
  approved instruction covering those files and verify the changes against it,
  or undo them. Commit, push and finishing the turn stay blocked until then.
- **Platform-specific quirks** (protected `.claude/` writes, `/reload-skills`,
  compaction, or `.agents/` vs `.claude/` layout): open [platforms.md](platforms.md).

## Which file to open

- [canvas.md](canvas.md): open when no instruction exists. Contains the skill
  canvas, the scoped rule/instruction canvas, and the draft-vs-canvas rules.
- [writing-instructions.md](writing-instructions.md): open before creating or
  editing an instruction. How to scope it, describe it, and keep it concise.
- [platforms.md](platforms.md): open when working across Claude Code and
  Antigravity, or when a harness-specific permission or discovery issue occurs.
