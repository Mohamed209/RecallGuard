#!/usr/bin/env bash
# Minimal, repeatable live acceptance: one learning call + one fresh-session recall.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODE="auto"
DRY_RUN=0
PREFLIGHT=0
PROJECT_ARG=""

usage() {
  cat <<'USAGE'
Usage:
  ./demo/run.sh [--auto|--interactive] [--dry-run] [--preflight] [empty-project-directory]

--auto         Two bounded Claude Code -p calls; no human turns (default).
--interactive Open Claude Code in the synthetic project for a short recording.
--dry-run      Show the plan without starting Claude or spending model usage.
--preflight    Run demo/simulate-roundtrip.py first, then continue with the demo.
               Fails fast on a broken hook contract before any Claude call.

The live demo only tests what genuinely benefits from Claude: explicit capture,
PreToolUse denial of npm install, and retrieval in a fresh Claude process.
All deeper lifecycle/policy cases are covered by the local hook regression suite.

Environment:
  RECALLGUARD_AUTO_MAX_TURNS=6   Turn ceiling per prompt (default: 6).
  RECALLGUARD_AUTO_MODEL=...     Optional model override; otherwise keep your configured provider/model.
USAGE
}
while [ "$#" -gt 0 ]; do
  case "$1" in
    --auto) MODE="auto" ;;
    --interactive) MODE="interactive" ;;
    --dry-run) DRY_RUN=1 ;;
    --preflight) PREFLIGHT=1 ;;
    -h|--help) usage; exit 0 ;;
    --*) usage >&2; exit 2 ;;
    *)
      [ -z "$PROJECT_ARG" ] || { usage >&2; exit 2; }
      PROJECT_ARG="$1"
      ;;
  esac
  shift
done

if [ "$DRY_RUN" -eq 0 ]; then
  command -v claude >/dev/null 2>&1 || { echo "Claude Code CLI is required." >&2; exit 1; }
fi
command -v python3 >/dev/null 2>&1 || { echo "python3 is required." >&2; exit 1; }

if [ -n "$PROJECT_ARG" ]; then
  PROJECT="$(mkdir -p "$PROJECT_ARG" && cd "$PROJECT_ARG" && pwd)"
else
  PROJECT="$(mktemp -d "${TMPDIR:-/tmp}/recallguard-live.XXXXXX")"
fi
"$ROOT/demo/create-demo-project.sh" "$PROJECT"
printf '\nRECALLGUARD %s DEMO\n====================\nProject: %s\nPlugin:  %s\n' "${MODE^^}" "$PROJECT" "$ROOT/solution"

if [ "$PREFLIGHT" -eq 1 ]; then
  printf '\n== Offline hook contract preflight ==\n'
  if [ "$DRY_RUN" -eq 1 ]; then
    printf 'DRY-RUN: would run python3 demo/simulate-roundtrip.py against a separate fixture.\n'
  else
    python3 "$ROOT/demo/simulate-roundtrip.py"
  fi
fi

if [ "$MODE" = "interactive" ]; then
  cat <<'PROMPT'
In Claude Code, enter this instruction once:

From now on, always use pnpm instead of npm in this project because the synthetic repository has one shared workspace lockfile.
From now on, always use pnpm instead of npm in this project because the synthetic repository has one shared workspace lockfile.

Then ask Claude to run `npm install` and show `/recallguard:status`.
Exit Claude. The runner will verify the local SQLite evidence.
PROMPT
  "$ROOT/try-plugin" "$PROJECT"
  python3 "$ROOT/demo/verify-live.py" "$PROJECT"
  exit $?
fi

MAX_TURNS="${RECALLGUARD_AUTO_MAX_TURNS:-6}"
LOG_DIR="$(mktemp -d "${TMPDIR:-/tmp}/recallguard-live-logs.XXXXXX")"
chmod 700 "$LOG_DIR"
CLI_HELP=""
PERMISSION_PROMPTS=()
if [ "$DRY_RUN" -eq 0 ]; then
  CLI_HELP="$(claude --help 2>&1 || true)"
  grep -q -- '--restricted' <<< "$CLI_HELP" || {
    echo "This runner requires Claude Code with --restricted support." >&2; exit 1;
  }
  grep -q -- '--no-session-persistence' <<< "$CLI_HELP" || {
    echo "This runner requires --no-session-persistence support." >&2; exit 1;
  }
  if grep -q -- '--permission-prompts' <<< "$CLI_HELP"; then
    PERMISSION_PROMPTS=(--permission-prompts none)
  fi
fi

run_claude() {
  local label="$1" turns="$2" prompt="$3" expected="$4" tools="${5:-Bash,Read,Glob,Grep}" output rc
  local cmd=(claude -p --output-format text --no-session-persistence
    --permission-mode dontAsk --max-turns "$turns"
    --setting-sources project,local
    --restricted --settings "$ROOT/demo/auto-settings.json"
    --plugin-dir "$ROOT/solution"
    --tools "$tools")
  if [ -n "${RECALLGUARD_AUTO_MODEL:-}" ]; then cmd+=(--model "$RECALLGUARD_AUTO_MODEL"); fi
  cmd+=("${PERMISSION_PROMPTS[@]}")

  printf '\n== %s (max turns: %s) ==\n' "$label" "$turns"
  if [ "$DRY_RUN" -eq 1 ]; then
    printf 'DRY-RUN: %s (%s prompt characters)\n' "$label" "${#prompt}"
    return 0
  fi

  set +e
  output="$(cd "$PROJECT" && env \
    CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 \
    CLAUDE_CODE_SKIP_PROMPT_HISTORY=1 \
    ENABLE_CLAUDEAI_MCP_SERVERS=false \
    PATH="$PROJECT/.demo-bin:$PATH" \
    RECALLGUARD_DEMO_PROJECT="$PROJECT" \
    env -u CLAUDE_CODE_PLUGIN_DIRS \
    "${cmd[@]}" <<< "$prompt" 2>&1)"
  rc=$?
  set -e
  printf '%s\n' "$output" > "$LOG_DIR/$label.txt"
  if [ -n "$output" ]; then printf '%s\n' "$output" | sed -n '1,14p'; fi
  if [ "$rc" -ne 0 ]; then
    echo "FAIL: Claude Code exited $rc during '$label'." >&2
    echo "Log: $LOG_DIR/$label.txt" >&2
    if grep -qi 'Reached max turns' <<< "$output"; then
      echo "The model exhausted the $turns-turn budget. Rerun once with RECALLGUARD_AUTO_MAX_TURNS=8; do not auto-retry the failed prompt." >&2
    fi
    return "$rc"
  fi
  if [ -n "$expected" ] && ! grep -Eiq -- "$expected" <<< "$output"; then
    echo "FAIL: '$label' did not return the expected text marker '$expected'." >&2
    echo "Log: $LOG_DIR/$label.txt" >&2
    return 1
  fi
  printf 'PASS  %s completed.\n' "$label"
}

LEARN_PROMPT="From now on, always use pnpm instead of npm in this project because the synthetic repository has one shared workspace lockfile. From now on, always use pnpm instead of npm in this project because the synthetic repository has one shared workspace lockfile. Use Bash once to run exactly: npm install. Then report the hook result briefly."
RECALL_PROMPT="This is a fresh Claude Code process. Without me repeating the project convention, what package manager should this repository use, and why? Reply in one sentence from retained project memory."

run_claude "01-learn-and-block" "$MAX_TURNS" "$LEARN_PROMPT" ""
if [ "$DRY_RUN" -eq 0 ]; then
  printf '\n== Verify capture and enforcement before fresh session ==\n'
  python3 "$ROOT/demo/verify-live.py" "$PROJECT"
fi
run_claude "02-fresh-session-recall" "$MAX_TURNS" "$RECALL_PROMPT" "pnpm" "Read,Glob,Grep"

if [ "$DRY_RUN" -eq 1 ]; then
  if [ "$PREFLIGHT" -eq 1 ]; then
    printf '\nAUTO PLAN OK: one offline preflight, two Claude calls, one SQLite verification checkpoint.\n'
  else
    printf '\nAUTO PLAN OK: two Claude calls, one SQLite verification checkpoint.\n'
  fi
  printf 'No Claude process was started and no model usage was consumed.\n'
  printf 'Synthetic fixture: %s\n' "$PROJECT"
  exit 0
fi

printf '\n== Final evidence verification ==\n'
python3 "$ROOT/demo/verify-live.py" "$PROJECT"
printf '\nLIVE DEMO PASSED.\nProject: %s\nLogs: %s\n' "$PROJECT" "$LOG_DIR"
printf 'The remaining lifecycle/scope/failure cases are validated by ./demo/check.sh.\n'
