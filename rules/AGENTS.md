# Instruction-Driven Development

In any git repository where this plugin is enabled, every change is governed
by a written, approved project instruction.

- **Read freely, never improvise.** Reading files, searching, and asking
  questions are always allowed. Changing project files without an approved
  instruction is blocked by hooks.
- **Find first.** Look for a matching project skill (`.agents/skills/` or
  `.claude/skills/`) or scoped rule/instruction (`.agents/rules/`,
  `.agents/instructions/`, `.claude/rules/`) and activate it before editing.
- **Missing instruction? Stop and co-author.**
  - If you have enough verified facts from the repository and request, draft
    an instruction marked `IDD-DRAFT` and ask the user to approve it.
  - If facts are missing, present an empty canvas and fill it in step by step
    with the user. Never invent requirements or steps.
  - Only remove `IDD-DRAFT` and begin editing after the user approves.
- **Review and finish.** Review the instructions you used at the end of the
  turn. No `IDD-DRAFT` or `IDD-TODO` marker may remain when committing or
  pushing.

Follow the `instruction-first` skill for the full loop, canvases, and
platform details.
