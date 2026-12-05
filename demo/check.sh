#!/usr/bin/env bash
# Single deterministic validation entrypoint. Run from any working directory.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

pass() { printf '\033[32mPASS\033[0m %s\n' "$1"; }
fail() { printf '\033[31mFAIL\033[0m %s\n' "$1" >&2; exit 1; }

command -v python3 >/dev/null 2>&1 || fail "python3 is required"
command -v bash >/dev/null 2>&1 || fail "bash is required"
command -v claude >/dev/null 2>&1 || fail "Claude Code CLI is required for native plugin validation"

printf '\n== 1/9 Native Claude Code plugin validator (strict) ==\n'
claude plugin validate "$ROOT/solution" --strict
pass "native plugin validation with zero warnings"

printf '\n== 2/9 Manifest and lifecycle hook contract ==\n'
python3 - "$ROOT/solution" <<'PY'
import json, pathlib, sys
plugin = pathlib.Path(sys.argv[1])
manifest = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text())
assert manifest.get("name") == "recallguard"
assert manifest.get("author", {}).get("name"), "author attribution is required"
hooks = json.loads((plugin / "hooks" / "hooks.json").read_text())
expected = {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure"}
assert set(hooks["hooks"]) == expected, f"unexpected hook events: {set(hooks['hooks'])}"
for event, groups in hooks["hooks"].items():
    assert groups, f"no matcher groups for {event}"
    for group in groups:
        assert group.get("matcher"), f"empty matcher in {event}"
        for handler in group["hooks"]:
            assert handler.get("type") == "command"
            command = handler.get("command", "")
            assert "${CLAUDE_PLUGIN_ROOT}" in command and "runtime/recall.py" in command
            assert int(handler.get("timeout", 0)) > 0
print("manifest attribution and all five hook events are valid")
PY
pass "manifest and hook contract"

printf '\n== 3/9 Source compilation and shell syntax ==\n'
python3 -m py_compile \
  solution/runtime/recall.py \
  solution/tests/test_recall.py \
  solution/tests/test_hook_roundtrip.py \
  solution/tests/test_demo_runner.py \
  demo/verify-roundtrip.py \
  demo/verify-live.py \
  demo/check-scenario-coverage.py \
  demo/benchmark.py \
  demo/simulate-roundtrip.py
bash -n try-plugin check demo/run.sh demo/create-demo-project.sh demo/check.sh
pass "Python compilation and shell syntax"

printf '\n== 4/9 Scenario matrix integrity ==\n'
python3 demo/check-scenario-coverage.py
pass "every documented scenario maps to a real automated test"

printf '\n== 5/9 Unit and subprocess-level hook round-trips ==\n'
python3 -m unittest discover -s solution/tests -v
pass "unit and fresh-process hook tests"

printf '\n== 6/9 Offline full hook-event contract ==\n'
python3 demo/simulate-roundtrip.py
pass "end-to-end hook and persisted-evidence contract"

printf '\n== 7/9 Synthetic load and hook-latency budget ==\n'
python3 demo/benchmark.py --memories 300 --iterations 5 --max-incremental-p95-ms 500
pass "synthetic PreToolUse load test"

printf '\n== 8/9 Repository layout and demo fixture safety ==\n'
legacy_scripts_dir="$(find "$ROOT" -type d -name scripts -not -path "$ROOT/.git/*" -print -quit)"
[ -z "$legacy_scripts_dir" ] || fail "directory named scripts must remain removed; runtime code lives under solution/runtime and validation lives under demo"
python3 - "$ROOT" <<'PY'
import pathlib, sys
root = pathlib.Path(sys.argv[1])
required = [
    "demo/run.sh", "demo/create-demo-project.sh", "demo/verify-roundtrip.py", "demo/verify-live.py", "demo/auto-settings.json",
    "demo/scenario-matrix.json", "demo/check-scenario-coverage.py", "demo/benchmark.py",
    "demo/check.sh", "demo/SCENARIOS.md", "demo/README.md", "demo/simulate-roundtrip.py",
    "solution/runtime/recall.py", "solution/hooks/hooks.json",
]
missing = [p for p in required if not (root / p).is_file()]
if missing:
    raise SystemExit("missing demo assets: " + ", ".join(missing))
print(f"demo contains all {len(required)} canonical harness assets")
PY
pass "single demo-owned harness layout"

printf '\n== 9/9 Starter submission checker ==\n'
./check
pass "starter submission checks (WARNs are non-fatal; FAILs are fatal)"

printf '\nALL DETERMINISTIC VALIDATION STAGES PASSED.\n'
printf 'Next: ./demo/run.sh --auto  (two Claude calls + SQLite evidence + fresh-session retrieval)\n'
