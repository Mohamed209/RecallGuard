# RecallGuard scenario coverage

The test suite is the coverage contract; the live LLM demo is intentionally kept
small and reliable. The live path makes two Claude calls. All other scenarios
are exercised with deterministic unit or fresh-process hook tests.

## Six hackathon requirements

| Requirement | Deterministic coverage | Test evidence |
|---|---|---|
| Remember decisions and why | Explicit prompt capture, source/speaker, rationale, persistence, duplicate merge | `test_hook_prompt_captures_directive_and_returns_context`, `test_duplicate_merges_instead_of_adding`, `test_full_subprocess_roundtrip_matches_claude_hook_payloads` |
| Know when a rule stops applying | Negative mentions do not expire; affirmative milestones expire; evidence changes require revalidation | `test_future_condition_mention_does_not_expire_rule`, `test_temporary_rule_expires_only_when_its_condition_matches`, `test_evidence_change_requires_revalidation_not_silent_application` |
| Apply rules only where they belong | Exact file/folder scope, no leakage, folder precedence, task-tag filtering, root-file scope | `test_pretool_blocks_scoped_prohibited_edit`, `test_scope_is_not_leaked_to_other_folders`, `test_folder_specific_convention_overrides_project_wide_convention_only_in_scope`, `test_task_tags_filter_memory_to_matching_task_context`, `test_root_file_in_directive_is_scoped_to_that_file` |
| Learn from failures | Real `PostToolUseFailure.error`, repeat suppression, one-shot retry, success clears ledger | `test_full_subprocess_roundtrip_matches_claude_hook_payloads`, `test_identical_failed_command_is_blocked_until_cleared`, `test_retry_override_is_consumed_after_one_attempt`, `test_negated_retry_request_does_not_authorize_retry` |
| Keep instructions clean | Duplicate merging, scope-union semantics, new technical choices supersede old choices | `test_duplicate_merges_instead_of_adding`, `test_duplicate_scope_union_preserves_project_wide_semantics`, `test_explicit_new_package_manager_supersedes_old_choice` |
| Stop rules being broken | PreToolUse blocks prohibited package-manager and file actions; audit events record denials; store failures fail closed | `test_pretool_blocks_banned_shell_command`, `test_pretool_blocks_scoped_prohibited_edit`, `test_pretool_fails_closed_when_store_is_unavailable`, `test_full_subprocess_roundtrip_matches_claude_hook_payloads` |

## Additional safeguards

- Secret/email rejection and sensitive evidence-file exclusion.
- Symlink/path traversal protection and project-local Git-ignore behaviour.
- All five Claude Code lifecycle events are registered and invoked with
  fresh-process payloads.
- SQLite integrity, owner-only storage permissions, and a synthetic
  `PreToolUse` latency smoke test with 300 memories.
- Turn-local instructions such as “do not call tools” are not retained as
  project-wide policies.

Run `./demo/check.sh` for the full deterministic suite. Run
`./demo/run.sh --auto` for the two-call live test against the configured model;
add `--preflight` to reuse the offline simulator before those calls. A live test
failure is reported only after checking persisted memory and hook evidence;
Claude's natural-language claim alone is never considered proof.
