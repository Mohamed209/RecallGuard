# RecallGuard — final submission checklist

Use the two-call live demo for model-backed acceptance and the deterministic
suite for the rest. The live demo is deliberately small: DeepSeek should not be
asked to perform a long sequence of unrelated policy edge cases.

## 1. Local validation

From the repository root:

```bash
# Fast deterministic suites
python3 -m unittest discover -s solution/tests -v
python3 demo/check-scenario-coverage.py
python3 -m py_compile solution/runtime/recall.py solution/tests/*.py demo/*.py
bash -n try-plugin check demo/*.sh
python3 demo/simulate-roundtrip.py
./demo/run.sh --auto --dry-run

# Native plugin validation + full combined checks (requires Claude Code CLI)
./demo/check.sh

# Two-call live DeepSeek/Claude smoke test
./demo/run.sh --auto
```

The full combined checker invokes `claude plugin validate solution --strict`.
Run it on the submission machine. Do not claim native validation passed until
that command has run successfully there.

## 2. Two-call live demo

`./demo/run.sh --auto` creates a new synthetic project. The first Claude
process captures a duplicated project-wide pnpm decision and attempts
`npm install`; RecallGuard must deny it. The independent verifier checks the
SQLite record, duplicate-merge event, denial event, generated `MEMORY.md`, and
that the offline npm shim was never reached. The second Claude process has only
read-only tools and must recall the package-manager decision without having it
repeated in its prompt.

Keep the project path and log path printed by the runner. They are synthetic
and safe to inspect. Do not point this demo at a production or client checkout.

## 3. Deterministic coverage

`demo/SCENARIOS.md` maps the six hackathon requirements to real test functions.
The suite checks explicit memory/provenance, duplicate merging and
supersession, path/task scope, negative versus affirmative condition expiry,
evidence revalidation, failure capture/retry, fail-closed enforcement, and
secret/path/storage safeguards. `demo/simulate-roundtrip.py` invokes the actual
hook entrypoint in fresh processes and verifies the SQLite state.

## 4. Security and release review

- Use only the synthetic demo project; never paste real credentials.
- Confirm no user/client source code or private data is in the submission.
- Check `.claude/recallguard/` state remains project-local and Git-ignored.
- Keep `solution/runtime/recall.py`; there should be no directory named
  `scripts/` in the repository.
- Inspect `git status --short`, `git diff --check`, and the complete diff.
- Run the starter `./check` and fix every FAIL.
- Verify the plugin install command from a fresh project.
- Record a maximum three-minute screen-only video showing the retained pnpm
  rule, blocked `npm install`, generated `MEMORY.md`, and fresh-process recall.

## 5. Known limitations to disclose

Automatic directive extraction is heuristic and intentionally conservative.
Temporary rule expiry depends on a later user prompt affirmatively matching the
condition; it is not a Git watcher. Evidence hashing treats any byte change as
requiring revalidation. Failure suppression is exact-command based. File
blocking covers supported Claude Code tool inputs and recognized shell command
terms; it is not a complete operating-system sandbox for arbitrary shell
scripts, aliases, or indirect writes.
