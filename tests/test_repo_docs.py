import json
import os
import re
import subprocess
import unittest

from helpers import PLUGIN_ROOT, join, read
from idd_core import lint_instruction, list_instructions


class RepoDocsTest(unittest.TestCase):
    def test_contributor_files_and_dual_plugin_manifests_exist(self):
        for name in (
            "AGENTS.md",
            "CLAUDE.md",
            "CONTRIBUTING.md",
            "CODE_OF_CONDUCT.md",
            "SECURITY.md",
            "CHANGELOG.md",
            "plugin.json",
            "hooks.json",
            "rules/AGENTS.md",
            ".claude-plugin/plugin.json",
            ".claude-plugin/marketplace.json",
            "hooks/hooks.json",
            ".github/PULL_REQUEST_TEMPLATE.md",
            ".github/ISSUE_TEMPLATE/bug_report.md",
            ".github/ISSUE_TEMPLATE/feature_request.md",
            ".github/ISSUE_TEMPLATE/config.yml",
        ):
            self.assertTrue(os.path.isfile(join(PLUGIN_ROOT, name)), name)

    def test_plugin_manifests_are_valid_json_and_aligned(self):
        agy_manifest = json.loads(read(join(PLUGIN_ROOT, "plugin.json")))
        claude_manifest = json.loads(read(join(PLUGIN_ROOT, ".claude-plugin/plugin.json")))
        marketplace = json.loads(read(join(PLUGIN_ROOT, ".claude-plugin/marketplace.json")))
        self.assertEqual(agy_manifest["name"], "instruction-driven-development")
        self.assertEqual(claude_manifest["name"], "instruction-driven-development")
        self.assertEqual(marketplace["name"], "instruction-driven-development")
        self.assertEqual(marketplace["plugins"][0]["name"], "instruction-driven-development")

    def test_claude_md_imports_agents_md(self):
        self.assertEqual(read(join(PLUGIN_ROOT, "CLAUDE.md")).strip(), "@AGENTS.md")

    def test_claude_skills_symlink_points_to_agents_skills(self):
        link = join(PLUGIN_ROOT, ".claude", "skills")
        self.assertTrue(os.path.islink(link))
        self.assertEqual(os.path.realpath(link), os.path.realpath(join(PLUGIN_ROOT, ".agents", "skills")))

    def test_agents_md_sections(self):
        text = read(join(PLUGIN_ROOT, "AGENTS.md"))
        for heading in (
            "What this project is",
            "If you are an AI agent",
            "How work is done here",
            "Commands",
            "Rules that do not bend",
            "What will not be accepted",
            "Pull requests",
        ):
            self.assertIn("## " + heading, text)
        self.assertIn("python3 -m unittest discover -s tests -v", text)

    def test_project_instructions_are_complete_and_deduplicated(self):
        found = list_instructions(PLUGIN_ROOT)
        names = [os.path.basename(d) for d in found]
        self.assertEqual(names, ["changing-hooks", "changing-plugin-docs"])
        for target in found:
            self.assertEqual(lint_instruction(target), [], target)

    def test_no_personal_or_internal_information(self):
        out = subprocess.run(
            ["git", "ls-files", "-co", "--exclude-standard"],
            cwd=PLUGIN_ROOT,
            capture_output=True,
            text=True,
        ).stdout.split()
        pattern = re.compile(r"/Users/|/Volumes/|[\w.+-]+@[\w-]+\.[\w.]+")
        for rel in out:
            if rel.startswith("tests/"):
                continue
            path = join(PLUGIN_ROOT, rel)
            if not os.path.isfile(path) or os.path.islink(path):
                continue
            text = read(path)
            self.assertIsNone(pattern.search(text), rel)


if __name__ == "__main__":
    unittest.main()
