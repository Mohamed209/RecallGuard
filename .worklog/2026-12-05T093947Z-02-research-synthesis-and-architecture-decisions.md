# 02 — Research synthesis and architecture decisions

**Record type:** Architecture decision record  
**Evidence level:** Design synthesis informed by the prior research review and confirmed against the implementation.

## Central design decision

Use a compact local event-and-state architecture:

```text
Claude Code lifecycle hooks
        │
        ├── SessionStart ─────── project-wide active memory
        ├── UserPromptSubmit ─── directive capture + scoped retrieval
        ├── PreToolUse ───────── deterministic policy gate
        ├── PostToolUse ──────── clear matching failed-command state
        └── PostToolUseFailure ─ record bounded failure observation
                                  │
                                  ▼
                         recall.py (stdlib Python)
                                  │
                    ┌─────────────┴─────────────┐
                    ▼                           ▼
              SQLite state                 MEMORY.md
         events / memories /             generated concise
         failures / sessions              human-readable view
```

## Decisions and alternatives

### ADR-01 — SQLite event store plus generated projection

**Chosen:** SQLite is the authoritative project-local store. An event table records lifecycle activity; relational tables hold current memories, failures, and bounded session hints. `MEMORY.md` is regenerated from active memories.

**Why:** A relational store provides unique identifiers, status transitions, indexes, and transactional updates without requiring a service or database setup. The event trail provides provenance for review. A generated projection is concise and convenient, but is not the source of truth.

**Rejected for the one-day build:** Markdown-only memory (poor lifecycle updates and deduplication); external graph databases (deployment and operational burden); embeddings/vector databases (unnecessary for the deterministic path/scope and small-corpus requirements).

### ADR-02 — Explicit directives before inferred preferences

**Chosen:** Prompt capture uses conservative directive-pattern detection and sentence-level filtering. Nuanced capture is available through `/recallguard:remember`.

**Why:** A false positive can turn an ordinary request into a permanent project policy. The current heuristic favours clear language such as `from now on`, `always`, `never`, `do not`, `we decided`, and explicit technology replacements.

**Trade-off:** The system will miss subtle decisions and indirect corrections. This is preferable to silently learning rules from arbitrary assistant output or one-off actions.

### ADR-03 — Scope filtering before relevance ranking

**Chosen:** Candidate memories are first filtered using repository-relative paths and explicit task tags; scoring and token overlap happen afterward. More-specific folder rules can shadow a broader rule for the matching path without globally deleting the broader rule.

**Why:** Scope leakage is a correctness failure, not merely a ranking-quality issue. Deterministic eligibility filtering is easier to test than asking a language model whether a rule feels relevant.

### ADR-04 — Evidence change means revalidation, not automatic deletion

**Chosen:** A memory may reference one project file and the SHA-256 digest observed when it was stored. A changed/missing evidence file moves the claim to `needs_revalidation` and prevents active retrieval until checked.

**Why:** A code edit invalidates the old evidence snapshot; it does not prove the project fact is false. Human/agent review must decide whether to update, reactivate, or retire the claim.

**Known limitation:** Whole-file hashing is coarse. A harmless comment or formatting change can trigger revalidation; symbol-level evidence is a future improvement.

### ADR-05 — Temporal expiry only from a fresh user statement

**Chosen:** An `until` phrase is retained with the memory. Expiry is evaluated from a fresh, full user prompt, not from the token-only context later passed to a pre-tool hook.

**Why:** A tool invocation must not accidentally act as evidence that a milestone occurred. This separation also has a regression test for a future/negative mention.

**Known limitation:** Condition matching is lexical/heuristic. It is not a general natural-language event detector and does not watch Git branches, pull requests, CI, or issue trackers.

### ADR-06 — Deterministic hook enforcement, not model-only reminders

**Chosen:** `PreToolUse` checks explicit block-level rules against supported file-edit tool inputs and recognized shell-command terms. It also blocks an identical failed shell command during a 15-minute window unless the user explicitly authorizes a one-use retry.

**Why:** A reminder in prompt context can be ignored. A pre-tool denial is an observable intervention at the point of action.

**Known limitation:** This is a policy gate for defined inputs and patterns, not a sandbox or complete security boundary.

### ADR-07 — Local-only, no network

**Chosen:** Standard-library Python and SQLite. The hook script contains no API client, telemetry, remote storage, or model call.

**Why:** No credentials or external service configuration are required, the implementation is inspectable, and project knowledge remains in the checkout.

## Research deliberately deferred

- **Temporal knowledge graphs:** useful for explicit valid-time/invalid-time relations and dependency-based invalidation, but unnecessary infrastructure for this validation target.
- **Procedural skill induction:** useful after enough verified successful traces exist; current failure capture is not sufficient evidence to compile a general skill.
- **Embedding retrieval:** consider only if the local memory corpus grows beyond the current bounded context and deterministic scope filter.
- **Automatic CLAUDE.md rewriting:** deferred to avoid silently mutating a project's primary instruction surface. The plugin currently uses a generated memory view instead.
