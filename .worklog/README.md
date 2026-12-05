# RecallGuard engineering journal

This directory is the development record for the RecallGuard hackathon entry. It is deliberately separate from RecallGuard's **runtime memory**, which is created inside a target repository at `.claude/recallguard/`.

The journal is written as an engineering record rather than a verbatim chat transcript. It captures the product objective, hypotheses, design choices, implementation evidence, validation results, and unresolved risks. It does not imply that a proposed experiment was run or that a local test proves Claude Code integration.

## How to read it

| Record                                             | Purpose                                                                   |
|----------------------------------------------------|---------------------------------------------------------------------------|
| `01-product-charter-and-acceptance-model`          | Problem framing, operating constraints, and observable success conditions |
| `02-research-synthesis-and-architecture-decisions` | Competing approaches, chosen architecture, and rejected complexity        |
| `03-implementation-record`                         | What is present in the codebase and how the runtime path works            |
| `04-validation-and-regression-evidence`            | Tests and checks actually executed, including what they do not prove      |
| `05-known-limitations-and-review-questions.md`     | Known limitations, failure modes, and owner review items                  |
| `06-next-experiments-and-demo-plan`                | A prioritized follow-on research and acceptance plan                      |

## Evidence labels

- **Implemented** — confirmed in the checked-out source.
- **Executed** — a command or test was run in the build environment.
- **Observed** — a result was directly seen in command output or code inspection.
- **Proposed** — a future change or experiment; not represented as shipped.
- **Unverified** — requires the real Claude Code runtime, another machine, or a human decision.

## Working principles

1. Attribute work accurately. The implementation was assembled in the build environment; the owner supplied the product direction and retains responsibility for final review and submission.
2. Keep design intent separate from implemented behaviour.
3. Preserve negative results and limitations. Do not turn a passing unit test into a claim of production readiness.
4. Do not store credentials, client data, private repository content, or personal identifiers in this journal.
5. Add dated records as the project changes. Do not rewrite history to make the process look more linear than it was.

## Product/runtime distinction

- `.worklog/` explains how RecallGuard was designed, built, tested, and reviewed for the hackathon.
- `.claude/recallguard/` is generated in a **target project at runtime** and stores that project's SQLite memory database, a concise generated `MEMORY.md` projection, and a `.gitignore`.

The runtime memory must not be copied into this development journal or committed with the plugin.
