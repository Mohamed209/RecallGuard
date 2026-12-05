# Optional offline preflight in the live demo runner

## Their words

> ok

## What I did

- I added an opt-in `--preflight` flag to `demo/run.sh`.
- With `--preflight`, the runner executes `demo/simulate-roundtrip.py` against its own disposable fixture before the two live Claude calls. It stops before model usage if the offline hook contract fails.
- In `--dry-run` mode, `--preflight` only prints what would run and does not execute the simulator.
- I kept the two live `claude -p` calls unchanged and did not run the simulator against the live project fixture.
- I updated the demo and main READMEs plus the scenario notes to document the new flag.
- I added a runner test for the `--preflight --dry-run` path.

## Validation performed

- `bash -n demo/run.sh` and Python compilation passed.
- `solution.tests.test_demo_runner`: 7 tests passed.
- Full unit suite: 41 tests passed.
- Scenario coverage: 30 scenarios mapped to 41 tests.
- `demo/run.sh --auto --dry-run --preflight` printed the preflight plan and the two live calls without starting Claude.
- `demo/simulate-roundtrip.py` passed again directly.

## Files changed

- `demo/run.sh`
- `solution/tests/test_demo_runner.py`
- `demo/README.md`
- `demo/SCENARIOS.md`
- `README.md`
- this work-log entry

## Where it stands

Done. The optional preflight path is implemented and tested offline. The two live Claude Code calls were not executed in this environment.
