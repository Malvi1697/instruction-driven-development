# Instruction canvases

Use this file when no project instruction covers the work.

## Draft vs. empty canvas

- **Enough verified facts** (from the repository and the user's request):
  fill in the known sections, keep `IDD-DRAFT` at the top, and ask the user
  to review and approve before changing project files.
- **Missing facts or ambiguous requirements:** present the empty canvas below
  to the user and fill each section together, one question at a time. Never
  invent requirements, architecture, or commands.

While `IDD-DRAFT` is present, hooks block edits to project files. Remove
`IDD-DRAFT` only after the user approves. Remaining `IDD-TODO` lines may stay
during work as you learn details, but none may remain at `git commit` or
`git push`.

## Skill canvas

Save into `.agents/skills/<name>/SKILL.md` (or `.claude/skills/<name>/SKILL.md`).

```markdown
---
name: IDD-TODO
description: IDD-TODO
metadata:
  covers: IDD-TODO
---

IDD-DRAFT Remove this line only after the user approves this instruction.

# IDD-TODO Title naming the kind of work

## Goal

IDD-TODO What a good result of this kind of work looks like, in a sentence or two.

## Constraints

IDD-TODO What must not be changed or broken, and what must stay compatible.

## Commands

IDD-TODO The project commands this work needs, such as run, test, lint and build.

## Steps

IDD-TODO The steps in the order they are done. Fill in as the work confirms them.

## Verification

IDD-TODO How to prove the change works before finishing.

## References

IDD-TODO One line per detail file next to this one, saying when to open it.
```

## Scoped rule or task instruction canvas

Save into `.agents/rules/<name>.md` or `.agents/instructions/<name>.md`
(or `.claude/rules/<name>.md`). `covers` is required on scoped rules and task
instructions.

```markdown
---
name: IDD-TODO
description: IDD-TODO
covers: IDD-TODO
---

IDD-DRAFT Remove this line only after the user approves this instruction.

# IDD-TODO Title naming the scope or task

## Goal

IDD-TODO What this rule enforces or what this task must achieve.

## Constraints

IDD-TODO Non-negotiable boundaries, invariants, and out-of-scope items.

## Steps

IDD-TODO Concrete steps or checks required when touching covered files.

## Verification

IDD-TODO Commands or checks that prove compliance.
```
