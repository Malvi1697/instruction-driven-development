# Instruction-Driven Development

A plugin for **Claude Code** and **Antigravity (AGY)** that makes written,
approved instructions come before any code change.

Test-driven development says: write the test, then the code.
Instruction-driven development (IDD) says: **have an approved instruction,
then do the work.** The agent may read freely to gather facts and ask
questions to resolve ambiguity, but it never improvises steps or modifies
project files without an approved project instruction covering that work.

## The loop

1. **Find** the project instruction for this work (a skill or a scoped
   rule/instruction).
2. **None exists? Stop — do not improvise:**
   - **Enough verified facts** from the repository and request: propose a
     draft instruction marked `IDD-DRAFT` and ask the user to approve it.
   - **Facts or decisions are missing:** offer an empty canvas from
     `skills/instruction-first/canvas.md` and fill it in iteratively with the
     user.
3. **Wait for approval.** While `IDD-DRAFT` is present, hooks block edits to
   project files. Remove `IDD-DRAFT` only after the user approves.
4. **Activate and follow** the instruction, filling in remaining `IDD-TODO`
   sections as real work confirms them.
5. **Review** every instruction you used when the turn ends: put lessons
   where they belong (skill, scoped rule, project instructions, hook or
   script), or confirm the instruction was enough.
6. **Commit** only when no project instruction contains `IDD-DRAFT` or
   `IDD-TODO`.

## Kinds of project instructions

IDD is not limited to skills. Project instructions live in the repository and
are committed with the code:

| Kind | Where it lives | Unlocks code edits? |
|---|---|---|
| **Project rules (always-on)** | `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` | No (prevents a blanket bypass) |
| **Skills (playbooks)** | `.agents/skills/<name>/SKILL.md` or `.claude/skills/<name>/SKILL.md` | Yes, once invoked and approved (no `IDD-DRAFT`) |
| **Scoped rules** | `.agents/rules/*.md` or `.claude/rules/*.md` | Yes, once read and approved; must declare `covers:` |
| **Task instructions / specs** | `.agents/instructions/*.md` or `.claude/instructions/*.md` | Yes, once read and approved; must declare `covers:` |

For cross-tool repositories, store instructions in `.agents/` and `AGENTS.md`,
keep `CLAUDE.md` containing `@AGENTS.md`, and symlink `.claude/skills` to
`../.agents/skills`. Both hooks discover `.agents/` and `.claude/` and
deduplicate symlinks automatically.

## Rules

- **Always.** There is no exemption for small changes. A typo fix goes
  through an instruction too.
- **No improvisation.** Missing instructions stop the agent for a draft
  review or an interactive empty canvas — never silent guessing.
- **Instructions are signposts.** Main files stay under 500 lines and link
  one level deep to detail `.md` files read only when needed.
- **Hooks enforce it.** The rule is checked mechanically by lifecycle hooks
  in both Claude Code and Antigravity, not left to the agent's goodwill.

## What the plugin does

| When | What happens |
|---|---|
| A session starts in a git repository | The IDD rule is injected. `.claude/skills/` (Claude Code) or `.agents/skills/` (Antigravity) is created if missing. |
| Agent tries to edit a file with no approved instruction covering it | Refused, instructing the agent to load an instruction or stop and propose a draft/canvas. |
| Agent activates an instruction that still contains `IDD-DRAFT` | File edits are refused until the user approves the draft and `IDD-DRAFT` is removed. |
| Agent edits an instruction file (`.agents/skills/`, `.agents/rules/`, `.agents/instructions/`, `.claude/skills/`, `.claude/rules/`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`) | Always allowed, so instructions can always be drafted, improved or reviewed. |
| Agent runs a shell command | The command runs. The repository is compared before and after it; if uncovered files changed, the agent is told to bring them under an approved instruction or undo them, and commit, push and finishing the turn stay blocked until then. |
| A turn that changed files ends | The agent is asked once to review the instructions it used. |
| Agent runs `git commit` or `git push` while any project instruction is unapproved or incomplete | Refused, naming each instruction and what is missing. |

An instruction is incomplete when it has no frontmatter, no description (or
over 1,024 characters), no name (for skills), no `covers` patterns (for
scoped rules and task instructions), 500 lines or more, or contains
`IDD-DRAFT` or `IDD-TODO`.

Reading, searching and answering questions are never blocked, and no shell
command is refused for what it might write. Outside a git repository the
plugin does nothing.

### Limiting an instruction to specific files

Scoped rules and task instructions **must** declare `covers:` in their
frontmatter (failing closed if omitted). Skills may also declare
`metadata.covers` (or `covers`) to unlock only matching paths:

```yaml
---
name: writing-migrations
description: Use when adding or changing a database migration.
metadata:
  covers: db/migrations/**, db/schema.sql
---
```

With only this instruction in use, editing any file outside those patterns is
refused until an approved instruction covering it is activated.

## Install

Requirements: Python 3 and git. All hooks use the Python standard library
only.

### Claude Code

This repository is its own marketplace. In a Claude Code session:

```
/plugin marketplace add Malvi1697/skill-driven-development
/plugin install instruction-driven-development@instruction-driven-development
```

On Claude Code 2.1.275 or later:

```
/plugin install instruction-driven-development --marketplace Malvi1697/skill-driven-development
```

### Antigravity (AGY)

This repository is a native Antigravity plugin (`plugin.json`, root
`hooks.json`, `rules/AGENTS.md`, and `skills/instruction-first/`). Clone or
place it under your Antigravity plugins directory (for example
`.agents/plugins/instruction-driven-development/` for a workspace or
`~/.gemini/config/plugins/instruction-driven-development/` globally), or
register its path in `plugins.json`.

## Good to know

- **Claude Code asks before writing under `.claude/`.** Approve edits to the
  project's `.claude` folder for the session. Headless runs (`claude -p`)
  cannot edit `.claude/`.
- **A skill created in a brand-new `.claude/skills/` folder** may need
  `/reload-skills` once before Claude Code can invoke it.
- **Keep the set of skills focused.** Skill descriptions share a context
  listing budget; prefer distinct, well-scoped instructions over one per
  ticket.

## Checking instructions outside an agent

The hooks only see what the agent does. To hold hand-made commits to the same
standard, copy the single standalone file `hooks/idd_core.py` into your
repository (for example as `tools/check_instructions.py`) and run:

```
python3 tools/check_instructions.py lint
```

It exits with 1 and lists every problem if any project instruction is
unapproved (`IDD-DRAFT`) or incomplete (`IDD-TODO`, missing frontmatter,
missing `covers` on scoped rules, or over size limits). Add it to
`.git/hooks/pre-commit` or CI.

## Known gaps

- A skill without `covers` unlocks every file once approved and invoked,
  whether or not it fits the work. Use `metadata.covers` whenever work maps
  to specific paths; scoped rules and task instructions always require
  `covers`.
- Removing `IDD-DRAFT` is a file edit, which relies on the agent following
  the rule not to remove `IDD-DRAFT` without user approval.
- Shell changes are detected after the command runs, not prevented before.
  Commit, push and finishing the turn stay blocked until brought under an
  approved instruction or undone, but the files have already changed.
- Changes to git-ignored files and background commands still running when the
  snapshot completes are not seen.
- `git commit` and `git push` are recognised by pattern. A git alias or
  obfuscated invocation can slip past the commit gate.
- In Antigravity (AGY), user and workspace hooks fail open if Python 3 is
  missing or a hook script crashes (unlike Claude Code, where `PreToolUse`
  fails closed via `exit 2`). Use the standalone `lint` check in CI or a git
  pre-commit hook alongside it.
- Antigravity hook payloads and tool names were implemented against the
  Antigravity customization documentation and verified with unit tests; live
  harness verification is tracked in [docs/harness-facts.md](docs/harness-facts.md).
- Commits made by hand outside an agent are not checked by hooks; use the
  standalone `lint` check above.

## Development

```
python3 -m unittest discover -s tests -v
claude plugin validate .
```

Contributing: read [AGENTS.md](AGENTS.md). This repository is developed with
its own method.

## License

[MIT](LICENSE)
