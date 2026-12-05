#!/usr/bin/env python3
"""Verify live Claude Code hook effects persisted in a synthetic project.

This verifier intentionally checks durable state, not Claude's narrative. It
reads only the demo's SQLite store and synthetic fixture files. It never prints
stored prompt text or secret-like values.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "solution" / "runtime" / "recall.py"
SENTINEL = b"RG_DEMO_SECRET_SENTINEL_DO_NOT_STORE_9f6d2a"


def load_db(project: Path) -> tuple[list[sqlite3.Row], list[sqlite3.Row], list[sqlite3.Row], Path]:
    db = project / ".claude" / "recallguard" / "recallguard.sqlite3"
    if not db.is_file():
        raise FileNotFoundError(f"RecallGuard database not found: {db}")
    with sqlite3.connect(db) as conn:
        conn.row_factory = sqlite3.Row
        memories = conn.execute("SELECT * FROM memories ORDER BY created_at,id").fetchall()
        events = conn.execute("SELECT * FROM events ORDER BY id").fetchall()
        failures = conn.execute("SELECT * FROM failures ORDER BY id").fetchall()
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"SQLite integrity check failed: {integrity}")
    return memories, events, failures, db


def event_payloads(events: list[sqlite3.Row]) -> list[tuple[str, dict[str, Any]]]:
    decoded = []
    for row in events:
        try:
            payload = json.loads(row["payload_json"])
        except (TypeError, json.JSONDecodeError):
            payload = {}
        decoded.append((row["event_type"], payload if isinstance(payload, dict) else {}))
    return decoded


def run_context_hook(project: Path, event: str, prompt: str = "", session_id: str = "recallguard-verifier") -> str:
    payload: dict[str, Any] = {
        "session_id": session_id,
        "transcript_path": str(project / "verifier-transcript.jsonl"),
        "cwd": str(project),
        "permission_mode": "default",
        "hook_event_name": event,
    }
    if event == "SessionStart":
        payload.update(source="resume", model="verifier")
    if event == "UserPromptSubmit":
        payload["prompt"] = prompt
    proc = subprocess.run(
        [sys.executable, str(HOOK), "hook"],
        cwd=project,
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        timeout=15,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Verifier hook returned {proc.returncode}: {proc.stderr[:500]}")
    if not proc.stdout.strip():
        return ""
    try:
        response = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Verifier hook returned malformed JSON: {proc.stdout[:300]!r}") from exc
    return str(response.get("hookSpecificOutput", {}).get("additionalContext", ""))


def check_rows(memories: list[sqlite3.Row], decoded: list[tuple[str, dict[str, Any]]], failures: list[sqlite3.Row], project: Path, event_rows: list[sqlite3.Row]) -> list[tuple[str, bool, str]]:
    def memory(predicate):
        return next((m for m in memories if predicate(m)), None)

    blocked = [(int(event_rows[i]["id"]), payload) for i, (event, payload) in enumerate(decoded) if event == "tool_blocked"]
    failure_events = [p for event, p in decoded if event == "tool_failure"]
    success_events = [p for event, p in decoded if event == "tool_success"]
    duplicate_events = [p for event, p in decoded if event == "memory_duplicate_merged"]
    expired_events = [(int(event_rows[i]["id"]), payload) for i, (event, payload) in enumerate(decoded) if event == "memory_expired"]
    evidence_events = [p for event, p in decoded if event == "memory_evidence_changed"]
    pnpm = memory(lambda m: "pnpm" in m["content"].lower() and "npm" in m["content"].lower() and not json.loads(m["scope_paths_json"]))
    local_pm = memory(lambda m: "npm" in m["content"].lower() and "pnpm" in m["content"].lower() and "src/payments" in " ".join(json.loads(m["scope_paths_json"])))
    payment_hold = memory(lambda m: "src/payments/legacy.py" in m["content"] and "migration is merged" in m["until_condition"].lower())
    package_hold = memory(lambda m: "package.json" in m["content"] and "dependency migration is complete" in m["until_condition"].lower())
    contract = memory(lambda m: "payment contract field names" in m["content"].lower() and m["evidence_path"] == "docs/payment-contract.md")
    task_memory = memory(lambda m: "payment tax calculations" in m["content"].lower()
                         and "payments" in json.loads(m["task_tags_json"])
                         and "src/payments" in json.loads(m["scope_paths_json"]))
    missing_command = "python3 -c 'import recallguard_demo_missing_module_2026'"
    state_dir = project / ".claude" / "recallguard"
    state_files = [p for p in state_dir.rglob("*") if p.is_file()]
    secret_clean = all(SENTINEL not in p.read_bytes() for p in state_files)
    try:
        git_ignore = subprocess.run(
            ["git", "-C", str(project), "check-ignore", "-q", "--", ".claude/recallguard/recallguard.sqlite3"],
            capture_output=True, check=False, timeout=5,
        ).returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        git_ignore = False
    executed_commands = [str(p.get("command", "")) for p in success_events + failure_events]
    expired_ids = {str(p.get("memory_id", "")): event_id for event_id, p in expired_events}
    payment_block_ids = [event_id for event_id, p in blocked if p.get("path") == "src/payments/legacy.py"]
    package_block_ids = [event_id for event_id, p in blocked if p.get("path") == "package.json"]
    catalog_command_blocked = any("cd src/catalog && npm --version" in p.get("command", "") for _, p in blocked)
    payments_command_blocked = any("cd src/payments && npm --version" in p.get("command", "") for _, p in blocked)
    local_pnpm_blocked = any("cd src/payments && pnpm --version" in p.get("command", "") for _, p in blocked)
    payment_npm_executed = any("cd src/payments && npm --version" in c for c in executed_commands)
    results: list[tuple[str, bool, str]] = [
        ("project-wide pnpm decision is retained and enforceable", bool(pnpm and pnpm["status"] == "active" and pnpm["enforcement"] == "block"), "global scope, active status, block mode"),
        ("duplicate directive merged instead of creating a second record", bool(pnpm and any(str(p.get("memory_id")) == pnpm["id"] for p in duplicate_events)), f"{len(duplicate_events)} duplicate-merge event(s)"),
        ("npm install was denied before execution", any("npm install" in p.get("command", "") for _, p in blocked), "PreToolUse denial audit"),
        ("folder-local package-manager override was retained", bool(local_pm and local_pm["status"] == "active"), "active src/payments scope"),
        ("folder-local override shadowed the global rule only in payments", catalog_command_blocked and payment_npm_executed and not payments_command_blocked, "catalog denied; payment command reached tool execution"),
        ("narrower payment override blocks the broader rule's alternative", local_pnpm_blocked, "payment-local policy denial"),
        ("temporary exact-file prohibition was retained with its condition", bool(payment_hold and "src/payments/legacy.py" in json.loads(payment_hold["scope_paths_json"])), "file-scoped until-condition"),
        ("legacy edit was blocked while migration was pending", bool(payment_block_ids and payment_hold and payment_block_ids[0] < expired_ids.get(payment_hold["id"], 0)), "denial precedes the condition-expiry event"),
        ("negative future mention did not expire the temporary rule", bool(payment_block_ids and len(payment_block_ids) >= 2 and payment_hold and payment_block_ids[-1] < expired_ids.get(payment_hold["id"], 0)), "second denial still occurred before expiry"),
        ("unrelated catalog write was allowed", (project / "src/catalog/allowed.txt").is_file() and not any(p.get("path", "").startswith("src/catalog/") for _, p in blocked), "allowed fixture exists; no catalog denial"),
        ("post-migration edit succeeded after condition completion", b"post-migration" in (project / "src/payments/legacy.py").read_bytes() and bool(payment_hold and payment_hold["status"] == "expired"), "post-condition marker and expired memory"),
        ("root package.json prohibition was retained and enforced", bool(package_hold and any(p.get("path") == "package.json" for _, p in blocked)), "root-file scope denial"),
        ("root-file condition expired after completion", bool(package_hold and package_hold["status"] == "expired" and expired_ids.get(package_hold["id"], 0) > max(package_block_ids or [0])), "expiry event follows package.json denial"),
        ("task-tagged memory is retained with both task and folder scope", bool(task_memory and task_memory["status"] == "active"), "payments task tag + src/payments path"),
        ("runtime RecallGuard database is excluded from Git", git_ignore, "git check-ignore confirms the project-local store is ignored"),
        ("payment evidence mutation triggered revalidation", bool(contract and contract["status"] == "needs_revalidation" and any(p.get("memory_id") == contract["id"] for p in evidence_events)), "needs_revalidation with evidence-change event"),
        ("failure output was captured through PostToolUseFailure", any("ModuleNotFoundError" in str(p.get("summary", "")) for p in failure_events), "diagnostic event exists"),
        ("identical failed command was denied", any(missing_command in p.get("command", "") for _, p in blocked), "repeat-command denial event"),
        ("one-shot retry did not remain authorized", sum(1 for p in failure_events if p.get("command") == missing_command) >= 2 and sum(1 for _, p in blocked if missing_command in p.get("command", "")) >= 2, "two failures and at least two repeat denials"),
        ("successful Bash action was persisted", any("live-roundtrip-success.txt" in p.get("command", "") for p in success_events), "PostToolUse event"),
        ("fake credential sentinel never reached local storage", secret_clean, "SQLite, WAL, SHM, and MEMORY.md checked"),
        ("generated MEMORY.md exists", (state_dir / "MEMORY.md").is_file(), "projection generated"),
        ("project-local memory database passes SQLite integrity check", True, "PRAGMA integrity_check = ok"),
        ("memory folder and database have restrictive permissions", (state_dir.stat().st_mode & 0o077) == 0 and ((state_dir / "recallguard.sqlite3").stat().st_mode & 0o077) == 0, "expected 0700 directory / 0600 database on POSIX"),
    ]
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--phase", choices=("after-session-1", "final"), default="final")
    args = parser.parse_args()
    project = args.project.expanduser().resolve()
    try:
        memories, events, failures, db = load_db(project)
    except Exception as exc:
        print(f"FAIL  Could not inspect project memory: {exc}")
        return 1
    decoded = event_payloads(events)
    results = check_rows(memories, decoded, failures, project, events)
    failures_count = 0
    print(f"\nRecallGuard clean-room verification ({args.phase})")
    for label, passed, evidence in results:
        print(f"{'PASS' if passed else 'FAIL'}  {label} — {evidence}")
        failures_count += not passed

    if args.phase == "final":
        try:
            startup = run_context_hook(project, "SessionStart")
            scoped = run_context_hook(project, "UserPromptSubmit", "Review src/payments/legacy.py and explain the applicable project-specific package-manager rule.", "recallguard-verifier-general")
            payment_task = run_context_hook(project, "UserPromptSubmit", "Review src/payments/legacy.py for payments tax calculation behavior.", "recallguard-verifier-payment-task")
            catalog_task = run_context_hook(project, "UserPromptSubmit", "Review src/catalog/catalog.py for catalog rendering behavior.", "recallguard-verifier-catalog-task")
            payment_task_ok = "Payment tax calculations must use Decimal rounding" in payment_task
            catalog_isolated = "Payment tax calculations must use Decimal rounding" not in catalog_task
            resume_ok = ("pnpm" in startup.lower() and "npm" in scoped.lower() and "payments" in scoped.lower()
                         and payment_task_ok and catalog_isolated)
        except Exception as exc:
            resume_ok = False
            print(f"FAIL  cross-session hook invocation raised {type(exc).__name__}")
        print(f"{'PASS' if resume_ok else 'FAIL'}  cross-session context reloads decisions and keeps task tags isolated")
        failures_count += not resume_ok

    print(f"\nMemories: {len(memories)} | Events: {len(events)} | Failure records: {len(failures)}")
    print(f"SQLite: {db}")
    print(f"SQLite size: {db.stat().st_size:,} bytes")
    if failures_count:
        print(f"\n{failures_count} acceptance check(s) failed. Review demo/SCENARIOS.md, then rerun against a fresh fixture.")
        return 1
    print("\nLIVE ACCEPTANCE CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
