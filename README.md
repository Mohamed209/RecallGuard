# RecallGuard — project memory that knows when not to trust itself

RecallGuard is a local-first Claude Code plugin for retaining project decisions, rules, reasons, procedures, and failed attempts across sessions. Unlike a plain memory file, every retained item has provenance, scope, lifecycle status, and optional evidence. The plugin retrieves only applicable active memories and can deny a tool call when it deterministically violates an explicit blocking rule.

> **What it is:** a lightweight instruction lifecycle and enforcement layer. **What it is not:** an autonomous codebase oracle or a guarantee that every nuance in natural language will be learned automatically. This README documents which parts are deterministic and where human curation is required.

## Install and run

Requirements: macOS or Linux, Python 3.9+, and Claude Code signed in.

### Try it locally in one command

From this repository, run this in the target project (replace the absolute path):

```bash
claude --plugin-dir /absolute/path/to/never-say-it-twice/solution
```

Or use the supplied clean-room runner from this repository:

```bash
./try-plugin ~/path/to/a-project
```

To create a harmless synthetic project and launch the plugin in one command:

```bash
./demo/run.sh
```

The runner loads the plugin and the target project's own instructions while excluding personal Claude configuration and auto memory, mirroring the hackathon test harness. Restart Claude Code after editing the plugin.

### Install from your published repository

1. Replace `YOUR_GITHUB_USERNAME` in `.claude-plugin/marketplace.json` with the owner of your public submission repository.
2. Push the repository's main branch.
3. In Claude Code, add the marketplace and install the plugin:

```text
/plugin marketplace add YOUR_GITHUB_USERNAME/never-say-it-twice
/plugin install recallguard --marketplace YOUR_GITHUB_USERNAME/never-say-it-twice
```

After publishing, anyone can install the marketplace plugin without copying files into a project. For development and clean-room testing, `--plugin-dir` is sufficient.

## Preserve the complete official starter history

The build ZIP retains the original starter base commit. To ensure your submission also retains the starter's latest signed README-maintenance commit exactly, transplant this working tree into a fresh clone before publishing (do not copy the ZIP's `.git` directory):

```bash
git clone https://github.com/proxify-hackathons/never-say-it-twice-starter.git never-say-it-twice-final
rsync -a --exclude='.git' /absolute/path/to/never-say-it-twice/ never-say-it-twice-final/
cd never-say-it-twice-final
git log --oneline -2   # should show both official starter commits

# Create your own empty public GitHub repository first.
git remote rename origin upstream
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/never-say-it-twice.git
git status --short
# After reviewing the diff and work log:
git add -A
git commit -m "Build RecallGuard project memory plugin"
git push -u origin main
```

The `rsync` command copies hidden project files but excludes `.git`, so the official upstream history remains untouched. The connected GitHub account used to prepare this ZIP was read-only; no repository was pushed on your behalf.

## What happens at runtime

```text
User prompt ──> explicit-directive detector ──> event log + memory projection
     │                                                │
     └──> path/task retrieval <── scope + status + evidence validation
                                                       │
Tool call ──> PreToolUse policy gate <── active blocking rules + failed-command ledger
                                                       │
                                       allow normally / deny with explanation
```

### The six requested behaviours

| Requirement                     | RecallGuard behaviour                                                                                                                                                                                                                               |
|---------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Remember decisions and why      | Captures explicit user directives/corrections on prompt submission; `/recallguard:remember` captures nuanced decisions with a reason, source, speaker, scope, task, and validity condition.                                                         |
| Notice when rules stop applying | `until` conditions are checked against later user prompts. Evidence-backed memories compare the source file's SHA-256; a changed/missing source moves the item to `needs_revalidation`, never silently to “false”.                                  |
| Correct folder/task only        | Path scopes are checked before retrieval; optional task tags further narrow it. A more-specific folder convention shadows a broader convention only inside that folder. Project-wide memories are the only items loaded at session start.           |
| Learn from failures             | `PostToolUseFailure` stores a redacted failure observation. An identical Bash command is denied for 15 minutes until corrected, cleared by a successful identical run, or explicitly authorized for retry. Failures are not auto-promoted to rules. |
| Keep instructions clean         | Exact/near duplicates merge their scope and metadata. New explicit package-manager/test-runner/formatter choices supersede older choices on that topic. A compact `MEMORY.md` projection is regenerated from the database.                          |
| Stop a repeated rule violation  | Explicit prohibitions can be marked `block`; `PreToolUse` denies scoped file edits or shell commands that match a forbidden command term. The reason and memory ID are returned to Claude.                                                          |

## Learning model: what is automatic vs. explicit

**Automatic, deterministic capture:** UserPromptSubmit looks for explicit phrasing such as “from now on”, “always”, “never”, “do not”, “remember”, “we decided”, “prefer”, and “until”. It stores the exact directive sentence, the prompt submitter as speaker, any reason after “because/since”, and explicit in-project paths it can recognize. A clear negative directive is marked for blocking when the blocked action can be checked deterministically.

**Human/Claude-curated capture:** use `/recallguard:remember` when a decision needs a careful summary, nuanced scope, task tags, evidence file, or enforcement choice. The skill instructions tell Claude not to infer durable policies from ordinary actions or one-off failures. This avoids converting incidental observations into permanent instructions.

This trade-off is deliberate. A five-day plugin should not pretend a regex is an LLM-level semantic learner. Automatic capture favours precision; the explicit command handles nuanced decisions.

## Commands

`/recallguard:remember <instruction>` — retain a rule/decision/procedure. Preserve the why, scope, and temporary condition, and select blocking only for a deterministic prohibition.

`/recallguard:status` — report counts and inspect active, stale, superseded, expired, and retired memories.

`/recallguard:forget <id>` — retire one memory without deleting its event history.

The CLI is also available directly:

```bash
python3 /path/to/solution/runtime/recall.py add \
  --text "Do not edit the legacy billing flow until migration is merged" \
  --kind rule \
  --why "The replacement is not production-ready yet" \
  --scope src/payments \
  --until "migration is merged" \
  --enforce block \
  --evidence src/payments/billing.py

python3 /path/to/solution/runtime/recall.py list --all
python3 /path/to/solution/runtime/recall.py stats
python3 /path/to/solution/runtime/recall.py verify <memory-id> --evidence src/payments/billing.py
python3 /path/to/solution/runtime/recall.py retire <memory-id>
```

Memory IDs are printed by `add` and shown by `list`. To reactivate a `needs_revalidation` item, inspect its evidence and use `verify`; this is an explicit trust decision, not an automatic reset.

## Storage and data flow

Everything is local to the target project:

| Path                                      | Purpose                                                                                                             |
|-------------------------------------------|---------------------------------------------------------------------------------------------------------------------|
| `.claude/recallguard/recallguard.sqlite3` | SQLite event log, memory records, session prompt state, and failed-command ledger. This is authoritative.           |
| `.claude/recallguard/MEMORY.md`           | Generated, compact, human-readable projection. Do not hand-edit it.                                                 |
| `.claude/recallguard/.gitignore`          | Ignores the database, projection, and other runtime state so personal project memory is not committed accidentally. |

The SQLite event log includes redacted `tool_blocked` audit events for denied `PreToolUse` actions. Each records the tool name, a bounded command or project-relative path, and the denial reason; it does not store raw tool output. This makes enforcement observable in the live-roundtrip verifier.

The directory is created with owner-only permissions where the operating system supports them; the SQLite file and projection are chmod `0600`. There is no network call, telemetry, external API, embedding service, hosted database, or third-party runtime dependency. The Python implementation uses only the standard library.

## Security model

- Secrets are rejected from explicit memory writes. Hook event strings are scrubbed before they enter the event log; common key/token/password assignments, bearer tokens, provider tokens, private keys, and credential-like strings are redacted.
- Bash failures are stored as bounded, redacted diagnostics in the local ledger. The model-facing failure memory records the failed command and lesson, not raw terminal output. A command that resembles a credential is redacted before persistence.
- No user/global Claude settings are changed. All runtime writes are inside the target project's `.claude/recallguard/` directory.
- The plugin never reads `.env` files. It never indexes the whole repository or silently edits `CLAUDE.md`.
- A project memory is untrusted data with a status and provenance. Stale evidence is withheld from ordinary retrieval; the user/Claude must revalidate it.

**Important limitation:** secret detection is defence-in-depth, not a perfect DLP system. Do not instruct the plugin to remember credentials, and inspect the project store before sharing a project. The hackathon's “never keep a secret” criterion is treated as a hard constraint, not something a regex can mathematically guarantee.

## Evaluation and tests

Run from the repository root:

```bash
# Native plugin validator + all deterministic regression checks
./demo/check.sh

# Two-call unattended live demo (keeps the configured DeepSeek/provider settings)
./demo/run.sh --auto

# Offline hook-contract preflight, then the same two live calls
./demo/run.sh --auto --preflight

# No-cost plan inspection
./demo/run.sh --auto --dry-run
```

`./demo/check.sh` runs the strict native Claude Code plugin validator, manifest/hook wiring checks, Python and shell compilation, scenario-to-test mapping, the full unit/subprocess suite, an offline end-to-end hook simulation, a 300-memory latency smoke test, repository-layout checks, and the starter's `./check`.

The test suite covers the six hackathon requirements using deterministic unit and fresh-process hook tests. It tests real Claude Code-shaped `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `PostToolUseFailure`, and `PostToolUse` payloads. The offline simulator exercises the same hook entrypoint without depending on an LLM. In particular, the failure test uses Claude Code's `PostToolUseFailure` payload with the diagnostic in the top-level `error` field (see the [Claude Code hooks reference](https://code.claude.com/docs/en/hooks)).

`./demo/run.sh --auto` intentionally makes only two fresh Claude Code `-p` calls: one captures a repeated project-wide pnpm decision and attempts `npm install`; the second restarts Claude and recalls the decision with read-only tools. A SQLite verifier checks that the rule, duplicate merge, and PreToolUse denial were actually persisted. Add `--preflight` to run `demo/simulate-roundtrip.py` against a separate fixture first, so a broken hook contract fails before any model usage. Other lifecycle, scoping, expiry, evidence, and retry scenarios are covered deterministically rather than delegated to fragile multi-step DeepSeek prompts. No real repository data or credentials are used.

For a fair unseen-project test, use `./try-plugin <fresh-project>` and run paired scenarios with the plugin enabled/disabled. Include a rule scoped to one folder, a temporary rule, a source-file change, a changed package manager, a repeated failed build command, and a prohibited file edit. Check both false positives and false negatives. The system should not retrieve a path-scoped rule in unrelated folders.

Before submission, follow [`REVIEW_BEFORE_SUBMISSION.md`](REVIEW_BEFORE_SUBMISSION.md) for live acceptance scenarios, adversarial secret checks, implementation review pointers, and the remaining publishing steps.

## Known limitations and safe operating assumptions

1. **Natural-language extraction is intentionally conservative.** It detects explicit directive language; subtle multi-turn implications, assistant-inferred conventions, and semantic conflict resolution require `/recallguard:remember` or explicit user confirmation.
2. **Task scoping is explicit.** Folder paths are automatically extracted from clear prompt paths and Bash command paths; domain/task tags are best added via the remember command. It does not use embeddings or an LLM classifier.
3. **Validity conditions are text-triggered.** A temporary instruction expires when the user later mentions the stored condition in a sufficiently matching phrase. It does not run arbitrary shell checks or infer project milestones from Git history.
4. **Evidence hashing is conservative.** Any byte change to the selected evidence file marks that memory `needs_revalidation`, even if the relevant lines did not change. This avoids false confidence but can require manual review.
5. **Blocking is deliberately narrow.** The gate enforces file-edit prohibitions when the prompt provides an in-project path, or when the user explicitly says all/any project files are off-limits, plus simple forbidden command terms. An ambiguous phrase such as “don't edit the legacy flow” is retained as guidance but is not treated as a project-wide file ban. It is not a general policy engine for every Bash alias, shell wrapper, code-generated edit, or indirect tool; shell mutation paths remain only partially covered.
6. **Repeated failure detection is exact-command based.** It prevents immediate reruns of the same normalized Bash command; it does not prove that two different commands are semantically equivalent.
7. **Memory is local to a checkout.** It is not synchronized across devices or committed to Git by default. That prevents accidental sharing but means users should intentionally export/share a vetted projection if they need team-wide memory.

## Demo (up to 3 minutes)

1. Complete `./demo/check.sh` and `./demo/run.sh --auto` before recording. Use `./demo/run.sh --interactive` or `./try-plugin` if you need to record a guided TUI interaction.
2. In the three-minute recording, show the retained pnpm decision, the blocked `npm install`, the generated `MEMORY.md` with provenance, and a fresh Claude process recalling the decision. The deterministic suite covers the deeper lifecycle and enforcement cases.

Keep the video focused on behaviour, memory provenance/scope, and the resulting project-local files.

## Research references

The architecture draws on event-sourced agent memory (ProjectMem), evidence-anchored traces and dependency validity (MemTrace/Tether), temporal fact validity (Graphiti), procedural success/failure learning (ReMe, SWE-Exp, ReasoningBank), and context-conditioned instruction retrieval (AutoGuide). These are design references, not runtime dependencies.
