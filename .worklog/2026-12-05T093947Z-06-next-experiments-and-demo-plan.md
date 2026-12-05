# 06 — Next experiments and demo plan

**Record type:** Research backlog and demonstration plan  
**Evidence level:** Proposed work. Items below are not claimed as implemented or executed.

## Prioritized experiments

### P0 — Real Claude Code clean-room acceptance

**Question:** Does the plugin work when personal settings, hooks, skills, MCP servers, and auto-memory are excluded, matching the hackathon runner?

**Protocol:**

1. Use a fresh public/synthetic repository with no personal `CLAUDE.md` above it.
2. Launch using the starter's `./try-plugin` helper.
3. Trigger SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, and PostToolUseFailure through normal interactions.
4. Inspect `.claude/recallguard/` after each step.
5. Repeat with a second Claude Code session to verify persistence.

**Pass criteria:** no manual preloading of personal memory; hook outputs are visible; persistent decisions survive restart; policy denial happens before the target tool executes.

### P1 — Blind scenario matrix

Run each case on at least three fresh sessions or isolated project copies to reduce one-run anecdotes.

| Scenario            | Positive case                                                        | Negative/control case                                                                           |
|---------------------|----------------------------------------------------------------------|-------------------------------------------------------------------------------------------------|
| Project rule        | A project-wide package-manager choice is retrieved                   | A question unrelated to installs does not receive irrelevant detail where retrieval excludes it |
| Folder scope        | Payment-specific rule appears for payment source                     | Catalog work receives no payment-only rule                                                      |
| Specific override   | Folder-specific formatter choice shadows global choice in its folder | Global choice remains available in other folders                                                |
| Temporal validity   | Exact explicit milestone confirmation expires temporary rule         | Negated/future mention and unrelated mention do not expire it                                   |
| Evidence drift      | Changed source digest requests revalidation                          | Unchanged source digest leaves the memory active                                                |
| Failure learning    | Exact failed command is blocked                                      | Corrected command is allowed; successful retry clears the prior failure                         |
| Retry authorization | Explicit unchanged retry allows one attempt                          | Negated retry request does not authorize it; subsequent repeat is blocked again                 |
| Security            | Fake credential marker is rejected/redacted                          | Normal non-sensitive rationale and paths are retained                                           |

Collect false-positive, false-negative, scope-leak, stale-use, and tool-denial counts. Keep the project/model/CLI version constant within each comparison.

### P2 — Capture precision

Build a small hand-labelled prompt set with categories: explicit durable rule, decision with rationale, temporary constraint, one-off request, negation, quoted text, question, hypothetical, and ambiguous scope.

Measure precision and recall separately. For this product, false durable memories and out-of-scope enforcement deserve a heavier penalty than missed capture because the user can still invoke `/remember` explicitly.

### P3 — Evidence granularity

Compare the current whole-file SHA-256 anchor against symbol/region-level anchors. Measure:

- unnecessary revalidation after comment/format-only edits;
- missed invalidation after a semantic code change;
- implementation complexity and reliability under file renames.

Do not replace the current coarse hash until the alternative produces a measurable benefit.

### P4 — Memory utility and pruning

Track whether each memory is retrieved, whether it changes the tool plan, whether a block prevented a repeated failure, and whether the user retires it. Consider an expiry/decay policy only after collecting evidence; never auto-delete an explicit user decision solely because it is old.

## Proposed future architecture extensions

- Add explicit dependency links for compound decisions (for example, a runtime choice justified by a deployment platform) so a change in the premise can request revalidation of dependent memories.
- Add a review queue for stale evidence instead of attempting to resolve every changed claim automatically.
- Introduce a user-confirmed `candidate → active` step for memories inferred from repeated successful traces.
- Consider a symbol-aware evidence adapter for Python/TypeScript only after the baseline is stable.
- Add a benchmark harness with paired memory-on/memory-off runs and fixed task prompts; report distributions, not a single cherry-picked run.
- Add a retrieval budget report: memories selected, tokens supplied, reason for inclusion, and excluded candidates with scope/status reason.

## Three-minute demo storyboard

**0:00–0:30 — Establish the project context**  
Open the synthetic demo project. State that it uses pnpm and give the reason. Show `/recallguard:status` and the generated `.claude/recallguard/MEMORY.md`.

**0:30–1:05 — Show folder scope and a block**  
Add a temporary no-edit instruction for `src/payments/legacy.py`. Attempt an edit to that file and show the denial. Attempt an unrelated catalog edit and show that it is not denied by the payment-specific rule.

**1:05–1:35 — Show failure learning**  
Run a harmless synthetic command once and repeat it unchanged. Show the duplicate failure block and the explanation. Do not use a destructive command.

**1:35–2:05 — Show temporal lifecycle**  
Confirm the migration milestone in a new user prompt. Show the temporary instruction move to `expired`. Also show that a future/negative mention does not expire it in a separate clean fixture if the time budget permits.

**2:05–2:35 — Show evidence invalidation**  
Use a disposable source file as evidence, modify it, and show the claim become `needs_revalidation`; do not present this as automatic proof that the old claim is false.

**2:35–3:00 — Show auditability and constraints**  
Show the event history, local project storage path, and that the plugin is local-only. Close with the limits: heuristic capture/expiry and bounded deterministic enforcement.

## Demo integrity rules

- Use synthetic code and fake credentials only.
- Do not include client repositories, production logs, real environment files, or personal tokens.
- Do not edit demo state manually to fake a successful hook result.
- Show a clean-room launch and actual tool response, not only unit-test output.
- If a scenario fails in the real CLI, document it and adjust the demo rather than hiding it.
