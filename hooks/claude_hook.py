#!/usr/bin/env python3
"""Claude Code hook adapter for Instruction-Driven Development (IDD).

Reads one hook event as snake_case JSON on stdin and dispatches on
hook_event_name. Exit 2 with a reason on stderr denies a PreToolUse call.
Exit 0 with JSON on stdout carries a Stop/PostToolUse block or SessionStart
context. Exit 0 with no output means no decision.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import idd_core as core  # noqa: E402
import idd_runtime as rt  # noqa: E402

FILE_TOOLS = {"Edit": "file_path", "Write": "file_path", "NotebookEdit": "notebook_path"}


def _session(event):
    return rt.Session(os.environ.get("CLAUDE_PLUGIN_DATA"), event.get("session_id"))


def session_start(event):
    root = core.project_root(event["cwd"])
    if root is None:
        return None
    session = _session(event)
    core.cleanup_old(session.data_dir)
    output = {"hookEventName": "SessionStart", "additionalContext": rt.SESSION_CONTEXT}
    skills_dir = os.path.join(root, ".claude", "skills")
    if not os.path.isdir(skills_dir):
        os.makedirs(skills_dir, exist_ok=True)
        output["reloadSkills"] = True
    if event.get("source") == "compact":
        names = rt.instruction_names(session.state, root)
        if names:
            output["additionalContext"] += "\n" + rt.COMPACT_CONTEXT.format(names=", ".join(names))
    return {"hookSpecificOutput": output}


def dispatch(event):
    name = event.get("hook_event_name")
    tool = event.get("tool_name")
    if name == "SessionStart":
        return session_start(event)
    if name == "PostToolUse" and tool == "Skill":
        rt.record_skill(_session(event), event["cwd"], event["tool_input"].get("skill"))
        return None
    if name == "PostToolUse" and tool == "Read":
        rt.record_read(_session(event), event["cwd"], event["tool_input"].get("file_path"))
        return None
    if name == "UserPromptExpansion":
        rt.record_skill(_session(event), event["cwd"], event.get("command_name"))
        return None
    if name == "PreToolUse" and tool in FILE_TOOLS:
        rt.gate_file_write(_session(event), event["cwd"], event["tool_input"][FILE_TOOLS[tool]])
        return None
    if name == "PreToolUse" and tool == "Bash":
        rt.before_shell(
            _session(event),
            event["cwd"],
            event["tool_input"]["command"],
            event.get("tool_use_id"),
        )
        return None
    if name in ("PostToolUse", "PostToolUseFailure") and tool == "Bash":
        uncovered = rt.after_shell(_session(event), event.get("cwd"), event.get("tool_use_id"))
        if not uncovered:
            return None
        reason = rt.SHELL_CHANGE.format(paths=rt.listed(uncovered))
        if name == "PostToolUseFailure":
            return {"hookSpecificOutput": {"hookEventName": "PostToolUseFailure", "additionalContext": reason}}
        return {"decision": "block", "reason": reason}
    if name == "Stop":
        if event.get("stop_hook_active"):
            return None
        reason = rt.evaluate_stop(_session(event), event.get("cwd"))
        return {"decision": "block", "reason": reason} if reason else None
    return None


def main():
    is_gate = True  # until the event says otherwise, fail closed
    try:
        event = json.loads(sys.stdin.read())
        is_gate = event.get("hook_event_name") == "PreToolUse"
        output = dispatch(event)
    except rt.Deny as denial:
        print(str(denial), file=sys.stderr)
        return 2
    except Exception as error:  # noqa: BLE001 - any failure must fail closed on a gate
        if is_gate:
            print(rt.DENY_CRASH.format(error="%s: %s" % (type(error).__name__, error)), file=sys.stderr)
            return 2
        return 0
    if output is not None:
        print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
