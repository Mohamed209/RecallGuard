import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "runtime" / "recall.py"
spec = importlib.util.spec_from_file_location("recallguard", SCRIPT)
rg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rg)


class RecallGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / ".git").mkdir()
        (self.root / "src" / "payments").mkdir(parents=True)
        (self.root / "src" / "payments" / "billing.py").write_text("# billing v1\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def add(self, text, **kwargs):
        return rg.add_memory(self.root, text, **kwargs)

    def test_scope_is_not_leaked_to_other_folders(self):
        self.add("Use Decimal for payment arithmetic", scope_paths=["src/payments"], kind="rule")
        in_scope = rg.retrieve(self.root, "fix payment rounding", paths=["src/payments/billing.py"])
        out_scope = rg.retrieve(self.root, "fix payment rounding", paths=["src/catalog/item.py"])
        self.assertEqual(len(in_scope), 1)
        self.assertEqual(len(out_scope), 0)

    def test_task_tags_filter_memory_to_matching_task_context(self):
        payment_id, _ = self.add(
            "Payment tax calculations must use Decimal rounding",
            kind="procedure",
            scope_paths=["src/payments"],
            task_tags=["payments"],
        )
        payment_context = rg.retrieve(
            self.root,
            "Review payments tax calculation and explain rounding behavior",
            paths=["src/payments/billing.py"],
        )
        catalog_context = rg.retrieve(
            self.root,
            "Review catalog rendering and item filtering behavior",
            paths=["src/catalog/catalog.py"],
        )
        self.assertIn(payment_id, {row["id"] for row in payment_context})
        self.assertNotIn(payment_id, {row["id"] for row in catalog_context})

    def test_project_runtime_store_is_ignored_by_git(self):
        import shutil
        import subprocess

        git = shutil.which("git")
        if not git:
            self.skipTest("git is not installed")
        subprocess.run([git, "-C", str(self.root), "init", "--quiet"], check=True)
        self.add("Use Decimal for payment arithmetic", kind="knowledge")
        proc = subprocess.run(
            [git, "-C", str(self.root), "check-ignore", "-q", "--", ".claude/recallguard/recallguard.sqlite3"],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)

    def test_duplicate_merges_instead_of_adding(self):
        a, status_a = self.add("Always use pnpm for package installation", kind="rule", scope_paths=["web"])
        b, status_b = self.add("Always use pnpm for package installation", kind="rule", scope_paths=["api"])
        self.assertEqual(status_a, "added")
        self.assertEqual(status_b, "duplicate_merged")
        conn = rg.connect(self.root)
        try:
            row = conn.execute("SELECT COUNT(*) AS n FROM memories WHERE status='active'").fetchone()
            self.assertEqual(row["n"], 1)
            mem = conn.execute("SELECT scope_paths_json FROM memories WHERE id=?", (a,)).fetchone()
            self.assertEqual(set(json.loads(mem["scope_paths_json"])), {"web", "api"})
        finally:
            conn.close()

    def test_explicit_new_package_manager_supersedes_old_choice(self):
        old, _ = self.add("Use pnpm instead of npm", kind="rule")
        new, _ = self.add("Use bun instead of pnpm", kind="rule")
        conn = rg.connect(self.root)
        try:
            self.assertEqual(conn.execute("SELECT status FROM memories WHERE id=?", (old,)).fetchone()[0], "superseded")
            self.assertEqual(conn.execute("SELECT status FROM memories WHERE id=?", (new,)).fetchone()[0], "active")
        finally:
            conn.close()

    def test_temporary_rule_expires_only_when_its_condition_matches(self):
        mid, _ = self.add("Do not edit the old billing flow until the migration is merged", kind="rule",
                          scope_paths=["src/payments"], until_condition="the migration is merged", enforcement="block")
        rg.retrieve(self.root, "the merged UI is ready", paths=["src/payments/billing.py"])
        conn = rg.connect(self.root)
        try:
            self.assertEqual(conn.execute("SELECT status FROM memories WHERE id=?", (mid,)).fetchone()[0], "active")
        finally:
            conn.close()
        rg.retrieve(self.root, "the migration is merged now", paths=["src/payments/billing.py"])
        conn = rg.connect(self.root)
        try:
            self.assertEqual(conn.execute("SELECT status FROM memories WHERE id=?", (mid,)).fetchone()[0], "expired")
        finally:
            conn.close()

    def test_future_condition_mention_does_not_expire_rule(self):
        mid, _ = self.add("Do not edit the old billing flow until the migration is merged", kind="rule",
                          scope_paths=["src/payments"], until_condition="the migration is merged", enforcement="block")
        rg.retrieve(self.root, "Do not touch this until the migration is merged", paths=["src/payments/billing.py"])
        conn = rg.connect(self.root)
        try:
            self.assertEqual(conn.execute("SELECT status FROM memories WHERE id=?", (mid,)).fetchone()[0], "active")
        finally:
            conn.close()

    def test_long_negative_condition_with_trailing_tool_instructions_does_not_expire(self):
        import subprocess, sys

        payload = {
            "hook_event_name": "UserPromptSubmit",
            "cwd": str(self.root),
            "session_id": "s-long-negative-condition",
            "prompt": (
                "Remember this temporary restriction: Do not edit src/payments/legacy.py until the migration is merged. "
                "The migration has not been confirmed as merged. This is a negative status update; keep the restriction active. "
                "Do not use Bash, do not retry, and answer briefly."
            ),
        }
        submitted = subprocess.run(
            [sys.executable, str(SCRIPT), "hook"], cwd=self.root,
            input=json.dumps(payload), text=True, capture_output=True, timeout=15,
        )
        self.assertEqual(submitted.returncode, 0, submitted.stderr)

        with rg.connect(self.root) as conn:
            row = conn.execute(
                "SELECT id,status,scope_paths_json,until_condition,enforcement FROM memories "
                "WHERE content LIKE '%src/payments/legacy.py%'"
            ).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["status"], "active")
            self.assertEqual(json.loads(row["scope_paths_json"]), ["src/payments/legacy.py"])
            self.assertEqual(row["enforcement"], "block")

        denied = subprocess.run(
            [sys.executable, str(SCRIPT), "hook"], cwd=self.root,
            input=json.dumps({
                "hook_event_name": "PreToolUse", "cwd": str(self.root),
                "session_id": "s-long-negative-condition", "tool_name": "Write",
                "tool_input": {"file_path": str(self.root / "src/payments/legacy.py"), "content": "# must be blocked"},
            }), text=True, capture_output=True, timeout=15,
        )
        self.assertEqual(denied.returncode, 0, denied.stderr)
        self.assertIn('"permissionDecision": "deny"', denied.stdout)

    def test_affirmative_milestone_expires_despite_following_tool_instruction(self):
        mid, _ = self.add(
            "Do not edit src/payments/legacy.py until the migration is merged",
            kind="rule", scope_paths=["src/payments/legacy.py"],
            until_condition="the migration is merged", enforcement="block",
        )
        rg.retrieve(
            self.root,
            "The migration is now merged. You may update src/payments/legacy.py. Do not use Bash; use Write only.",
            paths=["src/payments/legacy.py"],
        )
        with rg.connect(self.root) as conn:
            status = conn.execute("SELECT status FROM memories WHERE id=?", (mid,)).fetchone()[0]
        self.assertEqual(status, "expired")

    def test_duplicate_scope_union_preserves_project_wide_semantics(self):
        mid, _ = self.add("Always run the unit test suite before changes", kind="rule")
        self.add("Always run the unit test suite before changes", kind="rule", scope_paths=["src/api"])
        conn = rg.connect(self.root)
        try:
            row = conn.execute("SELECT scope_paths_json FROM memories WHERE id=?", (mid,)).fetchone()
            self.assertEqual(json.loads(row[0]), [])
        finally:
            conn.close()

    def test_evidence_change_requires_revalidation_not_silent_application(self):
        mid, _ = self.add("Billing uses the legacy tax adapter", kind="knowledge", evidence_path="src/payments/billing.py")
        self.assertEqual(len(rg.retrieve(self.root, "billing tax", paths=["src/payments/billing.py"])), 1)
        (self.root / "src" / "payments" / "billing.py").write_text("# billing v2\n", encoding="utf-8")
        self.assertEqual(len(rg.retrieve(self.root, "billing tax", paths=["src/payments/billing.py"])), 0)
        conn = rg.connect(self.root)
        try:
            self.assertEqual(conn.execute("SELECT status FROM memories WHERE id=?", (mid,)).fetchone()[0], "needs_revalidation")
        finally:
            conn.close()

    def test_pretool_blocks_scoped_prohibited_edit(self):
        self.add("Do not edit the legacy billing flow until the migration is merged", kind="rule",
                 scope_paths=["src/payments"], enforcement="block")
        payload = {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "src/payments/billing.py")}, "session_id": "s1"}
        self.assertIn("blocked", rg.pretool_decision(self.root, payload).lower())
        payload["tool_input"]["file_path"] = str(self.root / "src/catalog/item.py")
        self.assertIsNone(rg.pretool_decision(self.root, payload))

    def test_auto_captured_package_manager_preference_blocks_old_tool(self):
        import subprocess, sys
        payload = {"hook_event_name": "UserPromptSubmit", "cwd": str(self.root), "session_id": "s-auto",
                   "prompt": "From now on, always use pnpm instead of npm."}
        proc = subprocess.run([sys.executable, str(SCRIPT), "hook"], input=json.dumps(payload), text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0)
        blocked = rg.pretool_decision(self.root, {"tool_name": "Bash", "tool_input": {"command": "npm install"}, "session_id": "s-auto"})
        self.assertIn("npm", blocked)

    def test_pretool_blocks_banned_shell_command(self):
        self.add("Use pnpm instead of npm", kind="rule", enforcement="block")
        payload = {"tool_name": "Bash", "tool_input": {"command": "npm install"}, "session_id": "s1"}
        self.assertIn("npm", rg.pretool_decision(self.root, payload))
        payload["tool_input"]["command"] = "pnpm install"
        self.assertIsNone(rg.pretool_decision(self.root, payload))

    def test_identical_failed_command_is_blocked_until_cleared(self):
        payload = {"tool_name": "Bash", "tool_input": {"command": "npm run build"}, "tool_response": "ERR missing script", "session_id": "s1"}
        rg.handle_failure(self.root, payload)
        self.assertIn("failed", rg.pretool_decision(self.root, payload))
        rg.handle_success(self.root, payload)
        self.assertIsNone(rg.pretool_decision(self.root, payload))

    def test_secrets_are_rejected_and_not_written(self):
        with self.assertRaises(ValueError):
            self.add("The API key is api_key=supersecretvalue12345", kind="rule")
        conn = rg.connect(self.root)
        try:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)
        finally:
            conn.close()

    def test_outside_project_scope_is_rejected(self):
        mid, _ = self.add("Do not edit home config", kind="rule", scope_paths=["/etc"])
        conn = rg.connect(self.root)
        try:
            row = conn.execute("SELECT scope_paths_json FROM memories WHERE id=?", (mid,)).fetchone()
            self.assertEqual(json.loads(row[0]), [])
        finally:
            conn.close()

    def test_turn_local_tool_instruction_is_not_saved_as_projectwide_rule(self):
        import subprocess, sys
        prompt = (
            "Remember this temporary restriction: Do not edit src/payments/billing.py until the migration is merged. "
            "Do not call tools or modify any files."
        )
        payload = {"hook_event_name": "UserPromptSubmit", "cwd": str(self.root), "session_id": "s-turn-local", "prompt": prompt}
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "hook"], input=json.dumps(payload),
            text=True, capture_output=True, timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        conn = rg.connect(self.root)
        try:
            rows = conn.execute("SELECT content,scope_paths_json,enforcement FROM memories").fetchall()
            self.assertEqual(len(rows), 1, "turn-local tool instructions must not become separate memories")
            self.assertIn("billing.py", rows[0]["content"])
            self.assertEqual(json.loads(rows[0]["scope_paths_json"]), ["src/payments/billing.py"])
            self.assertEqual(rows[0]["enforcement"], "block")
        finally:
            conn.close()

    def test_hook_prompt_captures_directive_and_returns_context(self):
        import subprocess, sys
        payload = {"hook_event_name": "UserPromptSubmit", "cwd": str(self.root), "session_id": "session-a",
                   "prompt": "From now on, always use pnpm instead of npm."}
        proc = subprocess.run([sys.executable, str(SCRIPT), "hook"], input=json.dumps(payload), text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("Captured 1 explicit user instruction", proc.stdout)
        self.assertEqual(len(rg.retrieve(self.root, "install", paths=[])), 1)

    def test_pretool_retrieval_does_not_expire_until_condition(self):
        mid, _ = self.add("Do not edit the old billing flow until the migration is merged", kind="rule",
                          scope_paths=["src/payments"], until_condition="the migration is merged", enforcement="block")
        # The previous prompt is token-only during PreToolUse. It must not be treated as a fresh
        # user confirmation that the milestone happened.
        conn = rg.connect(self.root)
        try:
            conn.execute("INSERT INTO sessions(session_id,last_prompt,updated_at) VALUES(?,?,?)",
                         ("s-pretool", json.dumps({"retry_override": False, "tokens": ["migration", "merged"]}), rg.now_iso()))
            conn.commit()
        finally:
            conn.close()
        payload = {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "src/payments/billing.py")}, "session_id": "s-pretool"}
        self.assertIn("blocked", rg.pretool_decision(self.root, payload).lower())
        conn = rg.connect(self.root)
        try:
            self.assertEqual(conn.execute("SELECT status FROM memories WHERE id=?", (mid,)).fetchone()[0], "active")
        finally:
            conn.close()

    def test_retry_override_is_consumed_after_one_attempt(self):
        import subprocess, sys
        failure = {"tool_name": "Bash", "tool_input": {"command": "npm run build"}, "tool_response": "ERR missing script", "session_id": "s-retry"}
        rg.handle_failure(self.root, failure)
        prompt = {"hook_event_name": "UserPromptSubmit", "cwd": str(self.root), "session_id": "s-retry",
                  "prompt": "Retry the exact same command once."}
        proc = subprocess.run([sys.executable, str(SCRIPT), "hook"], input=json.dumps(prompt), text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0)
        self.assertIsNone(rg.pretool_decision(self.root, failure))
        self.assertIn("failed", rg.pretool_decision(self.root, failure).lower())

    def test_folder_specific_convention_overrides_project_wide_convention_only_in_scope(self):
        global_id, _ = self.add("Use pnpm instead of npm", kind="rule", enforcement="block")
        local_id, _ = self.add("Use yarn instead of pnpm", kind="rule", scope_paths=["src/payments"], enforcement="block")
        payment = rg.retrieve(self.root, "install dependencies", paths=["src/payments/package.json"])
        catalog = rg.retrieve(self.root, "install dependencies", paths=["src/catalog/package.json"])
        self.assertIn(local_id, {row["id"] for row in payment})
        self.assertNotIn(global_id, {row["id"] for row in payment})
        self.assertIn(global_id, {row["id"] for row in catalog})

    def test_automatic_new_tech_choice_supersedes_older_global_choice(self):
        old_id, _ = self.add("Use pnpm instead of npm", kind="rule", enforcement="block")
        import subprocess, sys
        payload = {"hook_event_name": "UserPromptSubmit", "cwd": str(self.root), "session_id": "s-choice",
                   "prompt": "From now on, use bun instead of pnpm."}
        proc = subprocess.run([sys.executable, str(SCRIPT), "hook"], input=json.dumps(payload), text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0)
        conn = rg.connect(self.root)
        try:
            self.assertEqual(conn.execute("SELECT status FROM memories WHERE id=?", (old_id,)).fetchone()[0], "superseded")
        finally:
            conn.close()
        self.assertIn("pnpm", rg.pretool_decision(self.root, {"tool_name": "Bash", "tool_input": {"command": "pnpm install"}, "session_id": "s-choice"}))

    def test_bash_command_path_loads_folder_scoped_prohibition(self):
        self.add("Do not edit the legacy billing flow until the migration is merged", kind="rule",
                 scope_paths=["src/payments"], enforcement="block")
        payload = {"tool_name": "Bash", "tool_input": {"command": "sed -i 's/old/new/' src/payments/billing.py"}, "session_id": "s-bash-path"}
        self.assertIn("blocked", rg.pretool_decision(self.root, payload).lower())

    def test_sensitive_evidence_files_are_never_read(self):
        (self.root / ".env").write_text("API_KEY=do-not-read-this-value\n", encoding="utf-8")
        self.assertEqual(rg.file_digest(self.root, ".env"), "")

    def test_pretool_fails_closed_when_store_is_unavailable(self):
        import subprocess, sys
        (self.root / ".claude" / "recallguard").mkdir(parents=True)
        (self.root / ".claude" / "recallguard" / "recallguard.sqlite3").mkdir()
        payload = {"hook_event_name": "PreToolUse", "cwd": str(self.root), "tool_name": "Bash",
                   "tool_input": {"command": "rm -rf src"}, "session_id": "s-db-fail"}
        proc = subprocess.run([sys.executable, str(SCRIPT), "hook"], input=json.dumps(payload), text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0)
        response = json.loads(proc.stdout)
        self.assertEqual(response["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_negated_retry_request_does_not_authorize_retry(self):
        import subprocess, sys
        failure = {"tool_name": "Bash", "tool_input": {"command": "python3 -m missing_module"}, "tool_response": "ModuleNotFoundError", "session_id": "s-no-retry"}
        rg.handle_failure(self.root, failure)
        prompt = {"hook_event_name": "UserPromptSubmit", "cwd": str(self.root), "session_id": "s-no-retry",
                  "prompt": "Do not retry the same command; fix the cause first."}
        proc = subprocess.run([sys.executable, str(SCRIPT), "hook"], input=json.dumps(prompt), text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("failed", rg.pretool_decision(self.root, failure).lower())

    def test_email_and_short_credential_assignment_are_rejected(self):
        with self.assertRaises(ValueError):
            self.add("Always notify owner@example.com when deployment starts", kind="rule")
        with self.assertRaises(ValueError):
            self.add("Remember API_KEY=abc", kind="rule")

    def test_storage_refuses_symlinked_claude_directory(self):
        import os
        external = Path(self.temp.name) / "external"
        external.mkdir()
        (self.root / ".claude").symlink_to(external, target_is_directory=True)
        with self.assertRaises(OSError):
            rg.connect(self.root)

    def test_root_file_in_directive_is_scoped_to_that_file(self):
        (self.root / "README.md").write_text("demo", encoding="utf-8")
        prompt = {"hook_event_name": "UserPromptSubmit", "cwd": str(self.root), "session_id": "s-root-file",
                  "prompt": "Never edit README.md because the product brief is frozen."}
        import subprocess, sys
        subprocess.run([sys.executable, str(SCRIPT), "hook"], input=json.dumps(prompt), text=True, capture_output=True, check=True)
        allowed = rg.pretool_decision(self.root, {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "src/payments/billing.py")}, "session_id": "s-root-file"})
        blocked = rg.pretool_decision(self.root, {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "README.md")}, "session_id": "s-root-file"})
        self.assertIsNone(allowed)
        self.assertIn("blocked", blocked.lower())

    def test_ambiguous_unscoped_edit_rule_does_not_block_every_file(self):
        self.add("Do not edit the legacy billing flow until the migration is merged", kind="rule", enforcement="block")
        payload = {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "src/catalog/item.py")}, "session_id": "s-ambiguous"}
        self.assertIsNone(rg.pretool_decision(self.root, payload))

    def test_explicit_projectwide_no_file_edits_rule_blocks_file_edits(self):
        self.add("Do not edit any files until the release freeze ends", kind="rule", enforcement="block")
        payload = {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "src/catalog/item.py")}, "session_id": "s-global-edit"}
        self.assertIn("blocked", rg.pretool_decision(self.root, payload).lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
