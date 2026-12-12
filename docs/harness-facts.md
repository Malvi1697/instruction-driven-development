# Harness facts

Behaviour of Claude Code and Antigravity (AGY) that the hooks rely on and
that is easy to get wrong from assumptions. Every item states whether it was
observed in a live session or taken from documentation.

## Claude Code

Observed with Claude Code 2.1.327 by logging hook input from a headless
session, unless marked "from the docs".

1. **Skill name in hook input.** When Claude invokes a skill, `PreToolUse`
   and `PostToolUse` fire with `tool_name` `Skill` and the name in
   `tool_input.skill`. For a project skill the value is the bare directory
   name (`demo`), with no leading slash.
2. **Subagents share the session.** Tool calls made inside a subagent carry
   the same `session_id` as the main session, plus `agent_id` and
   `agent_type`. An instruction activated in the main session therefore
   unlocks its subagents, and the other way round.
3. **Start reason.** `SessionStart` input has a `source` field. Observed:
   `startup`. From the docs: `startup`, `resume`, `clear`, `compact`
   ("Auto or manual compaction"), `fork`.
4. **Skills directory created by the hook.** Not observed. From the docs:
   skill discovery normally runs before `SessionStart` hooks finish, and a
   hook that adds skill directories should return `reloadSkills: true`. The
   Claude adapter does that whenever it creates `.claude/skills/`.
5. **Shell commands.** `PostToolUse` fires after a Bash call that exited
   normally and `PostToolUseFailure` after one that failed; both carry the
   same `tool_use_id` as the `PreToolUse` event for that call (from the
   docs). Observed: a file changed through `tee` with no skill in use was
   recorded by the hook after the command, and the `Stop` hook then held the
   turn back with the list of changed files. From the docs: `PostToolUse`
   can return `decision: "block"` with a `reason`, which is added next to
   the tool result; `PostToolUseFailure` can only return `additionalContext`.
6. **Skill listing budget.** From the docs: skill descriptions share a
   budget of 1% of the model's context window; when it overflows, the
   descriptions of the least-invoked skills are dropped.
7. **Skills invoked by the user.** From the docs, not observed: typing
   `/skill-name` does not fire `PreToolUse` for the `Skill` tool; it fires
   `UserPromptExpansion` with the name in `command_name`.
8. **Reading scoped rules.** From the docs, not observed: `PostToolUse`
   matching `Read` passes the file path in `tool_input.file_path`.
9. **Protected `.claude/` path.** Observed and from the docs: writes to
   `.claude/skills/` are prompted in `default` and `acceptEdits` permission
   modes even when approved by a hook, and are denied in `dontAsk` mode and
   headless runs.

## Antigravity (AGY)

From the Antigravity customization documentation (`hooks.md`, `plugins.md`,
`rules.md`, `skills.md`); not yet verified against a live interactive AGY
hook run.

1. **Plugin manifest and root `hooks.json`.** Native Antigravity plugins
   declare `plugin.json` and must place `hooks.json` directly at the plugin
   root (`<plugin_dir>/hooks.json`), not under `hooks/`. Hook commands run
   with the plugin directory as their working directory and receive
   `PLUGIN_ROOT` and `PLUGIN_DATA` as environment variables.
2. **Event layout in `hooks.json`.** Top-level keys are named hook groups
   (e.g. `"instruction-driven-development"`). `SessionStart`,
   `PreInvocation`, `PostInvocation` and `Stop` are flat lists of handler
   objects; `PreToolUse` and `PostToolUse` are grouped lists with `matcher`
   and `hooks`.
3. **Strict camelCase protojson contract.** Hook stdin and stdout use
   camelCase (`hookEventName`, `conversationId`, `cwd`, `workspacePaths`,
   `toolCall: {id, name, args}`). Unknown keys in stdout fail protojson
   deserialization.
4. **Blocking in `PreToolUse`.** To deny a tool call, the hook must exit `0`
   and print `{"decision": "deny", "reason": "..."}` on stdout.
5. **Failure semantics.** Execution failures (non-zero exit code, missing
   binary, timeout, invalid JSON) in user and workspace `hooks.json` hooks
   log an error and **fail open**. Organization-required `PreToolUse` hooks
   remain fail-closed.
6. **Tool names and arguments.** File-writing tools use `TargetFile`
   (`write_to_file`, `replace_file_content`, `multi_replace_file_content`),
   `view_file` uses `AbsolutePath`, `run_command` uses `CommandLine` and
   optional `Cwd`, and skill lookup uses `lookup_skill` (`skill_name`) and
   `lookup_skills` (`skill_names`).
7. **Post-shell warnings without overwriting output.** `PostToolUse` only
   supports `overwriteResult` (which replaces tool output). To notify the
   agent of uncovered shell changes without erasing command output,
   `PostToolUse` queues pending paths in session state and `PreInvocation`
   consumes the queue once, emitting
   `{"injectSteps": [{"systemMessage": {"systemMessage": "..."}}]}`.
8. **Stop continuation.** `Stop` returns
   `{"decision": "continue", "reason": "..."}` to keep the loop going.
   `continuationActive: true` prevents loops, and `terminationReason`
   distinguishes normal completion (`NO_TOOL_CALL`) from cancellations or
   errors.
