# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.3.0] - 2026-12-12

### Changed

- Renamed the methodology and plugin from **Skill-Driven Development** to
  **Instruction-Driven Development (IDD)** to cover skills, scoped rules, and
  task instructions rather than skills alone.
- Split hook logic into a standalone stdlib core (`hooks/idd_core.py`),
  shared orchestration (`hooks/idd_runtime.py`), and thin harness adapters
  (`hooks/claude_hook.py` and `hooks/agy_hook.py`).
- Replaced the `skill-first` skill with `skills/instruction-first/`, adding
  the stop-and-co-author protocol (draft when facts exist, empty canvas when
  facts are missing) and `canvas.md`, `writing-instructions.md`, and
  `platforms.md`.
- Moved this repository's own project skills to `.agents/skills/` with a
  `.claude/skills` symlink for cross-tool discovery.

### Added

- Native **Antigravity (AGY)** plugin support: root `plugin.json`, root
  `hooks.json`, bundled `rules/AGENTS.md`, and `hooks/agy_hook.py` using the
  strict camelCase protojson hook contract (`SessionStart`, `PreInvocation`,
  `PreToolUse`, `PostToolUse`, `Stop`).
- `IDD-DRAFT` approval gate: unapproved drafts and canvases block code edits
  until the user approves them and `IDD-DRAFT` is removed (`IDD-TODO`
  continues to block `git commit` and `git push`).
- Scoped rules and task instructions under `.agents/rules/`,
  `.agents/instructions/`, `.claude/rules/`, and `.claude/instructions/`
  (requiring `covers:`), activated when read with `Read` (Claude Code) or
  `view_file` (Antigravity).
- Cross-tool discovery across `.agents/` and `.claude/` with symlink
  deduplication preferring `.agents/`.

## [0.2.1] - 2026-11-30

### Added

- The `skill-first` skill now says where each kind of lesson belongs: the
  skill, the project's instructions, a hook, or a script next to the skill.

## [0.2.0] - 2026-11-19

### Changed

- Shell commands are no longer refused for what their text looks like. The
  repository is compared before and after each command. Changes with no
  skill covering them are reported to Claude and hold back commit, push and
  the end of the turn until a skill is invoked or the change is undone.
  This catches formatters, package managers and scripts, and ends refusals
  of harmless commands such as a redirect into a temporary directory.

### Added

- `metadata.covers` in a skill's frontmatter limits the skill to the files
  matching its glob patterns.
- `python3 hooks/sdd_core.py lint [directory]` checks that every project
  skill is complete, for use in a pre-commit hook or in CI.
- Skills in a git-ignored nested `.claude/skills/` are found when the
  session works in or below that directory.
- Session files older than 30 days are removed at session start.

## [0.1.0] - 2026-11-19

### Added

- Edit gate: file changes inside a git repository are refused until a
  project skill has been invoked in the session. Files under
  `.claude/skills/` are always editable.
- Shell gate: shell commands that match known ways of writing files are held
  to the same rule.
- Commit gate: `git commit` and `git push` are refused while any project
  skill is incomplete.
- End-of-turn review: after a turn that changed files, Claude is asked once
  to review the skills it used.
- Skill lint: frontmatter, description length, file length and leftover
  template markers.
- The `skill-first` skill with the loop, the rules for writing project
  skills and the base skill template.
- Session context at startup and after compaction.
