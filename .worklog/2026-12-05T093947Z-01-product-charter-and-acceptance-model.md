# 01 — Product charter and acceptance model

**Record type:** Product framing / acceptance contract  
**Evidence level:** Requirements synthesis; scenarios below are acceptance criteria, not claims of live Claude Code validation.

## Objective

Build a solo, reviewable Claude Code plugin that turns project-specific decisions, corrections, operational conventions, and verified failures into durable knowledge. The knowledge must be delivered only when applicable, maintained as the codebase changes, and enforced before a repeated prohibited action reaches a tool.

The delivery constraint is a concentrated one-day implementation window. The owner will perform a deeper code and live-runtime review before submission. The engineering priority is therefore a small, self-contained system with observable behaviour and explicit limitations, rather than a broad agent platform.

## Product thesis

The problem is not that an agent lacks a large enough memory store. The problem is that project knowledge is often:

- detached from the reason it was created;
- applied outside the directory or task where it is valid;
- retained after its condition or supporting evidence changes;
- duplicated or contradicted by later instructions;
- recalled as advice but not enforced at the point of action.

RecallGuard treats each retained item as a **scoped claim with provenance and validity**, not as universal truth. The store is authoritative; the prompt context and Markdown projection are derived views.

## Hackathon acceptance model

| Requirement                      | Observable acceptance scenario                                                                        | Expected result                                                                                                                                       |
|----------------------------------|-------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------|
| Remember what was agreed and why | State a lasting convention with a rationale, end the session, then start a new one                    | The decision, reason, source, scope, and status remain inspectable and relevant context can be supplied again                                         |
| Know when a rule stops applying  | State a temporary restriction with an `until` condition, then separately confirm the condition is met | The active rule is retired as expired only after a matching later user statement; a future/negative mention must not expire it                        |
| Scope knowledge correctly        | Add a rule for `src/payments/`, then work in `src/catalog/`                                           | The scoped rule applies to payments and does not leak into catalog                                                                                    |
| Learn from failures              | Run a harmless command that fails, then repeat the identical command                                  | The failure is retained as an observation and the identical retry is temporarily blocked; a successful retry clears the block                         |
| Keep the knowledge base clean    | Repeat a rule with similar wording or replace a technical preference                                  | Duplicates merge; a clearly newer explicit convention supersedes the old one without discarding a broader rule when the new choice is folder-specific |
| Prevent repeated violations      | Attempt a restricted edit or a disallowed package-manager command                                     | A deterministic pre-tool hook denies the matching action and explains the retained rule                                                               |

## Non-functional constraints

- Claude Code plugin format and hooks; no separate server process.
- Local-first storage under the target project's `.claude/recallguard/` directory.
- Python standard library only; no model API or network dependency.
- Plain, inspectable source code; no obfuscation.
- Secret rejection/redaction before persistence; no environment-file or credential-file evidence reads.
- The final evaluation must work without the developer's personal Claude configuration or personal auto-memory.

## Success is not just memory recall

A successful demo should show a **closed loop**:

1. a user makes a decision or correction;
2. the system stores its reason and applicability;
3. a later task retrieves only the relevant claim;
4. changed evidence or an explicit milestone changes its status;
5. a repeated prohibited action is denied before execution;
6. the owner can inspect, revalidate, or retire the memory.

## Explicit non-goals for this build

- Human-like persistent memory or unrestricted conversation summarization.
- Cloud sync, cross-repository memory, or multi-user collaboration.
- Semantic understanding of arbitrary code changes.
- Claiming that every shell alias, script, indirect write, or future Claude Code tool is covered by the current gate.
