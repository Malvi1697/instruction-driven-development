# Claude Code and Antigravity notes

Instruction-Driven Development shares one core rule across both harnesses,
with a few platform-specific behaviors to know.

## Where project instructions live

- **Cross-tool layout (recommended):** store project skills and scoped rules
  under `.agents/skills/`, `.agents/rules/`, and `.agents/instructions/`, with
  global project rules in `AGENTS.md`.
- **Sharing with Claude Code:** keep `CLAUDE.md` containing `@AGENTS.md`, and
  symlink `.claude/skills` to `../.agents/skills` (on platforms that support
  symlinks). Both hooks discover instructions under `.agents/` and `.claude/`
  automatically and deduplicate symlinks.

## Claude Code specifics

- **Activation:** project skills unlock via the `Skill` tool or `/skill-name`
  (`UserPromptExpansion`); scoped rules/instructions unlock when read with the
  `Read` tool.
- **Protected `.claude/` folder:** Claude Code asks before writing under
  `.claude/`. Tell the user they can allow edits to the project's `.claude`
  folder for the session. Headless runs (`claude -p`) cannot edit `.claude/`.
- **Newly created skills:** if the `Skill` tool does not list a skill you just
  created, ask the user to run `/reload-skills`, then invoke it again.
- **After compaction:** re-invoke or re-read the instructions listed in the
  startup compaction reminder before continuing.

## Antigravity (AGY) specifics

- **Activation:** project skills unlock via `lookup_skill` or `lookup_skills`;
  scoped rules/instructions unlock when read with `view_file`.
- **Shell warnings:** `PostToolUse` does not overwrite command output. When a
  shell command modifies uncovered files, the warning is injected before the
  next model call (`PreInvocation`), and commit, push and `Stop` stay blocked
  until resolved.
- **Hook error behavior:** user and workspace hooks in Antigravity fail open
  if a hook script crashes or emits invalid JSON. Keep Python 3 available and
  run the standalone lint check in CI or a git pre-commit hook as a second
  line of defense.
