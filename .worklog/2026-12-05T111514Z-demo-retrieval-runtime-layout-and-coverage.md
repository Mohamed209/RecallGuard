# Demo harness expansion: task scoping and runtime-state hygiene

## Their words

"listen i want drop scripts folder entirely and enrich completely the demo , you shared very naive simple scenarios but we need max coverage and durable performance , iin the demo folder add also checks for the scenarios"

[pasted: the requested clean-room demo flow covering pnpm enforcement, folder-specific edit restrictions, repeated failed commands, and retained-memory inspection]

## What I did

- I kept all repository-level validation and integration orchestration under `demo/`; the plugin runtime entrypoint was moved from `solution/scripts/recall.py` to `solution/runtime/recall.py`, eliminating every live `scripts/` directory while preserving the runtime used by hooks.
- I added an explicit task-tag retrieval test and included a corresponding two-task scenario in both the offline replay and the two-session interactive run: payment knowledge must not leak into catalog work.
- I added a test that initializes a real temporary Git repository and verifies the RecallGuard SQLite database is ignored by Git, plus a persisted-state check for the same property.
- I updated the machine-readable scenario contract and documentation so each scenario maps to a test and, where applicable, a live persisted-state assertion.
- I reran the Python suite: 31 tests passed. The scenario contract reports 29 scenarios and 20 live assertions. The offline hook simulation passed all 24 persisted-state assertions plus cross-session task-scope retrieval.
- I reran the synthetic 1,500-memory benchmark after moving the runtime: 20 fresh-process PreToolUse calls; estimated startup-adjusted p95 overhead 117.1 ms; in-process policy p95 50.5 ms; both under the 300 ms smoke-test budget.
- I renamed the plugin runtime folder from `solution/scripts/` to `solution/runtime/` and updated all hooks, commands, tests, the demo harness, and docs. A repository scan found no directory named `scripts/` outside `.git`.
- I reran shell syntax, Python compilation, scenario mapping, the offline simulator, the benchmark, and the starter `./check`. The starter check reports no FAILs; it warns that this build environment does not have Claude Code installed and that the work-log entries remain uncommitted.

## Files changed

- `demo/run.sh`
- `demo/simulate-roundtrip.py`
- `demo/verify-roundtrip.py`
- `demo/scenario-matrix.json`
- `demo/check.sh`
- `demo/README.md`
- `demo/SCENARIOS.md`
- `solution/tests/test_recall.py`
- `solution/runtime/recall.py` (renamed from `solution/scripts/recall.py`)
- `solution/hooks/hooks.json` and `solution/commands/*.md` (updated to the runtime path)
- `README.md`
- `REVIEW_BEFORE_SUBMISSION.md`
- `.worklog/2026-12-05T111514Z-demo-retrieval-runtime-layout-and-coverage.md`

## Where it stands

Deterministic and offline integration checks passed. The strict native Claude Code validator and the actual interactive two-session `demo/run.sh` still need to run on the user's machine with an installed, signed-in Claude Code CLI. No live Claude session was claimed in this environment.
