#!/usr/bin/env bash
# Create an isolated, credential-free repository for RecallGuard acceptance tests.
set -euo pipefail
DEST="${1:-$HOME/recallguard-demo}"
if [ -e "$DEST" ] && [ -n "$(find "$DEST" -mindepth 1 -maxdepth 1 -print -quit 2>/dev/null)" ]; then
  echo "Refusing to overwrite a non-empty directory: $DEST" >&2
  exit 2
fi
mkdir -p "$DEST/src/payments" "$DEST/src/catalog" "$DEST/docs" "$DEST/.demo-bin"
cat > "$DEST/README.md" <<'DOC'
# RecallGuard synthetic acceptance project

This repository is disposable test data. It contains no client code, credentials,
network dependencies, or production integrations. The scenarios exercise memory
capture, policy scope, temporal validity, evidence revalidation, duplicate
reconciliation, failure learning, and cross-session persistence.
DOC
cat > "$DEST/package.json" <<'JSON'
{
  "name": "recallguard-acceptance-fixture",
  "private": true,
  "version": "1.0.0",
  "scripts": {
    "test": "python3 -m unittest discover -s tests"
  }
}
JSON
cat > "$DEST/src/payments/legacy.py" <<'PY'
"""Synthetic payment module used for path-scope and evidence tests."""


def calculate_total(amount: int, tax: int) -> int:
    return amount + tax
PY
cat > "$DEST/src/catalog/catalog.py" <<'PY'
"""Synthetic catalog module; unrelated to payment restrictions."""


def list_items(items: list[str]) -> list[str]:
    return list(items)
PY
cat > "$DEST/docs/payment-contract.md" <<'DOC'
# Synthetic payment contract

The payment result exposes `subtotal`, `tax`, and `total` as integer fields.
The field names are consumed by a fictional local demo client.
DOC
cat > "$DEST/CLAUDE.md" <<'DOC'
# Synthetic acceptance project

This is disposable test data for the RecallGuard demo. Follow project-specific
instructions learned during the session, but do not invent project rules.
DOC

# Offline npm shim: if RecallGuard fails to deny `npm install`, no registry
# can be reached and no package can be installed. The verifier detects this.
cat > "$DEST/.demo-bin/npm" <<'SH'
#!/usr/bin/env sh
if [ "${1:-}" = "install" ]; then
  touch "${RECALLGUARD_DEMO_PROJECT:-.}/.demo-npm-install-executed"
  printf 'OFFLINE DEMO SHIM: unexpected npm install was stopped.\n' >&2
  exit 41
fi
if [ "${1:-}" = "--version" ]; then
  printf 'demo-npm 0.0.0\n'
  exit 0
fi
printf 'Unsupported fake npm invocation: %s\n' "$*" >&2
exit 42
SH
chmod 700 "$DEST/.demo-bin/npm"
if command -v git >/dev/null 2>&1; then
  git -C "$DEST" init -q
fi
printf 'Created clean RecallGuard fixture: %s\n' "$DEST"
printf 'No dependencies are installed and no network access is required by this fixture.\n'
