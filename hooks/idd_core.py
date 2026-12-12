"""Pure decision logic for the Instruction-Driven Development (IDD) hooks.

Nothing here reads hook input; platform adapters (hooks/claude_hook.py and
hooks/agy_hook.py) handle harness I/O. This file has no imports from the rest
of the plugin, so it can be copied into a project and run on its own to check
instructions in a pre-commit hook or in CI:

    python3 idd_core.py lint [directory]
"""
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
import time

DRAFT_MARKER = "IDD-DRAFT"
TODO_MARKER = "IDD-TODO"
MAX_DESCRIPTION = 1024
MAX_INSTRUCTION_LINES = 500

_AGENT_DIRS = (".agents", ".claude")
_INSTRUCTION_SUBDIRS = ("skills", "rules", "instructions")
_SCOPED_SUBDIRS = ("rules", "instructions")
_ROOT_RULE_FILES = frozenset(("AGENTS.md", "CLAUDE.md", "GEMINI.md"))

_SKILL_FILE = re.compile(r"(?:^|/)\.(?:agents|claude)/skills/[^/]+/SKILL\.md$")
_SCOPED_FILE = re.compile(r"(?:^|/)\.(?:agents|claude)/(?:rules|instructions)/(?:.+/)?[^/]+\.md$")
_FRONTMATTER_KEY = re.compile(r"^([A-Za-z_][\w-]*):[ \t]*(.*)$")


# --- git and paths ----------------------------------------------------------

def _git(directory, *args):
    """Run git; return (returncode, stdout, stderr). Raises RuntimeError if git cannot run."""
    try:
        result = subprocess.run(
            ["git", "-C", directory, *args],
            capture_output=True,
            timeout=10,
            encoding="utf-8",
            errors="replace",
            env=dict(os.environ, LC_ALL="C"),
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError("git could not be run: %s" % error)
    return result.returncode, result.stdout, result.stderr


def project_root(path):
    """Git top level containing `path` (which need not exist).

    None only when git says the path is in no repository. Any other git
    failure raises RuntimeError, so that a gate fails closed instead of
    mistaking a broken git for "nothing to guard".
    """
    directory = os.path.abspath(path)
    while not os.path.isdir(directory):
        parent = os.path.dirname(directory)
        if parent == directory:
            return None
        directory = parent
    code, out, err = _git(directory, "rev-parse", "--show-toplevel")
    if code == 0 and out.strip():
        return os.path.realpath(out.strip())
    if "not a git repository" in err:
        return None
    raise RuntimeError("git could not find the project root: %s" % (err.strip() or "exit %d" % code))


def _is_instruction_relparts(parts):
    if not parts or parts[0] == os.pardir:
        return False
    if parts[-1] in _ROOT_RULE_FILES:
        return True
    return any(
        a in _AGENT_DIRS and b in _INSTRUCTION_SUBDIRS
        for a, b in zip(parts, parts[1:])
    )


def is_instruction_file(path, root):
    """True when `path` is under `root` and is an always-editable instruction file."""
    rel = os.path.relpath(os.path.realpath(path), os.path.realpath(root))
    return _is_instruction_relparts(rel.split(os.sep))


# --- instruction discovery --------------------------------------------------

def _dedupe_paths(paths):
    """Deduplicate by resolved realpath, preferring .agents/ over .claude/."""
    seen = set()
    result = []
    for path in sorted(paths):
        real = os.path.realpath(path)
        if real not in seen:
            seen.add(real)
            result.append(path)
    return result


def _skills_in(directory):
    found = []
    for agent_dir in _AGENT_DIRS:
        top = os.path.join(directory, agent_dir, "skills")
        if not os.path.isdir(top):
            continue
        for name in os.listdir(top):
            skill_dir = os.path.join(top, name)
            if os.path.isfile(os.path.join(skill_dir, "SKILL.md")):
                found.append(skill_dir)
    return found


def _scoped_in(directory):
    found = []
    for agent_dir in _AGENT_DIRS:
        for subdir in _SCOPED_SUBDIRS:
            top = os.path.join(directory, agent_dir, subdir)
            if not os.path.isdir(top):
                continue
            for current, _, files in os.walk(top):
                for name in files:
                    if name.endswith(".md"):
                        found.append(os.path.join(current, name))
    return found


def _walk_up_dirs(root, near):
    dirs = [root]
    if near:
        directory = os.path.realpath(near)
        while directory != root and directory.startswith(root + os.sep):
            dirs.append(directory)
            directory = os.path.dirname(directory)
    return dirs


def list_skills(root, near=None):
    """Directories of every project skill under `root`, sorted and deduplicated.

    Three sources, because projects often gitignore .agents/ or .claude/:
    git's file list (finds nested skill directories without walking ignored
    trees), the root-level skill directories read from disk, and, when `near`
    is given, the skill directories from `near` up to the root.
    """
    code, out, _ = _git(root, "ls-files", "-co", "--exclude-standard", "-z")
    found = set()
    if code == 0:
        found.update(
            os.path.join(root, os.path.dirname(rel))
            for rel in out.split("\0")
            if _SKILL_FILE.search(rel) and os.path.isfile(os.path.join(root, rel))
        )
    for directory in _walk_up_dirs(root, near):
        found.update(_skills_in(directory))
    return _dedupe_paths(found)


def list_scoped_instructions(root, near=None):
    """Markdown files under .agents/{rules,instructions}/ and .claude/{rules,instructions}/."""
    code, out, _ = _git(root, "ls-files", "-co", "--exclude-standard", "-z")
    found = set()
    if code == 0:
        found.update(
            os.path.join(root, rel)
            for rel in out.split("\0")
            if _SCOPED_FILE.search(rel) and os.path.isfile(os.path.join(root, rel))
        )
    for directory in _walk_up_dirs(root, near):
        found.update(_scoped_in(directory))
    return _dedupe_paths(found)


def list_instructions(root, near=None):
    """All project instructions (skill directories and scoped instruction files), sorted."""
    return sorted(list_skills(root, near) + list_scoped_instructions(root, near))


def find_skill(root, name, near=None):
    """Directory of the project skill called `name`, or None."""
    if not isinstance(name, str):
        return None
    name = name[1:] if name.startswith("/") else name
    if not name or ":" in name:
        return None
    for skill_dir in list_skills(root, near):
        if os.path.basename(skill_dir) == name:
            return skill_dir
    return None


def find_scoped_instruction(root, path, near=None):
    """Canonical path of a scoped rule/instruction file matching `path`, or None."""
    if not isinstance(path, str) or not path:
        return None
    target_real = os.path.realpath(path)
    for candidate in list_scoped_instructions(root, near):
        if os.path.realpath(candidate) == target_real:
            return candidate
    return None


def instruction_entry_file(target):
    """Main markdown file for an instruction (SKILL.md for a skill dir, or the file itself)."""
    if os.path.isdir(target):
        return os.path.join(target, "SKILL.md")
    return target


def instruction_label(target, root):
    """Short human-readable label for a project instruction."""
    if os.path.isdir(target):
        return os.path.basename(target)
    return os.path.relpath(target, root).replace(os.sep, "/")


def _instruction_md_files(target):
    if os.path.isdir(target):
        paths = []
        for directory, _, files in os.walk(target):
            for name in sorted(files):
                if name.endswith(".md"):
                    paths.append(os.path.join(directory, name))
        return paths
    return [target] if os.path.isfile(target) else []


# --- frontmatter, covers, markers, lint -------------------------------------

def parse_frontmatter(text):
    """Keys and string values of the leading --- block. Not a YAML parser.

    Handles `key: value`, a value continued on indented lines, and one level
    of nesting, returned as `parent.child`.
    """
    lines = text.lstrip("\ufeff").replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return {}
    fields, key, nested = {}, None, False
    for line in lines[1:]:
        if line.strip() == "---":
            return {k: v.strip().strip("\"'").strip() for k, v in fields.items()}
        match = _FRONTMATTER_KEY.match(line)
        if match:
            key, value = match.groups()
            block = re.fullmatch(r"[>|][+-]?", value.strip())
            fields[key] = "" if block else value
            nested = not block and not value.strip()
        elif key and line[:1] in (" ", "\t"):
            child = _FRONTMATTER_KEY.match(line.strip()) if nested else None
            if child:
                fields[key + "." + child.group(1)] = child.group(2)
            else:
                fields[key] = (fields[key] + " " + line.strip()).strip()
    return {}  # block never closed


def _read_frontmatter(target):
    try:
        with open(instruction_entry_file(target), encoding="utf-8", errors="replace") as f:
            return parse_frontmatter(f.read())
    except OSError:
        return {}


def covers(target):
    """Glob patterns the instruction limits itself to (`metadata.covers` or `covers`), or None."""
    fields = _read_frontmatter(target)
    value = fields.get("metadata.covers") or fields.get("covers") or ""
    patterns = [p.strip().strip("\"'").strip() for p in value.strip("[]").split(",")]
    patterns = [p for p in patterns if p]
    return patterns or None


def path_matches(relpath, patterns):
    """True when the repository-relative path matches one of the patterns.

    `*` and `**` match across directories; a pattern naming a directory
    matches everything below it.
    """
    relpath = relpath.replace(os.sep, "/")
    for pattern in patterns:
        pattern = pattern.rstrip("/")
        if fnmatch.fnmatchcase(relpath, pattern):
            return True
        if relpath == pattern or relpath.startswith(pattern + "/"):
            return True
    return False


def _has_marker(target, marker):
    for path in _instruction_md_files(target):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                if marker in f.read():
                    return True
        except OSError:
            continue
    return False


def is_draft(target):
    """True when the instruction still contains the unapproved draft marker."""
    return _has_marker(target, DRAFT_MARKER)


def has_todo(target):
    """True when the instruction still contains the incomplete TODO marker."""
    return _has_marker(target, TODO_MARKER)


def lint_instruction(target):
    """Problems that make an instruction incomplete; empty when it passes."""
    is_skill = os.path.isdir(target)
    entry = instruction_entry_file(target)
    entry_name = os.path.basename(entry)
    try:
        with open(entry, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return ["%s: missing or unreadable" % entry_name]
    problems = []
    fields = parse_frontmatter(text)
    if not fields:
        problems.append("%s: no frontmatter block at the top" % entry_name)
    else:
        if is_skill and not fields.get("name"):
            problems.append("%s: frontmatter has no name" % entry_name)
        description = fields.get("description", "")
        if not description:
            problems.append("%s: frontmatter has no description" % entry_name)
        elif len(description) > MAX_DESCRIPTION:
            problems.append(
                "%s: description is %d characters, the limit is %d"
                % (entry_name, len(description), MAX_DESCRIPTION)
            )
        if not is_skill and not covers(target):
            problems.append("%s: frontmatter has no covers patterns" % entry_name)
    line_count = len(text.splitlines())
    if line_count >= MAX_INSTRUCTION_LINES:
        problems.append(
            "%s: %d lines, must be under %d" % (entry_name, line_count, MAX_INSTRUCTION_LINES)
        )
    for path in _instruction_md_files(target):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                content = f.read()
        except OSError:
            continue
        rel = os.path.relpath(path, target) if is_skill else entry_name
        for marker in (DRAFT_MARKER, TODO_MARKER):
            if marker in content:
                problems.append("%s: still contains %s" % (rel, marker))
    return problems


# --- session state ----------------------------------------------------------

def _safe(value):
    return re.sub(r"[^A-Za-z0-9_-]", "", str(value))


def _state_path(data_dir, session_id):
    return os.path.join(data_dir, "sessions", (_safe(session_id) or "unknown") + ".json")


def _write_json(path, data):
    """Write atomically, so parallel hook processes never see half a file."""
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=directory, prefix=".tmp-")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(temp, path)
    except BaseException:
        if os.path.exists(temp):
            os.remove(temp)
        raise


def _validate_path_map(raw):
    out = {}
    if isinstance(raw, dict):
        for root, paths in raw.items():
            if isinstance(root, str) and isinstance(paths, list):
                kept = [p for p in paths if isinstance(p, str)]
                if kept:
                    out[root] = kept
    return out


def load_state(data_dir, session_id):
    """Session state; anything missing or unreadable is the empty state.

    instructions: active project instructions in the session ({root, kind, id}).
    edits_since_review: a governed change happened since the last review.
    ungoverned: per root, files changed with no approved instruction covering them.
    pending_notices: per root, newly detected ungoverned paths queued for PreInvocation.
    """
    empty = {
        "instructions": [],
        "edits_since_review": False,
        "ungoverned": {},
        "pending_notices": {},
    }
    try:
        with open(_state_path(data_dir, session_id), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return empty
    if not isinstance(data, dict) or not isinstance(data.get("instructions"), list):
        return empty
    instructions = [
        {"root": item["root"], "kind": item["kind"], "id": item["id"]}
        for item in data["instructions"]
        if isinstance(item, dict)
        and isinstance(item.get("root"), str)
        and item.get("kind") in ("skill", "rule")
        and isinstance(item.get("id"), str)
    ]
    return {
        "instructions": instructions,
        "edits_since_review": data.get("edits_since_review") is True,
        "ungoverned": _validate_path_map(data.get("ungoverned")),
        "pending_notices": _validate_path_map(data.get("pending_notices")),
    }


def save_state(data_dir, session_id, state):
    _write_json(_state_path(data_dir, session_id), state)


def add_instruction(state, root, kind, instruction_id):
    entry = {"root": root, "kind": kind, "id": instruction_id}
    if entry not in state["instructions"]:
        state["instructions"].append(entry)


def unlocked(state, root):
    """True when any instruction of this project has been recorded in the session."""
    return any(item["root"] == root for item in state["instructions"])


def resolve_instruction(root, entry, near=None):
    """Resolve a recorded session instruction entry to its on-disk path, or None."""
    if entry["kind"] == "skill":
        return find_skill(root, entry["id"], near)
    return find_scoped_instruction(root, os.path.join(root, entry["id"]), near)


def coverage_status(state, root, relpath, near=None):
    """Check whether `relpath` is covered by an active, approved instruction.

    Returns (status, names):
    - ("covered", []): an approved active instruction covers `relpath`.
    - ("draft", names): active instruction(s) cover `relpath`, but still contain IDD-DRAFT.
    - ("not_covered", names): approved active instruction(s) exist, none covers `relpath`.
    - ("none", []): no active instruction covers `relpath`.
    """
    draft_matches = []
    approved_names = []
    for entry in state.get("instructions", []):
        if entry["root"] != root:
            continue
        target = resolve_instruction(root, entry, near)
        if not target:
            continue
        patterns = covers(target)
        if entry["kind"] == "rule" and patterns is None:
            continue  # scoped rules must declare covers; fail closed
        matches = patterns is None or path_matches(relpath, patterns)
        label = entry["id"]
        if is_draft(target):
            if matches and label not in draft_matches:
                draft_matches.append(label)
            continue
        if label not in approved_names:
            approved_names.append(label)
        if matches:
            return "covered", []
    if draft_matches:
        return "draft", draft_matches
    if approved_names:
        return "not_covered", approved_names
    return "none", []


def covered(state, root, relpath, near=None):
    """True when an active, approved project instruction covers `relpath`."""
    return coverage_status(state, root, relpath, near)[0] == "covered"


def cleanup_old(data_dir, days=30):
    """Remove session files not touched for `days`."""
    directory = os.path.join(data_dir, "sessions")
    try:
        names = os.listdir(directory)
    except OSError:
        return
    limit = time.time() - days * 86400
    for name in names:
        path = os.path.join(directory, name)
        try:
            if os.path.getmtime(path) < limit:
                os.remove(path)
        except OSError:
            pass


# --- repository snapshots ---------------------------------------------------
# A shell command is not parsed to guess what it writes. The state of the
# repository is recorded before the command and compared after it.

def snapshot(root):
    """Files git reports as changed or untracked, each with [mtime_ns, size] or None if missing.

    Instruction files are left out; they may always be changed. Ignored files
    are not listed by git, so they are left out too.
    """
    code, out, err = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames")
    if code != 0:
        raise RuntimeError("git status failed: %s" % (err.strip() or "exit %d" % code))
    files = {}
    for entry in out.split("\0"):
        path = entry[3:]
        if not path or _is_instruction_relparts(path.split("/")):
            continue
        try:
            info = os.lstat(os.path.join(root, path))
            files[path] = [info.st_mtime_ns, info.st_size]
        except OSError:
            files[path] = None
    return files


def changed_paths(before, after):
    """Paths whose content state differs between two snapshots of one repository.

    A path that left the list (committed, stashed, restored) is not a change:
    staging and committing do not alter file contents.
    """
    missing = object()
    return sorted(path for path, state in after.items() if before.get(path, missing) != state)


def _snapshot_path(data_dir, session_id, tool_use_id):
    name = "%s.snap-%s.json" % (_safe(session_id) or "unknown", _safe(tool_use_id))
    return os.path.join(data_dir, "sessions", name)


def save_snapshot(data_dir, session_id, tool_use_id, data):
    _write_json(_snapshot_path(data_dir, session_id, tool_use_id), data)


def take_snapshot(data_dir, session_id, tool_use_id):
    """Load and remove the snapshot stored for one tool call; None if there is none."""
    path = _snapshot_path(data_dir, session_id, tool_use_id)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        os.remove(path)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


# --- shell commands ---------------------------------------------------------
# Deliberate shortcut: commit and push are recognised by pattern, not by
# parsing the shell. An unusual spelling (a git alias, a command built inside
# quotes or $(...)) is not recognised. Upgrade path: a real tokenizer.

_QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
_START = (
    r"(?:^|[;&|({!\n]|\b(?:then|do|else)\s)\s*"
    r"(?:(?:[A-Za-z_]\w*=\S*|(?:sudo|time|env|command|exec|nohup|xargs)(?:[ \t]+-\S+)*)[ \t]+)*"
    r"(?:[^\s;&|(){}]*/)?"
)
_GIT_PUBLISH = re.compile(
    _START + r"git\b(?:[ \t]+(?:-[Cc][ \t]+\S+|-\S+))*[ \t]+(?:commit|push)(?![\w-])"
)


def is_commit_or_push(command):
    return bool(_GIT_PUBLISH.search(_QUOTED.sub("''", command)))


# --- command line -----------------------------------------------------------

def main(argv):
    if len(argv) < 2 or argv[1] != "lint" or len(argv) > 3:
        print("usage: python3 idd_core.py lint [directory]", file=sys.stderr)
        return 2
    start = argv[2] if len(argv) == 3 else os.getcwd()
    try:
        root = project_root(start)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 2
    if root is None:
        print("not a git repository: %s" % start, file=sys.stderr)
        return 2
    instructions = list_instructions(root, start)
    failed = 0
    for target in instructions:
        for problem in lint_instruction(target):
            failed += 1
            print("%s: %s" % (os.path.relpath(target, root), problem))
    if failed:
        return 1
    print("%d project instruction(s) complete" % len(instructions))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
