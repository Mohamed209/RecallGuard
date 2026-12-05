# 04 — Validation and regression evidence

**Record type:** Test and verification report  
**Execution environment:** Build container; Python 3 and shell tooling available; Claude Code executable unavailable.

## Executed checks

| Check                                                                            | Result              | Evidence / interpretation                                     |
|----------------------------------------------------------------------------------|---------------------|---------------------------------------------------------------|
| `python3 -m unittest discover -s solution/tests -v`                              | **27 passed**       | All 27 standard-library unit tests passed in 5.404 seconds    |
| `python3 -m py_compile solution/scripts/recall.py solution/tests/test_recall.py` | **Passed**          | Python syntax/bytecode compilation completed without error    |
| `bash -n check try-plugin demo/run.sh demo/create-demo-project.sh`               | **Passed**          | Shell scripts parsed successfully                             |
| JSON parsing for plugin manifest, hook config, and marketplace manifest          | **Passed**          | All three files passed `python3 -m json.tool`                 |
| Starter `./check`                                                                | **0 FAIL / 2 WARN** | No secret scan or README failure; warnings are detailed below |

## Regression behaviours covered

The 27 unit tests include:

- strict folder-scope isolation and path-local override of a broader convention;
- duplicate merge and scope union semantics;
- explicit technology-choice supersession;
- temporary rule expiry only after a matching condition, including a future/negative mention guard;
- evidence-file change transitioning a memory to `needs_revalidation`;
- pre-tool denial for scoped file prohibitions and recognized package-manager violations;
- exact failed-command repeat suppression, successful clearing, and one-use retry behaviour;
- rejection of secrets and short credential assignments;
- exclusion of sensitive evidence paths;
- rejection of out-of-project paths and symlinked storage locations;
- fail-closed behaviour when the pre-tool memory store is unavailable;
- automatic capture of explicit package-manager instructions.

## Starter check warnings

1. **Native plugin validator not run:** the build container does not have the `claude` executable. Run `claude plugin validate solution` on the owner's machine.
2. **Work-log entries uncommitted:** this is expected in an uncommitted handoff artifact. Commit the selected `.worklog/` contents with the implementation after review.

The starter script reported **no FAILs** and scanned 23 repository files for its configured secret patterns.

## What these checks do not prove

- The Claude Code hook payloads and permission response are accepted by the exact CLI version used in judging.
- A clean-room run works with personal auto memory and personal settings removed.
- The gate blocks all indirect writes, shell aliases, wrapper scripts, generated code paths, or tools not named in the hook matcher.
- Secret detection is complete data-loss prevention. It is pattern-based defence-in-depth.
- Heuristic expiry and directive extraction generalize to unseen language or ambiguous statements.

## Acceptance status

**Locally verified:** deterministic unit-level behaviours, source syntax, shell syntax, JSON syntax, starter repository's static checks.  
**Not yet verified:** native Claude Code plugin validation and interactive clean-room acceptance run.
