# 05 — Risk register and owner review questions

**Record type:** Adversarial design review  
**Evidence level:** Risks inferred from the current implementation and test boundaries; not all are observed defects.

## Highest-priority risks

| Risk                             | Why it matters                                                                                  | Current mitigation                                                                                     | Owner review / next action                                                                                           |
|----------------------------------|-------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------|
| Claude Code integration mismatch | Hook schema or runtime behaviour may differ from the version used in judging                    | Hook configuration is explicit and unit-tested through the Python entry point                          | Run `claude plugin validate solution`; inspect one real event per hook type                                          |
| Heuristic directive extraction   | A false positive could persist a weak preference; a false negative could miss a decision        | Capture focuses on explicit linguistic markers and sentence-level filtering; guided `/remember` exists | Try ambiguous, quoted, negated, hypothetical, and multi-clause instructions                                          |
| Heuristic `until` matching       | Lexical similarity may expire a rule too early or leave it active too long                      | Fresh prompt only; pre-tool token hints cannot expire rules; future/negative mention test              | Probe paraphrases, negation, tense, unrelated use of the same words, and multi-condition rules                       |
| Scope inference from text paths  | A path mentioned as an example could be mistaken for a rule's scope                             | Only paths resolvable inside the project are retained; test coverage checks leakage                    | Test references to multiple files, parent folders, relative paths, and shell commands                                |
| Coarse evidence hash             | Any byte-level change can cause a stale flag even when semantics are unchanged                  | Status becomes `needs_revalidation`, not false/retired                                                 | Decide whether a later version should hash symbols, AST regions, or test evidence                                    |
| Similarity-based duplicate merge | Different instructions with overlapping language may be merged; paraphrases may still be missed | Conservative thresholds, same-kind comparison, inspectable events                                      | Add adversarial near-duplicate and contradiction fixtures before widening thresholds                                 |
| Enforcement coverage             | The gate recognizes supported tool inputs and patterns, not arbitrary program behaviour         | Explicit matcher list and deterministic policy checks; fail closed on store read errors                | Test Write/Edit/MultiEdit/NotebookEdit/Bash with the target Claude Code release                                      |
| Secret filtering gaps            | Pattern filters cannot guarantee that no secret-like value is persisted                         | Multiple patterns, assignment redaction, sensitive-path denial, tests                                  | Review regexes; test multiline, encoded, custom-named, short, and non-ASCII credential values with fake markers only |
| Local storage and concurrency    | Permission semantics and SQLite behaviour vary by OS/filesystem                                 | SQLite WAL, timeouts, path/symlink checks, restrictive chmod requests                                  | Test macOS and Linux, concurrent sessions, read-only checkout, and unusual filesystem mounts                         |
| Tool failure interpretation      | A failed command may be transient or harmless; failure is not the same as a reusable lesson     | Failure is stored as an observation, not a durable rule                                                | Inspect whether raw summaries are sufficiently bounded and useful without retaining sensitive output                 |

## Questions to answer during deep review

1. Does the installed Claude Code version load every hook event and pass the expected working-directory/session fields?
2. Does `PreToolUse` denial prevent the action before execution and surface the reason to Claude?
3. Can a narrowly scoped rule ever leak into a sibling folder because the prompt contains a path from an unrelated sentence?
4. Can one user prompt containing two distinct directives accidentally merge them, or can one multi-line condition expire another?
5. Does a one-shot retry permission get consumed exactly once and only for the intended identical command?
6. Are all failure payload fields appropriately bounded and scrubbed before either SQLite persistence or hook error reporting?
7. Does every state file remain inside the target checkout when `.claude` or a nested state file is symlinked?
8. Is the generated `MEMORY.md` short enough to be useful without becoming a second `CLAUDE.md`?

## Release blockers

- Any real credential or client data in memory, logs, demo artifacts, or Git history.
- A native hook validation failure.
- A live test where a clearly scoped hard prohibition is not denied or is denied outside its scope.
- A live test where the plugin's own runtime state leaks into the implementation repository or developer-global Claude configuration.
- Documentation that claims broader guarantees than the deterministic patterns actually implement.
