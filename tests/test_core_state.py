import os
import shutil
import tempfile
import unittest

from helpers import VALID_RULE, VALID_SKILL, RepoTestCase, join, write
from idd_core import (
    DRAFT_MARKER,
    add_instruction,
    cleanup_old,
    coverage_status,
    load_state,
    save_snapshot,
    save_state,
    take_snapshot,
    unlocked,
)

EMPTY = {
    "instructions": [],
    "edits_since_review": False,
    "ungoverned": {},
    "pending_notices": {},
}


class StateTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)

    def test_missing_is_empty(self):
        self.assertEqual(load_state(self.dir, "s1"), EMPTY)

    def test_round_trip(self):
        st = load_state(self.dir, "s1")
        add_instruction(st, "/r", "skill", "api")
        add_instruction(st, "/r", "skill", "api")
        add_instruction(st, "/r", "rule", ".agents/rules/api.md")
        st["edits_since_review"] = True
        save_state(self.dir, "s1", st)
        self.assertEqual(
            load_state(self.dir, "s1"),
            {
                "instructions": [
                    {"root": "/r", "kind": "skill", "id": "api"},
                    {"root": "/r", "kind": "rule", "id": ".agents/rules/api.md"},
                ],
                "edits_since_review": True,
                "ungoverned": {},
                "pending_notices": {},
            },
        )

    def test_ungoverned_and_notices_round_trip_and_validation(self):
        st = load_state(self.dir, "s1")
        st["ungoverned"] = {"/r": ["a.py", "b.py"]}
        st["pending_notices"] = {"/r": ["a.py"]}
        save_state(self.dir, "s1", st)
        loaded = load_state(self.dir, "s1")
        self.assertEqual(loaded["ungoverned"], {"/r": ["a.py", "b.py"]})
        self.assertEqual(loaded["pending_notices"], {"/r": ["a.py"]})
        with open(join(self.dir, "sessions", "s1.json"), "w", encoding="utf-8") as f:
            f.write('{"instructions": [], "ungoverned": {"/r": "oops", "/q": ["ok", 5]}}')
        self.assertEqual(load_state(self.dir, "s1")["ungoverned"], {"/q": ["ok"]})

    def test_snapshot_is_stored_once_per_tool_call(self):
        save_snapshot(self.dir, "s1", "toolu_1", {"root": "/r", "files": {"a": [1, 2]}})
        self.assertEqual(take_snapshot(self.dir, "s1", "toolu_1"), {"root": "/r", "files": {"a": [1, 2]}})
        self.assertIsNone(take_snapshot(self.dir, "s1", "toolu_1"))
        self.assertIsNone(take_snapshot(self.dir, "s1", "../../evil"))

    def test_old_files_are_cleaned_up(self):
        save_state(self.dir, "old", dict(EMPTY))
        save_state(self.dir, "new", dict(EMPTY))
        old = join(self.dir, "sessions", "old.json")
        os.utime(old, (0, 0))
        cleanup_old(self.dir)
        self.assertEqual(os.listdir(join(self.dir, "sessions")), ["new.json"])
        cleanup_old(join(self.dir, "missing"))

    def test_corrupt_and_empty_files_are_empty_state(self):
        os.makedirs(join(self.dir, "sessions"))
        for content in ("", "{not json", "[]", '{"instructions": 5}'):
            with open(join(self.dir, "sessions", "s1.json"), "w", encoding="utf-8") as f:
                f.write(content)
            self.assertEqual(load_state(self.dir, "s1"), EMPTY, content)

    def test_session_id_cannot_escape_directory(self):
        save_state(self.dir, "../../evil", dict(EMPTY))
        self.assertEqual(os.listdir(self.dir), ["sessions"])
        self.assertEqual(len(os.listdir(join(self.dir, "sessions"))), 1)

    def test_no_temp_files_left(self):
        save_state(self.dir, "s1", dict(EMPTY))
        self.assertEqual(os.listdir(join(self.dir, "sessions")), ["s1.json"])

    def test_unlocked_is_per_root(self):
        st = load_state(self.dir, "s1")
        add_instruction(st, "/a", "skill", "api")
        self.assertTrue(unlocked(st, "/a"))
        self.assertFalse(unlocked(st, "/b"))


class CoverageStatusTest(RepoTestCase):
    def test_draft_instruction_does_not_unlock(self):
        write(self.repo, ".agents/skills/api/SKILL.md", VALID_SKILL + f"\n{DRAFT_MARKER}\n")
        st = {"instructions": [{"root": self.repo, "kind": "skill", "id": "api"}]}
        status, names = coverage_status(st, self.repo, "src/a.py")
        self.assertEqual(status, "draft")
        self.assertEqual(names, ["api"])

    def test_approved_scoped_rule_unlocks_only_its_paths(self):
        write(self.repo, ".agents/rules/api.md", VALID_RULE)
        st = {"instructions": [{"root": self.repo, "kind": "rule", "id": ".agents/rules/api.md"}]}
        self.assertEqual(coverage_status(st, self.repo, "src/api/v1.py")[0], "covered")
        status, names = coverage_status(st, self.repo, "src/web/app.py")
        self.assertEqual(status, "not_covered")
        self.assertEqual(names, [".agents/rules/api.md"])

    def test_scoped_rule_without_covers_never_unlocks(self):
        write(self.repo, ".agents/rules/bad.md", "---\nname: bad\ndescription: Missing covers.\n---\n")
        st = {"instructions": [{"root": self.repo, "kind": "rule", "id": ".agents/rules/bad.md"}]}
        status, _ = coverage_status(st, self.repo, "src/a.py")
        self.assertEqual(status, "none")


if __name__ == "__main__":
    unittest.main()
