import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import PLUGIN_ROOT, VALID_RULE, VALID_SKILL, RepoTestCase, join, write

SCRIPT = join(PLUGIN_ROOT, "hooks", "agy_hook.py")


class AgyHookTest(RepoTestCase):
    def setUp(self):
        super().setUp()
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, True)
        write(self.repo, ".agents/skills/api/SKILL.md", VALID_SKILL)

    def run_raw(self, stdin, **extra_env):
        env = dict(os.environ, PLUGIN_DATA=self.data, **extra_env)
        result = subprocess.run(
            [sys.executable, SCRIPT], input=stdin, capture_output=True, text=True, env=env
        )
        return result.returncode, result.stdout, result.stderr

    def send(self, event):
        payload = {
            "conversationId": "conv-1",
            "cwd": self.repo,
            "workspacePaths": [self.repo],
        }
        payload.update(event)
        code, out, err = self.run_raw(json.dumps(payload))
        self.assertEqual(code, 0, err)
        parsed = json.loads(out) if out.strip() else {}
        return parsed

    def edit(self, path, tool="replace_file_content"):
        return self.send(
            {
                "hookEventName": "PreToolUse",
                "toolCall": {"id": "tc-1", "name": tool, "args": {"TargetFile": path}},
            }
        )

    def lookup_skill(self, name):
        return self.send(
            {
                "hookEventName": "PostToolUse",
                "toolCall": {"id": "tc-s", "name": "lookup_skill", "args": {"skill_name": name}},
            }
        )

    def lookup_skills(self, names):
        return self.send(
            {
                "hookEventName": "PostToolUse",
                "toolCall": {"id": "tc-ss", "name": "lookup_skills", "args": {"skill_names": names}},
            }
        )

    def view_file(self, path):
        return self.send(
            {
                "hookEventName": "PostToolUse",
                "toolCall": {"id": "tc-v", "name": "view_file", "args": {"AbsolutePath": path}},
            }
        )

    def pre_cmd(self, command, tool_id="tc-cmd", cwd=None):
        args = {"CommandLine": command}
        if cwd is not None:
            args["Cwd"] = cwd
        return self.send(
            {
                "hookEventName": "PreToolUse",
                "toolCall": {"id": tool_id, "name": "run_command", "args": args},
            }
        )

    def post_cmd(self, tool_id="tc-cmd", error=None):
        event = {
            "hookEventName": "PostToolUse",
            "toolCall": {"id": tool_id, "name": "run_command", "args": {"CommandLine": "x"}},
        }
        if error:
            event["error"] = error
        return self.send(event)

    def pre_invocation(self, num=1):
        return self.send({"hookEventName": "PreInvocation", "invocationNum": num, "initialNumSteps": 2})

    def stop(self, continuation_active=False, reason="NO_TOOL_CALL"):
        return self.send(
            {
                "hookEventName": "Stop",
                "continuationActive": continuation_active,
                "terminationReason": reason,
            }
        )

    def test_session_start_injects_system_message_and_creates_agents_skills(self):
        repo = self.make_repo()
        out = self.send({"hookEventName": "SessionStart", "cwd": repo, "workspacePaths": [repo]})
        self.assertTrue(os.path.isdir(join(repo, ".agents/skills")))
        steps = out["injectSteps"]
        self.assertEqual(len(steps), 1)
        msg = steps[0]["systemMessage"]["systemMessage"]
        self.assertIn("Instruction-Driven Development is active", msg)

    def test_session_start_outside_git_is_empty(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.send({"hookEventName": "SessionStart", "cwd": d, "workspacePaths": [d]})
            self.assertEqual(out, {})
            self.assertEqual(os.listdir(d), [])

    def test_edit_denied_without_instruction_using_protojson(self):
        out = self.edit(join(self.repo, "src/a.py"))
        self.assertEqual(out["decision"], "deny")
        self.assertIn("no approved project instruction is in use", out["reason"])
        self.assertEqual(sorted(out.keys()), ["decision", "reason"])

    def test_write_to_file_and_multi_replace_are_gated(self):
        for tool in ("write_to_file", "replace_file_content", "multi_replace_file_content"):
            out = self.edit(join(self.repo, "src/a.py"), tool=tool)
            self.assertEqual(out["decision"], "deny", tool)

    def test_instruction_files_always_editable(self):
        for rel in (".agents/skills/new/SKILL.md", ".agents/rules/api.md", "AGENTS.md", "GEMINI.md"):
            self.assertEqual(self.edit(join(self.repo, rel)), {}, rel)

    def test_lookup_skill_and_lookup_skills_unlock(self):
        self.assertEqual(self.lookup_skill("api"), {})
        self.assertEqual(self.edit(join(self.repo, "src/a.py")), {})

        repo2 = self.make_repo()
        write(repo2, ".agents/skills/ui/SKILL.md", VALID_SKILL.replace("api", "ui"))
        self.send(
            {
                "hookEventName": "PostToolUse",
                "cwd": repo2,
                "toolCall": {"id": "tc-2", "name": "lookup_skills", "args": {"skill_names": ["ui"]}},
            }
        )
        out = self.send(
            {
                "hookEventName": "PreToolUse",
                "cwd": repo2,
                "toolCall": {
                    "id": "tc-3",
                    "name": "write_to_file",
                    "args": {"TargetFile": join(repo2, "src/ui.ts")},
                },
            }
        )
        self.assertEqual(out, {})

    def test_draft_instruction_denies_edit_until_approved(self):
        write(self.repo, ".agents/skills/api/SKILL.md", VALID_SKILL + "\nIDD-DRAFT\n")
        self.lookup_skill("api")
        out = self.edit(join(self.repo, "src/a.py"))
        self.assertEqual(out["decision"], "deny")
        self.assertIn("IDD-DRAFT", out["reason"])
        write(self.repo, ".agents/skills/api/SKILL.md", VALID_SKILL)
        self.assertEqual(self.edit(join(self.repo, "src/a.py")), {})

    def test_view_file_on_scoped_rule_unlocks_covered_files(self):
        rule = write(self.repo, ".agents/rules/api.md", VALID_RULE)
        self.assertEqual(self.view_file(rule), {})
        self.assertEqual(self.edit(join(self.repo, "src/api/handler.py")), {})
        out = self.edit(join(self.repo, "src/web/page.py"))
        self.assertEqual(out["decision"], "deny")
        self.assertIn("not covered", out["reason"])

    def test_shell_change_queues_one_time_pre_invocation_notice_and_blocks_commit_and_stop(self):
        self.assertEqual(self.pre_cmd("generate-code"), {})
        write(self.repo, "src/gen.py", "generated\n")
        # PostToolUse stays silent (does not overwrite tool output)
        self.assertEqual(self.post_cmd(), {})
        # PreInvocation injects notice exactly once
        notice = self.pre_invocation()
        msg = notice["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("src/gen.py", msg)
        self.assertEqual(self.pre_invocation(2), {})
        # Commit blocked
        commit = self.pre_cmd("git commit -m x", tool_id="tc-c")
        self.assertEqual(commit["decision"], "deny")
        self.assertIn("src/gen.py", commit["reason"])
        # Stop continues to force governance
        stop = self.stop()
        self.assertEqual(stop["decision"], "continue")
        self.assertIn("src/gen.py", stop["reason"])
        # Once approved skill is activated, commit allowed and stop asks for review
        self.lookup_skill("api")
        self.assertEqual(self.pre_cmd("git commit -m x", tool_id="tc-c2"), {})
        review = self.stop()
        self.assertEqual(review["decision"], "continue")
        self.assertIn("api", review["reason"])
        self.assertEqual(self.stop(), {})

    def test_stop_respects_continuation_active_and_non_normal_termination(self):
        self.lookup_skill("api")
        self.edit(join(self.repo, "src/a.py"))
        self.assertEqual(self.stop(continuation_active=True), {})
        self.assertEqual(self.stop(reason="USER_CANCELED"), {})
        self.assertEqual(self.stop(reason="ERROR"), {})
        # Normal completion still triggers review
        self.assertEqual(self.stop(reason="NO_TOOL_CALL")["decision"], "continue")

    def test_commit_denied_while_markers_remain(self):
        write(self.repo, ".agents/skills/api/SKILL.md", VALID_SKILL + "IDD-TODO\n")
        out = self.pre_cmd("git commit -m x")
        self.assertEqual(out["decision"], "deny")
        self.assertIn("IDD-TODO", out["reason"])

    def test_pre_tool_use_error_returns_deny_json_with_exit_zero(self):
        code, out, _ = self.run_raw(json.dumps({"hookEventName": "PreToolUse", "toolCall": {"name": "write_to_file"}}))
        self.assertEqual(code, 0)
        parsed = json.loads(out)
        self.assertEqual(parsed["decision"], "deny")
        self.assertIn("the hook failed", parsed["reason"])

    def test_root_hooks_json_matches_agy_schema(self):
        with open(join(PLUGIN_ROOT, "hooks.json"), encoding="utf-8") as f:
            root_cfg = json.load(f)
        self.assertIn("instruction-driven-development", root_cfg)
        cfg = root_cfg["instruction-driven-development"]
        self.assertEqual(sorted(cfg), ["PostToolUse", "PreInvocation", "PreToolUse", "SessionStart", "Stop"])
        # Flat lists for SessionStart, PreInvocation, Stop
        for flat_event in ("SessionStart", "PreInvocation", "Stop"):
            self.assertIsInstance(cfg[flat_event], list)
            self.assertIn("command", cfg[flat_event][0])
            self.assertNotIn("hooks", cfg[flat_event][0])
        # Grouped matcher lists for PreToolUse, PostToolUse
        for grouped_event in ("PreToolUse", "PostToolUse"):
            self.assertIn("matcher", cfg[grouped_event][0])
            self.assertIn("hooks", cfg[grouped_event][0])


if __name__ == "__main__":
    unittest.main()
