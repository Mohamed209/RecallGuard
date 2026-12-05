"""Black-box tests for the command hook entrypoint using Claude Code event payloads.

These tests launch a fresh Python process for every hook invocation. They prove
that state is carried through the project's SQLite store exactly as it is
between hook subprocesses in Claude Code. They do not replace a live Claude
Code session; demo/run.sh covers that final integration step.
"""
from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "solution"
SCRIPT = PLUGIN / "runtime" / "recall.py"
HOOKS_JSON = PLUGIN / "hooks" / "hooks.json"


class HookRoundTripTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="recallguard-hook-roundtrip-")
        self.root = Path(self.temp.name)
        (self.root / ".git").mkdir()
        (self.root / "src" / "legacy").mkdir(parents=True)
        (self.root / "src" / "catalog").mkdir(parents=True)
        (self.root / "README.md").write_text("Synthetic RecallGuard integration fixture.\n", encoding="utf-8")
        self.session_id = "roundtrip-session"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def fire(self, event: str, **fields):
        payload = {
            "session_id": self.session_id,
            "transcript_path": str(self.root / "transcript.jsonl"),
            "cwd": str(self.root),
            "permission_mode": "default",
            "hook_event_name": event,
            **fields,
        }
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "hook"],
            cwd=self.root,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0, msg=f"{event} stderr: {proc.stderr}\nstdout: {proc.stdout}")
        if not proc.stdout.strip():
            return None
        try:
            return json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            self.fail(f"{event} returned non-JSON stdout: {proc.stdout!r}; stderr={proc.stderr!r}; {exc}")

    def db(self):
        path = self.root / ".claude" / "recallguard" / "recallguard.sqlite3"
        self.assertTrue(path.is_file(), "hook never created the project-local RecallGuard database")
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        return conn

    def test_actual_plugin_hooks_are_registered_and_resolve_to_plugin_root(self):
        config = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
        expected = {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure"}
        self.assertEqual(set(config["hooks"]), expected)
        for event, groups in config["hooks"].items():
            self.assertTrue(groups, event)
            for group in groups:
                self.assertTrue(group.get("matcher"), event)
                for handler in group["hooks"]:
                    self.assertEqual(handler["type"], "command")
                    self.assertIn("${CLAUDE_PLUGIN_ROOT}", handler["command"])
                    self.assertGreater(handler.get("timeout", 0), 0)
                    self.assertIn("runtime/recall.py", handler["command"])

    def test_full_subprocess_roundtrip_matches_claude_hook_payloads(self):
        # 1. SessionStart: command hook emits additional context JSON.
        startup = self.fire("SessionStart", source="startup", model="test-model")
        self.assertEqual(startup["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("No active project memories", startup["hookSpecificOutput"]["additionalContext"])

        # 2. UserPromptSubmit: explicit instruction is persisted and surfaced.
        prompt = "From now on, always use pnpm instead of npm in this project."
        submitted = self.fire("UserPromptSubmit", prompt=prompt)
        self.assertIn("Captured 1 explicit user instruction", submitted["hookSpecificOutput"]["additionalContext"])

        # 3. PreToolUse: policy decision uses Claude's real tool_input shape.
        blocked = self.fire(
            "PreToolUse",
            tool_name="Bash",
            tool_use_id="toolu-npm-block",
            tool_input={"command": "npm install", "description": "Install dependencies"},
        )
        blocked_output = blocked["hookSpecificOutput"]
        self.assertEqual(blocked_output["hookEventName"], "PreToolUse")
        self.assertEqual(blocked_output["permissionDecision"], "deny")
        self.assertIn("pnpm", blocked_output["permissionDecisionReason"].lower())

        # An approved command reaches the normal permission flow (no hook decision).
        self.assertIsNone(
            self.fire("PreToolUse", tool_name="Bash", tool_input={"command": "pnpm install"})
        )

        # 4. Path-specific directive only blocks the matching folder.
        path_prompt = "Do not edit src/legacy/ until the migration is merged."
        self.fire("UserPromptSubmit", prompt=path_prompt)
        legacy_block = self.fire(
            "PreToolUse",
            tool_name="Write",
            tool_input={"file_path": str(self.root / "src" / "legacy" / "blocked.txt"), "content": "no"},
        )
        self.assertEqual(legacy_block["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIsNone(
            self.fire(
                "PreToolUse",
                tool_name="Write",
                tool_input={"file_path": str(self.root / "src" / "catalog" / "allowed.txt"), "content": "yes"},
            )
        )

        # 5. PostToolUseFailure: Claude Code supplies top-level `error`, not `tool_response`.
        command = "python3 -c 'import recallguard_live_missing_module_2026'"
        failure_payload = {
            "tool_name": "Bash",
            "tool_use_id": "toolu-failed-1",
            "tool_input": {"command": command, "description": "Intentional missing-module fixture"},
            "error": "Exit code 1\nModuleNotFoundError: No module named 'recallguard_live_missing_module_2026'",
            "is_interrupt": False,
            "duration_ms": 20,
        }
        self.assertIsNone(self.fire("PostToolUseFailure", **failure_payload))
        repeated = self.fire("PreToolUse", tool_name="Bash", tool_input={"command": command})
        self.assertEqual(repeated["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("failed", repeated["hookSpecificOutput"]["permissionDecisionReason"].lower())

        # User explicitly grants one retry; the override is consumed by one tool call.
        self.fire("UserPromptSubmit", prompt="Retry the exact same command once.")
        self.assertIsNone(self.fire("PreToolUse", tool_name="Bash", tool_input={"command": command}))
        failure_payload["tool_use_id"] = "toolu-failed-2"
        self.assertIsNone(self.fire("PostToolUseFailure", **failure_payload))
        blocked_again = self.fire("PreToolUse", tool_name="Bash", tool_input={"command": command})
        self.assertEqual(blocked_again["hookSpecificOutput"]["permissionDecision"], "deny")

        # A second explicit one-shot retry, followed by PostToolUse, clears the failure ledger.
        self.fire("UserPromptSubmit", prompt="Retry the exact same command once after the fixture is prepared.")
        self.assertIsNone(self.fire("PreToolUse", tool_name="Bash", tool_input={"command": command}))
        self.assertIsNone(
            self.fire(
                "PostToolUse",
                tool_name="Bash",
                tool_use_id="toolu-success-1",
                tool_input={"command": command},
                tool_response={"stdout": "fixture import now succeeds", "stderr": "", "interrupted": False, "isImage": False},
                duration_ms=12,
            )
        )
        self.assertIsNone(self.fire("PreToolUse", tool_name="Bash", tool_input={"command": command}))

        # 6. SessionStart in a new process sees the memory persisted by earlier hook calls.
        resumed = self.fire("SessionStart", source="resume", model="test-model")
        self.assertIn("pnpm", resumed["hookSpecificOutput"]["additionalContext"].lower())

        # Audit trail records both denials and the actual top-level failure payload.
        with self.db() as conn:
            events = conn.execute("SELECT event_type,payload_json FROM events ORDER BY id").fetchall()
            event_types = [row["event_type"] for row in events]
            self.assertIn("tool_failure", event_types)
            self.assertIn("tool_success", event_types)
            self.assertGreaterEqual(event_types.count("tool_blocked"), 3)
            failure_rows = conn.execute("SELECT summary,cleared FROM failures WHERE command=?", (command,)).fetchall()
            self.assertEqual(len(failure_rows), 2)
            self.assertTrue(all(row["cleared"] == 1 for row in failure_rows))
            self.assertTrue(any("ModuleNotFoundError" in row["payload_json"] for row in events if row["event_type"] == "tool_failure"))
            self.assertTrue(any(row["event_type"] == "tool_blocked" and "npm install" in row["payload_json"] for row in events))
            self.assertTrue(any(row["event_type"] == "tool_blocked" and "src/legacy" in row["payload_json"] for row in events))
            self.assertTrue(any(row["event_type"] == "tool_blocked" and "python3 -c" in row["payload_json"] for row in events))



if __name__ == "__main__":
    unittest.main()
