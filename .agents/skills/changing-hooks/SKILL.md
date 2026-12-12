---
name: changing-hooks
description: Use when changing anything under hooks/, root hooks.json, or hook tests in this repository. Covers the shared core, Claude Code and Antigravity adapters, instruction linting, draft and todo markers, session state, shell snapshots and hook registration.
metadata:
  covers: hooks/**, hooks.json, tests/test_core_*.py, tests/test_claude_hooks.py, tests/test_agy_hooks.py, tests/helpers.py
---

# Changing the hooks

## Goal

The hooks keep one promise across Claude Code and Antigravity: no project file
changes without an approved project instruction covering that work, and no
agent commit while any project instruction is unapproved or incomplete. A
change here is good when that promise holds on both harnesses and tests prove
the new behaviour.

## Constraints

- Python 3 standard library only.
- Gates fail closed: an error in a `PreToolUse` path must refuse the tool call
  with a clear message (exit 2 + stderr on Claude Code; exit 0 + deny JSON on
  Antigravity), never let it through.
- Reading must stay free. No shell command is refused except `git commit` and
  `git push`; what a command wrote is judged after it ran, by comparing
  repository snapshots.
- Instruction files (`.agents/skills/`, `.agents/rules/`,
  `.agents/instructions/`, `.claude/skills/`, `.claude/rules/`,
  `.claude/instructions/`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`) are always
  editable.
- Outside a git repository the hooks do nothing and create nothing.
- Unapproved instructions carrying the draft marker must never unlock edits;
  scoped rules and task instructions without `covers` must never unlock edits.
- User-facing messages are constants at the top of `hooks/idd_runtime.py`.
  Tests match on parts of them; change both together.

## Commands

```
python3 -m unittest discover -s tests -v
claude plugin validate .
```

## Steps

1. Write the failing test first and watch it fail.
   - Pure decision logic goes in `hooks/idd_core.py`, tested in
     `tests/test_core_*.py`.
   - Shared orchestration goes in `hooks/idd_runtime.py`.
   - Harness I/O goes in `hooks/claude_hook.py` (`tests/test_claude_hooks.py`)
     and `hooks/agy_hook.py` (`tests/test_agy_hooks.py`).
2. Make it pass with the smallest change.
3. For a change to how commit and push are recognised, add the command to
   `tests/test_core_bash.py`, together with a look-alike that must not match.
4. If the change depends on a harness's hook input or output format, record
   verified behaviour (and clearly mark doc-only facts until live-checked) in
   `docs/harness-facts.md`.
5. If behaviour visible to users changed, update `README.md` and
   `CHANGELOG.md` with the `changing-plugin-docs` skill.
6. Run the commands above.

## Known traps

- Session state is keyed by `session_id` (Claude) or `conversationId` (AGY),
  and subagents may share the session id.
- Project roots and paths are compared after resolving symlinks, and skill
  discovery deduplicates symlinks preferring `.agents/` over `.claude/`.
- Snapshots compare modification time and size of the files git lists as
  changed or untracked. In tests, change a file's size, not just its content.
- `hooks/idd_core.py` must stay a single standalone file with no imports from
  the rest of the plugin; people copy it into their projects to run `lint`.
- Antigravity `hooks.json` must live at the plugin root and use flat arrays
  for `SessionStart`, `PreInvocation` and `Stop`, and grouped matcher arrays
  for `PreToolUse` and `PostToolUse`.
