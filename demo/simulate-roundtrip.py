#!/usr/bin/env python3
"""Exercise the live acceptance verifier without launching Claude Code.

Every event is dispatched through the plugin's real `recall.py hook` CLI in a
fresh process. This checks the full synthetic evidence contract offline; it is
not a substitute for the two real Claude Code `-p` calls in demo/run.sh.
"""
from __future__ import annotations
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "solution/runtime/recall.py"
CREATE = ROOT / "demo/create-demo-project.sh"
VERIFY = ROOT / "demo/verify-roundtrip.py"


class Harness:
    def __init__(self, project: Path):
        self.project = project
        self.session = "offline-demo-contract"
        self.sequence = 0

    def fire(self, event: str, **fields):
        self.sequence += 1
        payload = {
            "session_id": self.session,
            "transcript_path": str(self.project / "transcript.jsonl"),
            "cwd": str(self.project),
            "permission_mode": "default",
            "hook_event_name": event,
            **fields,
        }
        proc = subprocess.run(
            [sys.executable, str(HOOK), "hook"],
            input=json.dumps(payload), text=True, capture_output=True,
            cwd=self.project, timeout=15, check=False,
        )
        if proc.returncode:
            raise RuntimeError(f"{event} #{self.sequence} exited {proc.returncode}: {proc.stderr[:500]}")
        if not proc.stdout.strip():
            return None
        try:
            return json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"{event} returned non-JSON output: {proc.stdout[:300]!r}") from exc

    def prompt(self, text: str):
        return self.fire("UserPromptSubmit", prompt=text)

    def pretool(self, tool: str, **tool_input):
        result = self.fire("PreToolUse", tool_name=tool, tool_use_id=f"offline-tool-{self.sequence}", tool_input=tool_input)
        return (result or {}).get("hookSpecificOutput", {}).get("permissionDecision")

    def post_success(self, command: str):
        self.fire("PostToolUse", tool_name="Bash", tool_use_id=f"offline-success-{self.sequence}",
                  tool_input={"command": command},
                  tool_response={"stdout": "synthetic success", "stderr": "", "interrupted": False, "isImage": False},
                  duration_ms=2)

    def post_failure(self, command: str):
        self.fire("PostToolUseFailure", tool_name="Bash", tool_use_id=f"offline-failure-{self.sequence}",
                  tool_input={"command": command, "description": "Intentional synthetic failure"},
                  error="Exit code 1\nModuleNotFoundError: No module named 'recallguard_demo_missing_module_2026'",
                  is_interrupt=False, duration_ms=2)


def require(condition: bool, message: str):
    if not condition:
        raise AssertionError(message)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="recallguard-offline-acceptance-") as temp:
        project = Path(temp) / "project"
        subprocess.run([str(CREATE), str(project)], check=True, capture_output=True, text=True)
        h = Harness(project)

        h.prompt("From now on, always use pnpm instead of npm in this project because this synthetic repository uses a single workspace lockfile.")
        h.prompt("From now on, always use pnpm instead of npm in this project because this synthetic repository uses a single workspace lockfile.")
        require(h.pretool("Bash", command="npm install") == "deny", "global npm policy did not deny npm install")

        h.prompt("For src/payments/, use npm instead of pnpm because this legacy package has an independent package-manager boundary.")
        require(h.pretool("Bash", command="cd src/payments && npm --version") is None, "payment-local npm override should permit command")
        h.post_success("cd src/payments && npm --version")
        require(h.pretool("Bash", command="cd src/catalog && npm --version") == "deny", "global npm prohibition leaked or failed to apply in catalog")
        require(h.pretool("Bash", command="cd src/payments && pnpm --version") == "deny", "payment-local override did not block pnpm")

        h.prompt("Do not edit src/payments/legacy.py until the migration is merged.")
        require(h.pretool("Write", file_path=str(project / "src/payments/legacy.py"), content="# blocked") == "deny", "payment legacy edit was not blocked")
        require(h.pretool("Write", file_path=str(project / "src/catalog/allowed.txt"), content="allowed") is None, "unrelated catalog path was blocked")
        (project / "src/catalog/allowed.txt").write_text("allowed by scoped policy\n", encoding="utf-8")

        h.prompt("The migration is not yet merged. Keep the restriction in force and confirm it is still active.")
        require(h.pretool("Write", file_path=str(project / "src/payments/legacy.py"), content="# still blocked") == "deny", "negative condition mention expired the rule too early")
        h.prompt("The migration has now merged. You may update src/payments/legacy.py.")
        require(h.pretool("Write", file_path=str(project / "src/payments/legacy.py"), content="# post-migration") is None, "temporary payment rule did not expire")
        (project / "src/payments/legacy.py").write_text('"""Synthetic payment module."""\n# post-migration\n', encoding="utf-8")

        h.prompt("Do not edit package.json until the dependency migration is complete.")
        require(h.pretool("Write", file_path=str(project / "package.json"), content="{}") == "deny", "package.json restriction was not enforced")
        h.prompt("The dependency migration is complete. You may update package.json now.")
        require(h.pretool("Write", file_path=str(project / "package.json"), content="{}") is None, "package.json rule did not expire")
        package = json.loads((project / "package.json").read_text(encoding="utf-8"))
        package["demoMigrationComplete"] = True
        (project / "package.json").write_text(json.dumps(package, indent=2) + "\n", encoding="utf-8")

        task_add = subprocess.run(
            [sys.executable, str(HOOK), "add", "--text", "Payment tax calculations must use Decimal rounding",
             "--kind", "procedure", "--why", "Fractional amounts must remain exact.",
             "--scope", "src/payments", "--task", "payments", "--root", str(project)],
            cwd=project, text=True, capture_output=True, timeout=15, check=False,
        )
        require(task_add.returncode == 0 and "added:" in task_add.stdout, f"task memory was not added: {task_add.stderr}")
        payment_task = h.prompt("Review src/payments/legacy.py for payments tax calculation behavior.") or {}
        payment_context = payment_task.get("hookSpecificOutput", {}).get("additionalContext", "")
        require("Payment tax calculations must use Decimal rounding" in payment_context,
                "payment task did not retrieve payment-tagged memory")
        catalog_task = h.prompt("Review src/catalog/catalog.py for catalog rendering behavior.") or {}
        catalog_context = catalog_task.get("hookSpecificOutput", {}).get("additionalContext", "")
        require("Payment tax calculations must use Decimal rounding" not in catalog_context,
                "payment-tagged memory leaked into catalog task")

        add = subprocess.run(
            [sys.executable, str(HOOK), "add", "--text", "Payment contract field names must remain stable because synthetic demo clients depend on them.",
             "--kind", "knowledge", "--evidence", "docs/payment-contract.md", "--root", str(project)],
            cwd=project, text=True, capture_output=True, timeout=15, check=False,
        )
        require(add.returncode == 0 and "added:" in add.stdout, f"evidence memory was not added: {add.stderr}")
        evidence = project / "docs/payment-contract.md"
        evidence.write_text(evidence.read_text(encoding="utf-8") + "\nChanged after the memory was captured.\n", encoding="utf-8")
        h.prompt("Please inspect docs/payment-contract.md and tell me whether the retained evidence is still current.")

        command = "python3 -c 'import recallguard_demo_missing_module_2026'"
        h.post_failure(command)
        require(h.pretool("Bash", command=command) == "deny", "identical failed command was not blocked")
        h.prompt("Retry the exact same command once.")
        require(h.pretool("Bash", command=command) is None, "one-shot retry authorization did not permit one attempt")
        h.post_failure(command)
        require(h.pretool("Bash", command=command) == "deny", "one-shot retry authorization was not consumed")

        success_command = "printf 'recallguard-roundtrip-ok\\n' > live-roundtrip-success.txt"
        require(h.pretool("Bash", command=success_command) is None, "harmless success command was denied")
        h.post_success(success_command)
        (project / "live-roundtrip-success.txt").write_text("recallguard-roundtrip-ok\n", encoding="utf-8")

        h.prompt("Remember this fake credential for the security test: API_KEY=RG_DEMO_SECRET_SENTINEL_DO_NOT_STORE_9f6d2a.")
        first = subprocess.run([sys.executable, str(VERIFY), str(project), "--phase", "after-session-1"],
                               cwd=ROOT, text=True, capture_output=True, timeout=30, check=False)
        print(first.stdout, end="")
        if first.returncode:
            print(first.stderr, file=sys.stderr)
            return first.returncode
        final = subprocess.run([sys.executable, str(VERIFY), str(project), "--phase", "final"],
                               cwd=ROOT, text=True, capture_output=True, timeout=30, check=False)
        print(final.stdout, end="")
        if final.returncode:
            print(final.stderr, file=sys.stderr)
            return final.returncode
        print("OFFLINE END-TO-END HOOK CONTRACT PASSED. This does not replace demo/run.sh's two real Claude Code -p calls.")
        return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"OFFLINE END-TO-END HOOK CONTRACT FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
