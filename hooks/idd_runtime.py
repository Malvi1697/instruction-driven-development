"""Shared runtime orchestration and messages for IDD hook adapters.

Both hooks/claude_hook.py and hooks/agy_hook.py delegate to this module so
every gate behaves identically across harnesses while each adapter handles
its own JSON contract and exit semantics.
"""
import os
import tempfile

import idd_core as core

SESSION_CONTEXT = (
    "Instruction-Driven Development is active in this repository. Do not change project files "
    "or improvise steps unless an approved project instruction (a skill under .agents/skills/ or "
    ".claude/skills/, or a scoped rule/instruction under .agents/rules/, .agents/instructions/, "
    ".claude/rules/, or .claude/instructions/) covering this work is in use in this session. "
    "Before any change, follow instruction-first: find the project instruction, or stop and "
    "propose a draft (marked IDD-DRAFT) when you have enough facts, or present an empty canvas "
    "to fill in with the user for approval."
)
COMPACT_CONTEXT = (
    "Instructions in use before compaction: {names}. Load or invoke them again before continuing."
)
DENY_NO_INSTRUCTION = (
    "Instruction-Driven Development: no approved project instruction is in use for {root}. "
    "Stop before changing files. Either invoke/read the project instruction for this kind of "
    "work, or follow instruction-first: if you have enough verified facts, propose a draft "
    "instruction (marked IDD-DRAFT) for user approval; otherwise offer an empty canvas and fill "
    "it in with the user. Instruction files (.agents/skills/, .agents/rules/, "
    ".agents/instructions/, .claude/skills/, .claude/rules/, AGENTS.md, CLAUDE.md, GEMINI.md) "
    "can be edited at any time."
)
DENY_DRAFT = (
    "Instruction-Driven Development: instruction(s) {names} still contain IDD-DRAFT and have not "
    "been approved yet. Present the draft or canvas to the user and get approval (remove "
    "IDD-DRAFT) before changing {path}."
)
DENY_NOT_COVERED = (
    "Instruction-Driven Development: {path} is not covered by the approved instructions in use "
    "({names}); each of them declares the files it covers. Load or invoke the project "
    "instruction for this kind of work, or stop and propose a draft/canvas for user approval."
)
DENY_COMMIT = (
    "Instruction-Driven Development: commit and push are blocked until these instructions are "
    "approved and complete:\n{problems}"
)
DENY_COMMIT_UNGOVERNED = (
    "Instruction-Driven Development: commit and push are blocked because files were changed with "
    "no approved project instruction covering them: {paths}. Activate an approved instruction "
    "covering this work first."
)
SHELL_CHANGE = (
    "Instruction-Driven Development: a shell command changed files with no approved project "
    "instruction covering them: {paths}. Activate the approved project instruction for this work "
    "(or stop and draft/canvas one for user approval), then check these changes against it. "
    "Commit, push and finishing the turn stay blocked until then."
)
STOP_UNGOVERNED = (
    "Instruction-Driven Development: files were changed with no approved project instruction "
    "covering them: {paths}. Before finishing, activate the approved project instruction for "
    "this work (or propose a draft/canvas for approval) and check these changes against it, or "
    "undo them."
)
REVIEW = (
    "Instruction-Driven Development: files were changed in this turn. Review each instruction "
    "you used ({names}): add what this work taught in the right place (skill, rule, project "
    "instructions, hook or script), or state that its content was enough. Remaining markers "
    "(IDD-DRAFT / IDD-TODO): {markers}. Instructions with markers cannot be committed."
)
DENY_CRASH = (
    "Instruction-Driven Development: the hook failed ({error}), so the change is blocked. "
    "Fix or disable the plugin."
)


class Deny(Exception):
    """Raised by a gate to block a tool call with a clear message for the agent."""


class Session:
    def __init__(self, data_dir, session_id):
        self.data_dir = data_dir or os.path.join(tempfile.gettempdir(), "instruction-driven-development")
        self.session_id = session_id or "unknown"
        self.state = core.load_state(self.data_dir, self.session_id)

    def save(self):
        core.save_state(self.data_dir, self.session_id, self.state)

    def mark_edit(self):
        if not self.state["edits_since_review"]:
            self.state["edits_since_review"] = True
            self.save()


def listed(paths, limit=10):
    shown = ", ".join(paths[:limit])
    return shown if len(paths) <= limit else "%s and %d more" % (shown, len(paths) - limit)


def instruction_names(state, root=None):
    names = []
    for item in state["instructions"]:
        if (root is None or item["root"] == root) and item["id"] not in names:
            names.append(item["id"])
    return names


def refresh_pending(session):
    """Drop files no longer changed (undone or committed by hand) from ungoverned lists."""
    state, dirty = session.state, False
    for map_key in ("ungoverned", "pending_notices"):
        for root in list(state[map_key]):
            try:
                current = core.snapshot(root)
            except RuntimeError:
                continue  # cannot tell: keep them pending
            still = [p for p in state[map_key][root] if p in current]
            if len(still) != len(state[map_key][root]):
                dirty = True
                if still:
                    state[map_key][root] = still
                else:
                    del state[map_key][root]
    if dirty:
        session.save()


def _reconcile_ungoverned(state, root, cwd):
    pending = state["ungoverned"].get(root, [])
    still = [p for p in pending if not core.covered(state, root, p, cwd)]
    if len(still) < len(pending):
        state["edits_since_review"] = True
    if still:
        state["ungoverned"][root] = still
    else:
        state["ungoverned"].pop(root, None)
    notices = state["pending_notices"].get(root, [])
    still_notices = [p for p in notices if not core.covered(state, root, p, cwd)]
    if still_notices:
        state["pending_notices"][root] = still_notices
    else:
        state["pending_notices"].pop(root, None)


def record_skill(session, cwd, name):
    root = core.project_root(cwd)
    if root is None or not isinstance(name, str):
        return
    skill_dir = core.find_skill(root, name, cwd)
    if not skill_dir:
        return
    core.add_instruction(session.state, root, "skill", os.path.basename(skill_dir))
    _reconcile_ungoverned(session.state, root, cwd)
    session.save()


def record_read(session, cwd, path):
    if not isinstance(path, str) or not path:
        return
    full = os.path.join(cwd, path)
    root = core.project_root(full)
    if root is None:
        return
    scoped = core.find_scoped_instruction(root, full, cwd)
    if not scoped:
        return
    rel_id = core.instruction_label(scoped, root)
    core.add_instruction(session.state, root, "rule", rel_id)
    _reconcile_ungoverned(session.state, root, cwd)
    session.save()


def gate_file_write(session, cwd, path):
    if not isinstance(path, str) or not path:
        raise ValueError("missing target file path")
    full = os.path.join(cwd, path)
    root = core.project_root(full)
    if root is None or core.is_instruction_file(full, root):
        return
    relpath = os.path.relpath(os.path.realpath(full), root).replace(os.sep, "/")
    status, names = core.coverage_status(session.state, root, relpath, cwd)
    if status == "covered":
        session.mark_edit()
        return
    if status == "draft":
        raise Deny(DENY_DRAFT.format(names=", ".join(names), path=relpath))
    if status == "not_covered":
        raise Deny(DENY_NOT_COVERED.format(path=relpath, names=", ".join(names)))
    raise Deny(DENY_NO_INSTRUCTION.format(root=root))


def before_shell(session, cwd, command, tool_use_id):
    """Gate commit/push and capture pre-command repository snapshot."""
    if not isinstance(command, str):
        raise ValueError("missing shell command")
    publishes = core.is_commit_or_push(command)
    try:
        root = core.project_root(cwd)
    except RuntimeError:
        if publishes:
            raise  # fail closed: commit must not slip through a broken git
        return
    if root is None:
        return
    if publishes:
        problems = [
            "- %s: %s" % (core.instruction_label(target, root), problem)
            for target in core.list_instructions(root, cwd)
            for problem in core.lint_instruction(target)
        ]
        if problems:
            raise Deny(DENY_COMMIT.format(problems="\n".join(problems)))
        refresh_pending(session)
        pending = session.state["ungoverned"].get(root)
        if pending:
            raise Deny(DENY_COMMIT_UNGOVERNED.format(paths=listed(pending)))
    if tool_use_id:
        try:
            core.save_snapshot(
                session.data_dir,
                session.session_id,
                tool_use_id,
                {"root": root, "files": core.snapshot(root)},
            )
        except Exception:  # noqa: BLE001 - snapshot problem must never refuse a command
            pass


def after_shell(session, cwd, tool_use_id, queue_notice=False):
    """Compare repository snapshot after a shell command; return newly uncovered paths."""
    if not tool_use_id:
        return []
    saved = core.take_snapshot(session.data_dir, session.session_id, tool_use_id)
    if not saved or not isinstance(saved.get("root"), str) or not isinstance(saved.get("files"), dict):
        return []
    root, state = saved["root"], session.state
    changed = core.changed_paths(saved["files"], core.snapshot(root))
    if not changed:
        return []
    uncovered = [p for p in changed if not core.covered(state, root, p, cwd)]
    if len(uncovered) < len(changed):
        state["edits_since_review"] = True
    if uncovered:
        pending = state["ungoverned"].setdefault(root, [])
        pending.extend(p for p in uncovered if p not in pending)
        if queue_notice:
            notices = state["pending_notices"].setdefault(root, [])
            notices.extend(p for p in uncovered if p not in notices)
    session.save()
    return uncovered


def pop_pending_notices(session):
    """Consume queued shell-change notices once (for AGY PreInvocation)."""
    refresh_pending(session)
    state = session.state
    if not state["pending_notices"]:
        return None
    paths = [p for items in state["pending_notices"].values() for p in items]
    state["pending_notices"] = {}
    session.save()
    if not paths:
        return None
    return SHELL_CHANGE.format(paths=listed(paths))


def evaluate_stop(session, cwd):
    """Return a block/continue reason when work is ungoverned or needs review, else None."""
    refresh_pending(session)
    state = session.state
    pending = [p for paths in state["ungoverned"].values() for p in paths]
    if pending:
        return STOP_UNGOVERNED.format(paths=listed(pending))
    if not state["edits_since_review"]:
        return None
    state["edits_since_review"] = False
    session.save()
    with_markers = []
    for entry in state["instructions"]:
        target = core.resolve_instruction(entry["root"], entry, cwd)
        if not target or entry["id"] in with_markers:
            continue
        if core.is_draft(target) or core.has_todo(target):
            with_markers.append(entry["id"])
    return REVIEW.format(
        names=", ".join(instruction_names(state)),
        markers=", ".join(with_markers) or "none",
    )
