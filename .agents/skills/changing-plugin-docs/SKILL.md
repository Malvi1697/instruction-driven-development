---
name: changing-plugin-docs
description: Use when changing the plugin's own instruction-first skill under skills/instruction-first/, bundled rules under rules/, manifests, README, changelog, harness facts, or contributor files (AGENTS.md, CONTRIBUTING.md, SECURITY.md, CODE_OF_CONDUCT.md, .github templates) in this repository.
metadata:
  covers: skills/**, rules/**, plugin.json, .claude-plugin/**, README.md, AGENTS.md, CLAUDE.md, CHANGELOG.md, CONTRIBUTING.md, SECURITY.md, CODE_OF_CONDUCT.md, docs/**, .github/**, tests/test_plugin_skill.py, tests/test_repo_docs.py
---

# Changing the plugin's documentation and skill

## Goal

Someone who has never seen the project can install it in Claude Code or
Antigravity, understand the instruction-first rule and its gaps, and author
good project instructions from these files alone.

## Constraints

- All text is written for this project. Nothing is copied from another plugin
  or skill collection, and none is mentioned by name.
- No personal or internal information: no email addresses, no paths from a
  developer's machine, no company or internal tool names.
- `skills/instruction-first/SKILL.md` stays under 500 lines and links each
  detail file directly; detail files do not link to further `.md` files and
  stay at or under 100 lines.
- The frontmatter description of a skill has no colon followed by a space.
- Files under `.agents/skills/` and `.claude/skills/` in this repository must
  not contain the draft or incomplete marker text, not even as an example.
  Say "the draft marker" or "the incomplete marker".
- The README's "Known gaps" section stays truthful. A gap is removed only when
  a test or verified harness check shows it is closed.

## Commands

```
python3 -m unittest discover -s tests -v
claude plugin validate .
```

## Steps

1. If the change affects the plugin's skill, manifests, or contributor files,
   add or update the structural check in `tests/test_plugin_skill.py` or
   `tests/test_repo_docs.py` first.
2. Make the change. Describe behaviour as it is, not as planned.
3. If hook behaviour is described, read `hooks/idd_runtime.py`,
   `hooks/claude_hook.py`, `hooks/agy_hook.py`, and `docs/harness-facts.md`
   to confirm it; do not describe it from memory.
4. Add a line to `CHANGELOG.md` for anything a user would notice.
5. Run the commands above.
