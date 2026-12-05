# 03 — Implementation record

**Record type:** Engineering implementation log  
**Evidence level:** Source inspected in the packaged repository.

## Runtime composition

| Component        | Location                               | Responsibility                                                                           |
|------------------|----------------------------------------|------------------------------------------------------------------------------------------|
| Plugin manifest  | `solution/.claude-plugin/plugin.json`  | Registers RecallGuard as a Claude Code plugin                                            |
| Lifecycle hooks  | `solution/hooks/hooks.json`            | Wires startup, prompt, pre-tool, success, and failure events to the Python entry point   |
| Runtime engine   | `solution/scripts/recall.py`           | Storage, capture, lifecycle, retrieval, failure tracking, enforcement, and CLI           |
| Remember command | `solution/commands/remember.md`        | Guided creation of durable decisions/rules with reason, scope, validity, and enforcement |
| Status command   | `solution/commands/status.md`          | Reports states, recent events, and local storage locations                               |
| Forget command   | `solution/commands/forget.md`          | Retires a selected memory by validated identifier; does not erase the event trail        |
| Skill            | `solution/skills/recallguard/SKILL.md` | Gives Claude the policy for cautious curation and use of retained claims                 |
| Regression suite | `solution/tests/test_recall.py`        | Exercises deterministic behaviour and security boundaries                                |

## Data model

The SQLite schema contains four operational tables:

- `events`: timestamped lifecycle records with event type, session identifier, and scrubbed JSON payload.
- `memories`: current project claims with type, content, rationale, speaker, origin, timestamps, lifecycle status, paths, task tags, enforcement mode, `until` condition, evidence path/digest, source-event reference, and normalized content hash.
- `failures`: normalized command signature, bounded command/error summary, timestamp, session, tool name, and cleared state.
- `sessions`: short-lived retry authorization and token-only prompt hints; raw prompts are not stored in this table.

The current implementation uses memory statuses including `active`, `needs_revalidation`, `superseded`, `expired`, and `retired`.

## Capture and provenance

- Clear durable directives are extracted from user prompt sentences, not arbitrary conversation summaries.
- Explicit memory creation is available through `/recallguard:remember` and the `add` CLI path.
- New records distinguish origins such as `user_explicit`, `prompt_directive`, and `tool_observed`.
- Rationale is retained when supplied; otherwise the system records that the directive was explicit but that no further rationale was given.
- A concrete evidence file is attached only when a project-relative path can be resolved and read under the safety checks.

## Retrieval and lifecycle

1. Resolve the project root and local state directory.
2. Read active and revalidation-pending records.
3. Extract project-relative paths from the prompt/tool input and combine them with explicit paths.
4. Reject memories whose folder or task scope does not match.
5. Revalidate evidence only for relevant candidates; a mismatch moves a record to `needs_revalidation`.
6. Rank remaining active claims using specificity, task applicability, token overlap, type, and recency.
7. Shadow broader same-topic guidance when a more-specific rule applies to the current path.
8. Emit a bounded context block and regenerate `MEMORY.md` from active records.

A changed evidence hash does not automatically retire a record. `/recallguard:status` and `verify`/`retire` provide inspection and curation paths.

## Enforcement and failure learning

- `PreToolUse` checks matching Write/Edit/MultiEdit/NotebookEdit actions against retained file prohibitions.
- Bash checks recognized banned terms from explicit technology/command rules and scoped path prohibitions.
- A failed Bash attempt is stored as a bounded observation, not silently promoted into a project rule.
- The exact normalized command signature is blocked for 15 minutes after failure; a successful identical command clears the outstanding failure.
- A user-authorized unchanged retry is designed as a one-shot override.
- If the pre-tool policy store cannot be read, the gate denies the action with an explanatory reason; context-learning hooks fail open to avoid breaking ordinary use.

## Security posture in the checked source

- Secret-like strings and common credential assignments are rejected or redacted before persistence.
- Sensitive paths, including environment/credential/private-key material, are excluded from evidence reads.
- State is stored inside the project at `.claude/recallguard/`; symlinked state locations are refused.
- The state directory and files request owner-only permissions where the operating system supports them.
- The runtime `.gitignore` ignores the database and generated memory projection.
- The implementation has no network calls, external dependencies, or telemetry.

## Important implementation boundary

This record describes source-level implementation. It does **not** establish that each hook event has been exercised in a real Claude Code session. That integration step remains an owner review item.
