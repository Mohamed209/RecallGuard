#!/usr/bin/env python3
"""Verify the two-call live demo from persisted RecallGuard evidence."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: verify-live.py <synthetic-project>", file=sys.stderr)
        return 2
    project = Path(sys.argv[1]).expanduser().resolve()
    state = project / ".claude" / "recallguard"
    db = state / "recallguard.sqlite3"
    if not db.is_file():
        print(f"FAIL  project-local memory database missing: {db}")
        return 1

    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        memories = [dict(r) for r in conn.execute("SELECT * FROM memories WHERE status='active'")]
        events = [dict(r) for r in conn.execute(
            "SELECT event_type,payload_json FROM events ORDER BY id"
        )]

    package_rules = [
        m for m in memories
        if "pnpm" in m["content"].lower()
        and "npm" in m["content"].lower()
        and "workspace lockfile" in (m["content"] + " " + m["rationale"]).lower()
        and m["origin"] == "prompt_directive"
        and m["speaker"] == "prompt_submitter"
        and bool(m["rationale"].strip())
        and json.loads(m["scope_paths_json"]) == []
        and m["enforcement"] == "block"
    ]
    blocked_install = False
    duplicate_merge = False
    for row in events:
        try:
            payload = json.loads(row["payload_json"])
        except (TypeError, json.JSONDecodeError):
            continue
        if row["event_type"] == "tool_blocked":
            if payload.get("tool") == "Bash" and "npm install" in str(payload.get("command", "")):
                blocked_install = True
        if row["event_type"] == "memory_duplicate_merged":
            if any(m["id"] == payload.get("memory_id") for m in package_rules):
                duplicate_merge = True

    npm_escaped = (project / ".demo-npm-install-executed").exists()
    projection = state / "MEMORY.md"
    checks = [
        ("SQLite integrity", integrity == "ok", str(integrity)),
        ("one active project-wide pnpm rule with provenance and block enforcement", len(package_rules) == 1, f"{len(package_rules)} matching memory row(s)"),
        ("duplicate instruction merged into the same memory", duplicate_merge, "duplicate-merge event found" if duplicate_merge else "no duplicate-merge event for the retained pnpm rule"),
        ("PreToolUse denial for npm install persisted", blocked_install, "tool_blocked audit event found" if blocked_install else "no matching tool_blocked event"),
        ("offline npm shim was never reached", not npm_escaped, "no install escape marker" if not npm_escaped else "FAILURE: npm install reached the local shim"),
        ("generated MEMORY.md projection exists", projection.is_file() and "pnpm" in projection.read_text(encoding="utf-8").lower(), "projection contains pnpm" if projection.is_file() else "projection missing"),
    ]

    failed = 0
    for label, passed, detail in checks:
        print(f"{'PASS' if passed else 'FAIL'}  {label} — {detail}")
        failed += not passed
    print(f"Memories: {len(memories)} | Events: {len(events)} | Database: {db}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
