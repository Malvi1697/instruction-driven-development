import re
import tempfile
import unittest

from helpers import PLUGIN_ROOT, join, read, write
from idd_core import DRAFT_MARKER, TODO_MARKER, is_draft, lint_instruction, parse_frontmatter

SKILL = join(PLUGIN_ROOT, "skills/instruction-first")
DETAIL_FILES = ("canvas.md", "writing-instructions.md", "platforms.md")


class PluginSkillTest(unittest.TestCase):
    def test_frontmatter(self):
        fm = parse_frontmatter(read(join(SKILL, "SKILL.md")))
        self.assertEqual(fm["name"], "instruction-first")
        self.assertTrue(0 < len(fm["description"]) <= 1024)
        self.assertNotIn(": ", fm["description"])  # would break real YAML parsers

    def test_says_where_each_kind_of_lesson_belongs(self):
        body = read(join(SKILL, "SKILL.md"))
        section = body.split("## Where a lesson belongs", 1)[1].split("\n## ", 1)[0]
        for place in ("skill", "scoped rule", "AGENTS.md", "CLAUDE.md", "GEMINI.md", "hook", "script"):
            self.assertIn(place, section)

    def test_size_limits(self):
        self.assertLess(len(read(join(SKILL, "SKILL.md")).splitlines()), 500)
        for name in DETAIL_FILES:
            self.assertLessEqual(len(read(join(SKILL, name)).splitlines()), 100, name)

    def test_skill_md_links_all_detail_files_one_level_deep(self):
        body = read(join(SKILL, "SKILL.md"))
        for name in DETAIL_FILES:
            self.assertIn(name, body)
            self.assertEqual(re.findall(r"\]\(([^)]+\.md)\)", read(join(SKILL, name))), [], name)

    def test_both_canvas_blocks_start_as_unapproved_drafts_and_become_valid_when_filled(self):
        blocks = re.findall(r"```(?:markdown|md)?\n(.*?)```", read(join(SKILL, "canvas.md")), re.S)
        self.assertEqual(len(blocks), 2)
        skill_block, rule_block = blocks

        for section in ("## Goal", "## Constraints", "## Commands", "## Steps", "## Verification", "## References"):
            self.assertIn(section, skill_block)
        for section in ("## Goal", "## Constraints", "## Steps", "## Verification"):
            self.assertIn(section, rule_block)

        with tempfile.TemporaryDirectory() as d:
            # Skill canvas
            write(d, "x/SKILL.md", skill_block)
            self.assertTrue(is_draft(join(d, "x")))
            problems = lint_instruction(join(d, "x"))
            self.assertTrue(any(DRAFT_MARKER in p for p in problems))
            self.assertTrue(any(TODO_MARKER in p for p in problems))

            filled_skill = skill_block.replace(DRAFT_MARKER, "").replace(TODO_MARKER, "filled in")
            filled_skill = re.sub(r"(?m)^name:.*$", "name: x", filled_skill)
            filled_skill = re.sub(r"(?m)^description:.*$", "description: Use when doing x.", filled_skill)
            filled_skill = re.sub(r"(?m)^  covers:.*$", "  covers: src/**", filled_skill)
            write(d, "x/SKILL.md", filled_skill)
            self.assertFalse(is_draft(join(d, "x")))
            self.assertEqual(lint_instruction(join(d, "x")), [])

            # Scoped rule canvas
            rule_path = write(d, "rule.md", rule_block)
            self.assertTrue(is_draft(rule_path))
            rule_problems = lint_instruction(rule_path)
            self.assertTrue(any(DRAFT_MARKER in p for p in rule_problems))
            self.assertTrue(any(TODO_MARKER in p for p in rule_problems))

            filled_rule = rule_block.replace(DRAFT_MARKER, "").replace(TODO_MARKER, "filled in")
            filled_rule = re.sub(r"(?m)^name:.*$", "name: api-rules", filled_rule)
            filled_rule = re.sub(r"(?m)^description:.*$", "description: Rules for API files.", filled_rule)
            filled_rule = re.sub(r"(?m)^covers:.*$", "covers: src/api/**", filled_rule)
            write(d, "rule.md", filled_rule)
            self.assertFalse(is_draft(rule_path))
            self.assertEqual(lint_instruction(rule_path), [])


if __name__ == "__main__":
    unittest.main()
