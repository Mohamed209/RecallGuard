"""Small contract tests for the two-call DeepSeek-friendly live demo."""
from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "demo" / "run.sh"
SETTINGS = ROOT / "demo" / "auto-settings.json"
FIXTURE = ROOT / "demo" / "create-demo-project.sh"
VERIFY = ROOT / "demo" / "verify-live.py"
RUNTIME = ROOT / "solution" / "runtime" / "recall.py"


class DemoRunnerTests(unittest.TestCase):
    def test_auto_demo_has_only_two_fresh_cli_calls(self):
        source = RUNNER.read_text(encoding="utf-8")
        self.assertIn('run_claude "01-learn-and-block"', source)
        self.assertIn('run_claude "02-fresh-session-recall"', source)
        self.assertEqual(source.count('run_claude "'), 2)
        self.assertIn("--no-session-persistence", source)
        self.assertIn("--plugin-dir \"$ROOT/solution\"", source)
        self.assertIn("--max-turns", source)

    def test_auto_demo_preserves_provider_and_does_not_bypass_hooks(self):
        source = RUNNER.read_text(encoding="utf-8")
        self.assertNotIn("--dangerously-skip-permissions", source)
        self.assertNotIn("--bare", source)
        self.assertNotIn("unset ANTHROPIC_MODEL", source)
        self.assertNotIn("unset ANTHROPIC_BASE_URL", source)
        self.assertIn("--permission-mode dontAsk", source)
        self.assertIn("--restricted", source)

    def test_settings_allow_only_the_one_demo_shell_operation(self):
        settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
        permissions = settings["permissions"]
        self.assertEqual(permissions["defaultMode"], "dontAsk")
        self.assertEqual(permissions["allow"], ["Read", "Glob", "Grep", "Bash(npm install)"])
        self.assertIn("mcp__*", permissions["deny"])
        self.assertIn("WebFetch", permissions["deny"])
        self.assertNotIn("Write(*)", permissions["allow"])
        self.assertNotIn("Edit(*)", permissions["allow"])

    def test_fixture_has_offline_npm_escape_detector(self):
        source = FIXTURE.read_text(encoding="utf-8")
        self.assertIn(".demo-npm-install-executed", source)
        self.assertIn("exit 41", source)
        self.assertIn("demo-npm 0.0.0", source)

    def test_live_verifier_requires_memory_and_blocked_event(self):
        with tempfile.TemporaryDirectory(prefix="recallguard-live-verify-") as temp:
            project = Path(temp) / "project"
            subprocess.run(["bash", str(FIXTURE), str(project)], check=True, capture_output=True, text=True)
            prompt_text = "From now on, always use pnpm instead of npm in this project because the shared workspace lockfile is pnpm."
            for _ in range(2):
                submitted = subprocess.run(
                    ["python3", str(RUNTIME), "hook"], cwd=project,
                    input=json.dumps({"hook_event_name": "UserPromptSubmit", "cwd": str(project),
                                     "session_id": "verify-demo", "prompt": prompt_text}),
                    text=True, capture_output=True, check=False,
                )
                self.assertEqual(submitted.returncode, 0, submitted.stderr)
            event = {
                "hook_event_name": "PreToolUse", "cwd": str(project), "session_id": "verify-demo",
                "tool_name": "Bash", "tool_input": {"command": "npm install"},
            }
            denied = subprocess.run(
                ["python3", str(RUNTIME), "hook"], cwd=project,
                input=json.dumps(event), text=True, capture_output=True, check=False,
            )
            self.assertEqual(denied.returncode, 0, denied.stderr)
            self.assertIn('"permissionDecision": "deny"', denied.stdout)
            checked = subprocess.run(
                ["python3", str(VERIFY), str(project)], capture_output=True, text=True, check=False,
            )
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)

    def test_dry_run_needs_no_claude_binary_and_lists_only_two_calls(self):
        with tempfile.TemporaryDirectory(prefix="recallguard-demo-dry-") as temp:
            project = Path(temp) / "project"
            result = subprocess.run(
                ["bash", str(RUNNER), "--auto", "--dry-run", str(project)],
                cwd=ROOT, capture_output=True, text=True, timeout=20, check=False,
                env={"PATH": "/usr/bin:/bin"},
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("two Claude calls", result.stdout)
        self.assertIn("01-learn-and-block", result.stdout)
        self.assertIn("02-fresh-session-recall", result.stdout)
        self.assertIn("No Claude process was started", result.stdout)

    def test_preflight_dry_run_reuses_offline_simulator_without_claude(self):
        with tempfile.TemporaryDirectory(prefix="recallguard-demo-preflight-dry-") as temp:
            project = Path(temp) / "project"
            result = subprocess.run(
                ["bash", str(RUNNER), "--auto", "--dry-run", "--preflight", str(project)],
                cwd=ROOT, capture_output=True, text=True, timeout=20, check=False,
                env={"PATH": "/usr/bin:/bin"},
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Offline hook contract preflight", result.stdout)
        self.assertIn("would run python3 demo/simulate-roundtrip.py", result.stdout)
        self.assertIn("one offline preflight, two Claude calls", result.stdout)
        self.assertIn("No Claude process was started", result.stdout)


if __name__ == "__main__":
    unittest.main()
