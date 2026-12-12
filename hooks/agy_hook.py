#!/usr/bin/env python3
"""Antigravity (AGY) hook adapter for Instruction-Driven Development (IDD).

Reads one hook event as camelCase protojson on stdin and outputs strict
protojson on stdout with exit code 0:
- PreToolUse deny: {"decision": "deny", "reason": "..."}
- SessionStart / PreInvocation injection: {"injectSteps": [{"systemMessage": {"systemMessage": "..."}}]}
- Stop continuation: {"decision": "continue", "reason": "..."}
- No-op / allow: {}
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import idd_core as core  # noqa: E402
import idd_runtime as rt  # noqa: E402

FILE_TOOLS = frozenset(("replace_file_content", "multi_replace_file_content", "write_to_file"))


def _session(event):
    return rt.Session(os.environ.get("PLUGIN_DATA"), event.get("conversationId"))


def _cwd(event):
    cwd = event.get("cwd")
    if isinstance(cwd, str) and cwd:
        return cwd
    paths = event.get("workspacePaths")
    if isinstance(paths, list) and paths and isinstance(paths[0], str):
        return paths[0]
    raise ValueError("missing cwd")


def _file_arg(args):
    for key in ("TargetFile", "AbsolutePath", "file_path", "path"):
        value = args.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _cmd_arg(args):
    for key in ("CommandLine", "command"):
        value = args.get(key)
        if isinstance(value, str):
            return value
    return None


def _inject_system_message(text):
    return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}


def session_start(event):
    root = core.project_root(_cwd(event))
    if root is None:
        return {}
    session = _session(event)
    core.cleanup_old(session.data_dir)
    skills_dir = os.path.join(root, ".agents", "skills")
    if not os.path.isdir(skills_dir):
        os.makedirs(skills_dir, exist_ok=True)
    return _inject_system_message(rt.SESSION_CONTEXT)


def dispatch(event):
    name = event.get("hookEventName")
    if name == "SessionStart":
        return session_start(event)
    if name == "PreInvocation":
        notice = rt.pop_pending_notices(_session(event))
        return _inject_system_message(notice) if notice else {}

    tool_call = event.get("toolCall") if isinstance(event.get("toolCall"), dict) else {}
    tool = tool_call.get("name")
    args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else {}
    tool_id = tool_call.get("id")

    if name == "PreToolUse" and tool in FILE_TOOLS:
        rt.gate_file_write(_session(event), _cwd(event), _file_arg(args))
        return {}
    if name == "PreToolUse" and tool == "run_command":
        cmd_cwd = args.get("Cwd") if isinstance(args.get("Cwd"), str) and args.get("Cwd") else _cwd(event)
        rt.before_shell(_session(event), cmd_cwd, _cmd_arg(args), tool_id)
        return {}
    if name == "PostToolUse" and tool == "lookup_skill":
        rt.record_skill(_session(event), _cwd(event), args.get("skill_name"))
        return {}
    if name == "PostToolUse" and tool == "lookup_skills":
        names = args.get("skill_names")
        if isinstance(names, list):
            session = _session(event)
            cwd = _cwd(event)
            for skill_name in names:
                rt.record_skill(session, cwd, skill_name)
        return {}
    if name == "PostToolUse" and tool == "view_file":
        rt.record_read(_session(event), _cwd(event), _file_arg(args))
        return {}
    if name == "PostToolUse" and tool == "run_command":
        cmd_cwd = args.get("Cwd") if isinstance(args.get("Cwd"), str) and args.get("Cwd") else _cwd(event)
        rt.after_shell(_session(event), cmd_cwd, tool_id, queue_notice=True)
        return {}
    if name == "Stop":
        if event.get("continuationActive"):
            return {}
        reason_code = event.get("terminationReason")
        if reason_code and reason_code != "NO_TOOL_CALL":
            return {}
        reason = rt.evaluate_stop(_session(event), event.get("cwd"))
        return {"decision": "continue", "reason": reason} if reason else {}
    return {}


def main():
    is_gate = True
    try:
        event = json.loads(sys.stdin.read())
        is_gate = event.get("hookEventName") == "PreToolUse"
        output = dispatch(event)
    except rt.Deny as denial:
        print(json.dumps({"decision": "deny", "reason": str(denial)}))
        return 0
    except Exception as error:  # noqa: BLE001 - fail closed on PreToolUse gates
        if is_gate:
            msg = rt.DENY_CRASH.format(error="%s: %s" % (type(error).__name__, error))
            print(json.dumps({"decision": "deny", "reason": msg}))
            return 0
        print("{}")
        return 0
    print(json.dumps(output if output is not None else {}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
