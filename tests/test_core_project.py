import os
import tempfile
import unittest

from helpers import VALID_RULE, VALID_SKILL, RepoTestCase, join, write
from idd_core import (
    DRAFT_MARKER,
    TODO_MARKER,
    covers,
    find_scoped_instruction,
    find_skill,
    is_draft,
    is_instruction_file,
    lint_instruction,
    list_instructions,
    list_scoped_instructions,
    list_skills,
    parse_frontmatter,
    path_matches,
    project_root,
)


class ProjectRootTest(RepoTestCase):
    def test_root_of_existing_file(self):
        write(self.repo, "src/a.py", "x")
        self.assertEqual(project_root(join(self.repo, "src/a.py")), self.repo)

    def test_root_of_file_in_missing_directories(self):
        self.assertEqual(project_root(join(self.repo, "new/deep/dir/a.py")), self.repo)

    def test_none_outside_git(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(project_root(join(d, "a.py")))

    def test_git_failure_is_an_error_not_no_repository(self):
        saved = os.environ["PATH"]
        os.environ["PATH"] = "/nonexistent"
        self.addCleanup(os.environ.__setitem__, "PATH", saved)
        with self.assertRaises(RuntimeError):
            project_root(join(self.repo, "a.py"))

    def test_inside_dot_git_is_an_error(self):
        with self.assertRaises(RuntimeError):
            project_root(join(self.repo, ".git/hooks/pre-commit"))

    def test_root_through_symlink(self):
        link = self.repo + "-link"
        os.symlink(self.repo, link)
        self.addCleanup(os.remove, link)
        self.assertEqual(project_root(join(link, "a.py")), self.repo)


class InstructionPathTest(RepoTestCase):
    def test_always_editable_instruction_paths(self):
        for rel in (
            ".agents/skills/x/SKILL.md",
            ".agents/rules/api.md",
            ".agents/instructions/task.md",
            ".claude/skills/x/SKILL.md",
            ".claude/rules/api.md",
            ".claude/instructions/task.md",
            "pkg/.agents/skills/x/notes.md",
            "pkg/.claude/skills/x/notes.md",
            "AGENTS.md",
            "CLAUDE.md",
            "GEMINI.md",
            "pkg/AGENTS.md",
        ):
            self.assertTrue(is_instruction_file(join(self.repo, rel), self.repo), rel)

    def test_non_instruction_paths(self):
        for rel in (
            "src/skills/x.md",
            "src/rules/api.md",
            ".claude/settings.json",
            ".agents/hooks.json",
            "README.md",
        ):
            self.assertFalse(is_instruction_file(join(self.repo, rel), self.repo), rel)

    def test_inside_through_symlink(self):
        link = self.repo + "-link"
        os.symlink(self.repo, link)
        self.addCleanup(os.remove, link)
        self.assertTrue(is_instruction_file(join(link, ".agents/skills/x/SKILL.md"), self.repo))


class InstructionDiscoveryTest(RepoTestCase):
    def test_lists_agents_and_claude_skills_and_nested(self):
        write(self.repo, ".agents/skills/api/SKILL.md", VALID_SKILL)
        write(self.repo, ".claude/skills/legacy/SKILL.md", VALID_SKILL.replace("api", "legacy"))
        write(self.repo, "pkg/.agents/skills/ui/SKILL.md", VALID_SKILL.replace("api", "ui"))
        write(self.repo, ".agents/skills/empty/notes.md", "x")  # no SKILL.md
        self.assertEqual(
            list_skills(self.repo),
            [
                join(self.repo, ".agents/skills/api"),
                join(self.repo, ".claude/skills/legacy"),
                join(self.repo, "pkg/.agents/skills/ui"),
            ],
        )

    def test_symlinked_claude_skills_deduplicated_preferring_agents(self):
        write(self.repo, ".agents/skills/api/SKILL.md", VALID_SKILL)
        os.makedirs(join(self.repo, ".claude"), exist_ok=True)
        os.symlink(join("..", ".agents", "skills"), join(self.repo, ".claude", "skills"))
        self.assertEqual(list_skills(self.repo), [join(self.repo, ".agents/skills/api")])
        self.assertEqual(find_skill(self.repo, "api"), join(self.repo, ".agents/skills/api"))

    def test_lists_scoped_rules_and_instructions(self):
        write(self.repo, ".agents/rules/api.md", VALID_RULE)
        write(self.repo, ".agents/instructions/auth-spec.md", VALID_RULE.replace("api-rules", "auth-spec"))
        write(self.repo, ".claude/rules/web.md", VALID_RULE.replace("api-rules", "web-rules"))
        write(self.repo, "AGENTS.md", "# Root rules\n")  # always-on root, not a scoped unlock file
        self.assertEqual(
            list_scoped_instructions(self.repo),
            [
                join(self.repo, ".agents/instructions/auth-spec.md"),
                join(self.repo, ".agents/rules/api.md"),
                join(self.repo, ".claude/rules/web.md"),
            ],
        )
        self.assertEqual(
            find_scoped_instruction(self.repo, join(self.repo, ".agents/rules/api.md")),
            join(self.repo, ".agents/rules/api.md"),
        )
        self.assertIsNone(find_scoped_instruction(self.repo, join(self.repo, "AGENTS.md")))

    def test_list_instructions_combines_skills_and_scoped(self):
        write(self.repo, ".agents/skills/api/SKILL.md", VALID_SKILL)
        write(self.repo, ".agents/rules/api.md", VALID_RULE)
        self.assertEqual(
            list_instructions(self.repo),
            [
                join(self.repo, ".agents/rules/api.md"),
                join(self.repo, ".agents/skills/api"),
            ],
        )

    def test_ignored_tree_not_listed(self):
        write(self.repo, ".gitignore", "node_modules/\n")
        write(self.repo, "node_modules/p/.agents/skills/x/SKILL.md", VALID_SKILL)
        self.assertEqual(list_skills(self.repo), [])

    def test_gitignored_agents_and_claude_directories_are_still_listed(self):
        write(self.repo, ".gitignore", ".agents/\n.claude/\n")
        write(self.repo, ".agents/skills/api/SKILL.md", VALID_SKILL)
        write(self.repo, ".agents/rules/api.md", VALID_RULE)
        write(self.repo, ".claude/skills/old/SKILL.md", VALID_SKILL.replace("api", "old"))
        self.assertEqual(
            list_skills(self.repo),
            [join(self.repo, ".agents/skills/api"), join(self.repo, ".claude/skills/old")],
        )
        self.assertEqual(list_scoped_instructions(self.repo), [join(self.repo, ".agents/rules/api.md")])
        self.assertEqual(find_skill(self.repo, "api"), join(self.repo, ".agents/skills/api"))

    def test_ignored_nested_skill_is_found_near_the_working_directory(self):
        write(self.repo, ".gitignore", ".agents/\n")
        write(self.repo, "pkg/.agents/skills/ui/SKILL.md", VALID_SKILL.replace("api", "ui"))
        self.assertEqual(list_skills(self.repo), [])
        near = join(self.repo, "pkg/src/deep")
        self.assertEqual(list_skills(self.repo, near), [join(self.repo, "pkg/.agents/skills/ui")])
        self.assertEqual(find_skill(self.repo, "ui", near), join(self.repo, "pkg/.agents/skills/ui"))

    def test_find_skill(self):
        write(self.repo, ".agents/skills/api/SKILL.md", VALID_SKILL)
        self.assertEqual(find_skill(self.repo, "api"), join(self.repo, ".agents/skills/api"))
        self.assertEqual(find_skill(self.repo, "/api"), join(self.repo, ".agents/skills/api"))
        self.assertIsNone(find_skill(self.repo, "other"))
        self.assertIsNone(find_skill(self.repo, "plugin:api"))


class CoversTest(RepoTestCase):
    def skill(self, frontmatter_extra):
        write(
            self.repo,
            ".agents/skills/api/SKILL.md",
            "---\nname: api\ndescription: Use when changing the API.\n" + frontmatter_extra + "---\n",
        )
        return join(self.repo, ".agents/skills/api")

    def test_no_metadata_means_no_restriction(self):
        self.assertIsNone(covers(self.skill("")))

    def test_metadata_covers_comma_separated(self):
        self.assertEqual(
            covers(self.skill("metadata:\n  covers: src/api/**, tests/api/**\n")),
            ["src/api/**", "tests/api/**"],
        )

    def test_top_level_covers_on_rule_file(self):
        path = write(self.repo, ".agents/rules/api.md", VALID_RULE)
        self.assertEqual(covers(path), ["src/api/**"])

    def test_inline_list_and_quotes(self):
        self.assertEqual(
            covers(self.skill('metadata:\n  covers: ["docs/**", "*.md"]\n')),
            ["docs/**", "*.md"],
        )

    def test_other_metadata_keys_do_not_restrict(self):
        self.assertIsNone(covers(self.skill("metadata:\n  owner: team-a\n")))

    def test_nested_keys_do_not_leak_into_description(self):
        fm = parse_frontmatter("---\nname: a\ndescription: >\n  Use when x. Note the word\n  covers: nothing here.\n---\n")
        self.assertIn("covers: nothing here.", fm["description"])
        self.assertNotIn("description.covers", fm)

    def test_path_matches(self):
        self.assertTrue(path_matches("src/api/v1/users.py", ["src/api/**"]))
        self.assertTrue(path_matches("README.md", ["*.md"]))
        self.assertTrue(path_matches("docs/guide/intro.md", ["*.md"]))
        self.assertTrue(path_matches("src/api", ["src/api"]))
        self.assertTrue(path_matches("src/api/a.py", ["src/api"]))
        self.assertFalse(path_matches("src/apiary/a.py", ["src/api"]))
        self.assertFalse(path_matches("src/web/a.py", ["src/api/**", "docs/**"]))
        self.assertFalse(path_matches("a.py", []))


class LintTest(RepoTestCase):
    def lint_skill(self, text, extra=None):
        write(self.repo, ".agents/skills/api/SKILL.md", text)
        for name, body in (extra or {}).items():
            write(self.repo, ".agents/skills/api/" + name, body)
        return lint_instruction(join(self.repo, ".agents/skills/api"))

    def test_valid_skill_and_rule_pass(self):
        self.assertEqual(self.lint_skill(VALID_SKILL), [])
        rule = write(self.repo, ".agents/rules/api.md", VALID_RULE)
        self.assertEqual(lint_instruction(rule), [])

    def test_missing_frontmatter(self):
        self.assertTrue(self.lint_skill("# API\n"))

    def test_empty_description(self):
        self.assertTrue(self.lint_skill("---\nname: api\ndescription:\n---\n"))

    def test_description_too_long(self):
        self.assertTrue(self.lint_skill("---\nname: api\ndescription: " + "x" * 1025 + "\n---\n"))
        self.assertEqual(self.lint_skill("---\nname: api\ndescription: " + "x" * 1024 + "\n---\n"), [])

    def test_too_many_lines(self):
        self.assertTrue(self.lint_skill(VALID_SKILL + "line\n" * 500))

    def test_todo_and_draft_markers_in_skill_and_references(self):
        problems = self.lint_skill(VALID_SKILL + f"## Steps\n{TODO_MARKER}\n")
        self.assertTrue(any(TODO_MARKER in p for p in problems))
        self.assertFalse(is_draft(join(self.repo, ".agents/skills/api")))

        problems = self.lint_skill(VALID_SKILL + f"## Steps\n{DRAFT_MARKER}\n")
        self.assertTrue(any(DRAFT_MARKER in p for p in problems))
        self.assertTrue(is_draft(join(self.repo, ".agents/skills/api")))

        problems = self.lint_skill(VALID_SKILL, {"detail.md": DRAFT_MARKER})
        self.assertTrue(any("detail.md" in p and DRAFT_MARKER in p for p in problems))
        self.assertTrue(is_draft(join(self.repo, ".agents/skills/api")))

    def test_scoped_rule_requires_covers(self):
        rule = write(self.repo, ".agents/rules/api.md", "---\nname: api\ndescription: Rules.\n---\n# Body\n")
        problems = lint_instruction(rule)
        self.assertTrue(any("covers" in p for p in problems))

    def test_scoped_rule_draft_marker_detected(self):
        rule = write(self.repo, ".agents/rules/api.md", VALID_RULE + f"\n{DRAFT_MARKER}\n")
        self.assertTrue(is_draft(rule))
        self.assertTrue(any(DRAFT_MARKER in p for p in lint_instruction(rule)))

    def test_frontmatter_variants_pass(self):
        self.assertEqual(self.lint_skill(VALID_SKILL.replace("\n", "\r\n")), [])
        self.assertEqual(self.lint_skill("\ufeff" + VALID_SKILL), [])
        self.assertEqual(
            self.lint_skill('---\nname: api\ndescription: "Use when changing the API."\n---\n'), []
        )
        self.assertEqual(
            self.lint_skill("---\nname: api\ndescription: >\n  Use when changing\n  the API.\n---\n"), []
        )


if __name__ == "__main__":
    unittest.main()
