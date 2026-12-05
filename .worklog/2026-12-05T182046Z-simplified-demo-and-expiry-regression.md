# Submission-focused demo simplification and temporal-condition regression

## Their words

> wtf ig going on
>
> still fail , anyway we need replace this buggy tests with simpler and more reliable tests and demo i need to submit the hackathon now

## What changed

- Reduced the live model-backed demo to two bounded Claude Code `-p` calls: capture a duplicated project-wide pnpm decision and block `npm install`; then start a fresh Claude process and retrieve the decision. The second call is limited to read-only tools.
- Kept model-backed activity only where it demonstrates real learning and fresh-process retrieval. Scope, expiry, evidence drift, retries, secret handling, and failure paths remain covered by deterministic tests and the offline hook simulator.
- Fixed a real temporal-condition bug. The old implementation inspected a short trailing part of the whole prompt for negation, so extra instructions after “has not been merged” could hide the negative status and incorrectly expire a rule. Expiry now checks condition polarity in the same sentence/clause as the milestone.
- Added regression coverage for a long negative status update with trailing tool instructions, verifying the exact scoped Write is still denied; added a positive completion case with a later tool instruction to ensure expiry still works.
- Reduced the performance smoke test in the submission checker to 300 memories and five fresh-process samples. The separate benchmark utility remains configurable for larger investigations.
- Updated the submission review guide and demo documentation to describe the actual two-call live flow rather than the obsolete multi-session/multi-prompt runner.

## Validation performed

- Full unit and contract suite: 40 tests passed.
- Scenario contract: 30 scenarios map to 40 discovered test functions; all mappings passed.
- Offline hook simulation: 25 persisted-state assertions passed, including final fresh-process/task-scope context reload.
- Performance smoke test: 300 active memories, five fresh-process samples. On the latest run, end-to-end hook p95 was 638.3 ms while bare Python startup median was 655.3 ms (within startup measurement noise); in-process policy p95 was 12.0 ms, well within the 500 ms smoke-test budget. The benchmark now reports this as within startup noise instead of claiming a misleading zero-millisecond incremental cost.
- `./demo/run.sh --auto --dry-run`: passed and listed exactly two Claude calls without invoking Claude or consuming model usage.
- Python compilation and shell syntax checks passed.

## Not claimed

- The authenticated live DeepSeek/Claude two-call run has not been executed in this build environment.
- The native `claude plugin validate solution --strict` must still be run on the submission machine.
- A passing offline simulation does not prove that the installed Claude Code CLI dispatches hooks correctly on the user's machine; the two-call live run remains the final integration smoke test.

## Files changed

- `solution/runtime/recall.py`
- `solution/tests/test_recall.py`
- `demo/run.sh`
- `demo/verify-live.py`
- `demo/auto-settings.json`
- `demo/create-demo-project.sh`
- `demo/check.sh`
- `demo/benchmark.py`
- `demo/scenario-matrix.json`
- `demo/check-scenario-coverage.py`
- `solution/tests/test_demo_runner.py`
- `DEMO-HARNESS-UPDATE.md`
- `REVIEW_BEFORE_SUBMISSION.md`
- `demo/README.md`
- `demo/SCENARIOS.md`
- `demo/simulate-roundtrip.py`
- `demo/README.md`
- `demo/SCENARIOS.md`
- `README.md`
- `REVIEW_BEFORE_SUBMISSION.md`
- `DEMO-HARNESS-UPDATE.md`
- this work-log entry
