# Unattended Claude Code acceptance runner

## Their words

> can we automate ./demo/run.sh using claude cli without human take turns with claude ?

## Objective

Remove the human-turn dependency from the clean-room acceptance workflow while exercising the installed RecallGuard plugin through Claude Code itself. Preserve evidence that survives process boundaries and make permission behaviour deterministic.

## Design decisions

- Use one fresh `claude -p` process per scripted user prompt. The local RecallGuard SQLite store is the only state bridge between prompts and sessions.
- Keep `--plugin-dir` enabled so the plugin hooks are loaded. Do not use `--bare`, which would invalidate a hook-based test.
- Use `--restricted`, `--permission-mode dontAsk`, a narrow tool list, and an explicit settings file. Avoid permission-bypass flags.
- Give the synthetic fixture a local fake `npm`/`pnpm` wrapper. The `npm install` fallback records a marker and exits locally instead of accessing a registry.
- Redact the fake credential sentinel before writing CLI output to private temporary logs.
- Verify SQLite evidence after the scenario sequence and again after a fresh Claude process attempts cross-session retrieval.

## Implemented

- Added `--auto` to `demo/run.sh`; retained `--interactive` for guided debugging and video recording.
- Added 20 bounded prompt invocations, including a fresh-process cross-session retrieval phase.
- Added `demo/auto-settings.json` with explicit allow/deny rules and no broad Bash wildcard.
- Added safe local package-manager wrappers and a verifier assertion that detects an unexpected install execution.
- Added five static contract tests for the runner, permissions, fixture wrapper, and dry-run behaviour.
- Updated README and scenario coverage documentation to distinguish unattended acceptance from guided mode.

## Validation performed in this build environment

- `python3 -m unittest discover -s solution/tests -v`: 36 tests passed.
- Python compilation: passed for runtime, tests, and demo Python files.
- Shell syntax checks: passed for the demo shell scripts.
- Scenario matrix: 30 scenarios mapped to 36 discovered tests; 20 persisted-state assertions found.
- Offline full hook simulation: passed, including the cross-session retrieval and SQLite integrity assertions.
- `demo/run.sh --auto --dry-run`: passed and enumerated all 20 Claude invocations without starting Claude or consuming model usage.
- 1,500-memory performance smoke test: 20 fresh-process iterations; raw hook p95 790.1 ms; bare Python startup median 694.8 ms; estimated incremental overhead p95 95.3 ms; in-process policy p95 56.2 ms. Incremental overhead is within the 300 ms budget on this host.

## Not yet verified

- The actual `claude -p` live run has not been executed from this build environment. The host does not have the user's authenticated Claude Code CLI session. Run `./demo/run.sh --auto` on the target machine; this consumes the user's normal Claude usage.
- Run `./demo/check.sh` on the target machine to execute the strict native plugin validator and the full combined checker.
- A successful dry-run or offline hook simulation is not a substitute for the live Claude Code hook round-trip.

## Files changed

- `demo/run.sh`
- `demo/create-demo-project.sh`
- `demo/verify-roundtrip.py`
- `demo/auto-settings.json`
- `demo/README.md`
- `demo/SCENARIOS.md`
- `demo/scenario-matrix.json`
- `demo/check-scenario-coverage.py`
- `demo/check.sh`
- `solution/tests/test_auto_runner.py`
- `README.md`
- `.worklog/2026-12-05T120000Z-unattended-claude-acceptance-runner.md`

## Status

Implemented and deterministically tested. Live Claude Code execution remains a target-machine acceptance step.
