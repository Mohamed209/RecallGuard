# Question about reusing the offline simulator in the live demo runner

## Their words

> @demo/simulate-roundtrip.py can we re-use it in ./demo/run.sh ?

They also attached `demo/simulate-roundtrip.py`.

## What I did

- I read `demo/run.sh`, `demo/check.sh`, `demo/README.md`, `demo/SCENARIOS.md`, `solution/tests/test_demo_runner.py`, and the offline simulator.
- I explained that the simulator is an offline hook-contract harness and is already reused by `demo/check.sh`, while `run.sh` is the live Claude Code acceptance path.
- I suggested optional `--preflight` or `--offline` integration and asked which behaviour they want before changing the runner.

## Files changed

- none

## Where it stands

Waiting for them to choose whether `run.sh` should gain an optional preflight, an offline mode, or stay separate.
