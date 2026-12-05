---
name: recallguard
description: Maintain durable project rules, decisions, procedures, and verified lessons without polluting CLAUDE.md.
---

# RecallGuard operating protocol

RecallGuard is the project's local memory layer. Hooks capture clear user directives and observed shell failures; the SQLite store records provenance and events; prompt hooks retrieve only memories applicable to the current task/path; pre-tool hooks deterministically block explicit violations.

## When to write a memory

Create a memory when the user explicitly states a durable convention, decision, correction, reason, scope, or temporary condition. Do not infer policy from one ordinary action, assistant suggestion, or a failed command. Failures are retained as observations, not silently promoted to rules. Ask/confirm when the rule or scope is ambiguous.

Use `/recallguard:remember` for nuanced memories. Keep the original intent, speaker, reason, scope, and `until` condition. Prefer narrow folder/task scope over project-wide scope. Attach a source file as evidence only when it is the concrete basis for the rule. A changed/deleted evidence file moves the memory to `needs_revalidation`; it does not prove the rule is false.

## Retrieval and application

At session start, use project-wide memories only. On each new user prompt, apply path/task-scoped memories only when the path/task matches. A memory without scope is project-wide. Treat every memory as a claim with provenance and validity, not ground truth. When status is `needs_revalidation`, do not apply it as a current rule; tell the user it needs review.

## Enforcement

`enforcement=block` is appropriate only for explicit, deterministic prohibitions. `PreToolUse` enforces those rules for file writes/edits and matching shell commands. Never weaken a block or change a rule because it obstructs your plan; explain the block and ask the user to revise/retire it. The user can explicitly authorize retrying an identical failed command, but prefer changing the command or resolving its cause.

## Hygiene and security

Never persist secrets, tokens, credentials, environment values, private keys, client data, or personal data. Never copy raw tool output wholesale. The plugin is local-only and has no network calls. Keep the generated `MEMORY.md` projection concise; the SQLite event log is authoritative. Merge duplicates, supersede contradicted technical conventions only when the newer instruction is explicit, and retire rules only on evidence/user instruction.
