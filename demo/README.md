# RecallGuard demo and validation

The demo has two clearly separated parts: a tiny live Claude demonstration and
a broader deterministic regression suite. DeepSeek/Claude is used only where a
real language-model interaction adds value. Scope, expiration, evidence drift,
retry handling, and hook payloads are tested directly against the real Python
hook entrypoint without asking the model to perform artificial sequences.

## Live demo: two Claude calls

```bash
./demo/run.sh --auto
# Review the plan without starting Claude or spending model usage:
./demo/run.sh --auto --dry-run
# Run the offline hook-contract replay first, then the two live calls:
./demo/run.sh --auto --preflight
```

The runner creates a fresh synthetic project and makes exactly two bounded
`claude -p` calls:

1. A single user prompt repeats one explicit project-wide pnpm decision, then
   asks Claude to run `npm install`. RecallGuard must capture/merge the decision
   and deny the Bash tool call. A local offline npm shim prevents a real package
   installation if the hook ever fails. A SQLite verifier checks the active
   memory, provenance, duplicate-merge event, denial audit, and absence of the
   shim's escape marker.
2. A new Claude process asks what package manager the project uses and why.
   Its answer must contain `pnpm`, demonstrating retrieval across processes.

`--preflight` reuses `demo/simulate-roundtrip.py` before either live call. It
runs against its own disposable fixture, so it does not mutate the live project,
and it stops the runner before any model usage if the hook contract regresses.
It does not replace the live calls: only those exercise the installed Claude Code
CLI and cross-process recall.

The runner preserves the provider/model already configured in your shell,
including an Anthropic-compatible DeepSeek endpoint. `RECALLGUARD_AUTO_MODEL`
can optionally override the model; `RECALLGUARD_AUTO_MAX_TURNS` adjusts the
per-call ceiling. It uses `--restricted`, `dontAsk`, a narrow tool allowlist,
`--no-session-persistence`, and the plugin's real hooks. It never uses
`--dangerously-skip-permissions` or `--bare`.

`./demo/run.sh --interactive` opens the same synthetic fixture in a normal
Claude Code TUI for screen recording or manual diagnosis.

## Deterministic regression suite

```bash
./demo/check.sh
```

This runs the native strict plugin validator, manifest/hook wiring checks,
Python and shell compilation, scenario-to-test mapping, the unit suite,
fresh-process hook round-trips, an offline end-to-end replay, a 300-memory
latency smoke test (five fresh-process samples), repository-layout checks, and the starter submission check.

The regression suite directly tests the six hackathon jobs: durable memory and
provenance; condition/evidence invalidation; path and task scope; failure
learning and one-shot retries; deduplication/supersession; and `PreToolUse`
enforcement. These cases do not depend on DeepSeek deciding to attempt a
prohibited action. The offline simulator sends Claude Code-shaped events to
`solution/runtime/recall.py hook` in fresh processes and verifies persisted
SQLite state.

## Safety

The synthetic project contains only fake Python files and package metadata. No
network call or dependency installation is required. The fake `npm` shim exits
locally and writes `.demo-npm-install-executed` if the guard misses the command;
the verifier treats that marker as a hard failure. The example prompts contain
no real secrets. Keep the printed temporary project directory for inspection.

The live demo intentionally demonstrates one high-confidence path rather than
trying to make a small model execute every edge case. The deterministic suite
provides the breadth. A passing offline test is not a substitute for running
`./demo/run.sh --auto` on the submission machine with its actual signed-in
Claude Code CLI and configured model provider.
