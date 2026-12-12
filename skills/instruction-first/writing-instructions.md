# Writing project instructions

## Choose the right kind of instruction

- **Skill** (`.agents/skills/<name>/SKILL.md` or `.claude/skills/<name>/SKILL.md`):
  a repeatable kind of work with its own commands, order of steps, and
  pitfalls (for example `changing-api-layer`, `writing-migrations`).
- **Scoped rule** (`.agents/rules/<name>.md` or `.claude/rules/<name>.md`):
  constraints tied to particular files or directories. Always declares
  `covers:` so reading it unlocks only those files.
- **Task instruction** (`.agents/instructions/<name>.md`):
  requirements, decisions, and verification criteria for one concrete change
  so the agent does not invent behavior. Always declares `covers:`.

Before creating a new instruction, check whether an existing one already
covers this kind of work:
- It does, but something is missing: extend it.
- The work is a clearly different activity: create a new one.
- A catch-all instruction ("general development", "misc", "small edits")
  defeats the rule. Name the real kind of work or scope instead.

## Name, description and covers

- `name`: lowercase words joined by hyphens (at most 64 characters).
- `description`: what the instruction covers and when it applies, in the words
  a user would use. At most 1,024 characters. Start skills with "Use when".
  Avoid a colon followed by a space inside it so YAML parsers accept it.
- `covers` (or `metadata.covers` on skills): comma-separated glob patterns
  relative to the repository root (`src/api/**, tests/api/**`). `*` and `**`
  match across directories; a directory name covers everything beneath it.
  Required on scoped rules and task instructions; strongly recommended on
  skills whenever the work maps to particular files.

## Keep instructions as signposts

The main instruction file is read in full whenever activated, so keep it short:
- goal, constraints and commands
- ordered steps and verification
- one line per detail file saying when to open it

Put long reference tables, checklists, or worked examples in sibling `.md`
files so they are loaded only when needed.

Limits:
- Main file stays under 500 lines.
- Detail files are linked directly from the main file (one level deep).
- A detail file longer than 100 lines starts with a table of contents.

## What belongs in an instruction

- Project-specific commands, paths and invariants.
- Decisions confirmed with the user (never guesses).
- Ordering constraints and verification steps.
- Mistakes that actually happened and how to prevent them.

## What does not

- General language or tool knowledge the model already has.
- Duplicates of text already in `AGENTS.md` or `CLAUDE.md` (link instead).
- Unverified guesses about what might be needed.

## Keeping instructions honest

Update an instruction in the same session whenever real work proves it wrong
or incomplete. Remove stale steps immediately; a stale instruction is worse
than a missing one.
