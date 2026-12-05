#!/usr/bin/env python3
"""Synthetic load/latency smoke test for RecallGuard's actual PreToolUse hook."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "solution" / "runtime" / "recall.py"


def alpha_id(number: int) -> str:
    chars = []
    n = number
    while True:
        n, r = divmod(n, 26)
        chars.append(chr(97 + r))
        if n == 0:
            break
    return "".join(reversed(chars))


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    idx = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * pct))))
    return ordered[idx]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--memories", type=int, default=300)
    parser.add_argument("--iterations", type=int, default=5)
    parser.add_argument("--max-incremental-p95-ms", type=float, default=300.0)
    args = parser.parse_args()
    if args.memories < 100 or args.iterations < 5:
        parser.error("use at least 100 synthetic memories and 5 iterations")

    with tempfile.TemporaryDirectory(prefix="recallguard-perf-") as tmp:
        project = Path(tmp)
        (project / ".git").mkdir()
        db_dir = project / ".claude" / "recallguard"
        db_dir.mkdir(parents=True)
        sys.path.insert(0, str(PLUGIN.parent))
        import recall  # loaded from the same file used by the plugin's hooks

        conn = recall.connect(project)
        now = recall.now_iso()
        rows = []
        for index in range(args.memories):
            marker = alpha_id(index)
            content = f"Synthetic durable engineering convention component marker {marker} requires stable interfaces and explicit tests"
            rows.append((
                f"bench{index:08x}", "knowledge", content, "synthetic performance fixture", "benchmark",
                "benchmark_fixture", now, now, "active", "[]", "[]", "none", "", "", "", None,
                hashlib.sha256(recall.norm(content).encode()).hexdigest(), "{}",
            ))
        conn.executemany(
            "INSERT INTO memories(id,kind,content,rationale,speaker,origin,created_at,updated_at,status,scope_paths_json,task_tags_json,enforcement,until_condition,evidence_path,evidence_sha,source_event_id,content_hash,metadata_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        conn.commit()
        conn.close()

        # In-process timing isolates policy/retrieval work from interpreter cold start.
        policy_payload = {"session_id": "benchmark-session", "tool_name": "Bash", "tool_input": {"command": "git status --short"}}
        in_process = []
        for _ in range(args.iterations * 2):
            started = time.perf_counter()
            recall.pretool_decision(project, policy_payload)
            in_process.append((time.perf_counter() - started) * 1000)

        payload = {
            "session_id": "benchmark-session",
            "cwd": str(project),
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_use_id": "benchmark-tool-use",
            "tool_input": {"command": "git status --short"},
        }
        command = [sys.executable, str(PLUGIN), "hook"]
        # Calibrate bare Python startup on this host. The actual Claude hook is a
        # fresh process too, so report end-to-end time and estimated hook overhead.
        startup_samples = []
        for _ in range(max(5, min(10, args.iterations // 2))):
            started = time.perf_counter()
            subprocess.run([sys.executable, "-c", "pass"], capture_output=True, check=True, timeout=20)
            startup_samples.append((time.perf_counter() - started) * 1000)
        startup_median = statistics.median(startup_samples)

        latencies = []
        for _ in range(args.iterations):
            started = time.perf_counter()
            proc = subprocess.run(
                command, input=json.dumps(payload), text=True, capture_output=True,
                cwd=project, timeout=20,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, check=False,
            )
            elapsed = (time.perf_counter() - started) * 1000
            if proc.returncode != 0:
                print(f"FAIL: hook exited {proc.returncode}: {proc.stderr[:500]}")
                return 1
            if proc.stdout.strip():
                try:
                    result = json.loads(proc.stdout)
                except json.JSONDecodeError:
                    print("FAIL: PreToolUse hook emitted malformed JSON")
                    return 1
                if result.get("hookSpecificOutput", {}).get("permissionDecision") == "deny":
                    print("FAIL: benchmark fixture unexpectedly denied a harmless command")
                    return 1
            latencies.append(elapsed)

        db_size = (db_dir / "recallguard.sqlite3").stat().st_size
        p50 = statistics.median(latencies)
        p95 = percentile(latencies, 0.95)
        policy_p50 = statistics.median(in_process)
        policy_p95 = percentile(in_process, 0.95)
        estimated_incremental_p95 = p95 - startup_median
        print("\nRecallGuard synthetic PreToolUse load test")
        print(f"  active synthetic memories: {args.memories:,}")
        print(f"  fresh-process hook iterations: {args.iterations}")
        print(f"  database size: {db_size:,} bytes")
        print(f"  bare Python startup median: {startup_median:.1f} ms")
        print(f"  hook end-to-end latency p50/p95: {p50:.1f}/{p95:.1f} ms")
        if estimated_incremental_p95 > 0:
            print(f"  estimated RecallGuard overhead p95 (startup-adjusted): {estimated_incremental_p95:.1f} ms")
        else:
            print(f"  estimated incremental overhead: within startup noise ({estimated_incremental_p95:.1f} ms delta; use in-process metric)")
        print(f"  in-process policy decision p50/p95: {policy_p50:.1f}/{policy_p95:.1f} ms")
        print(f"  acceptance budget: measurable incremental p95 and in-process p95 <= {args.max_incremental_p95_ms:.1f} ms")
        if (estimated_incremental_p95 > args.max_incremental_p95_ms) or policy_p95 > args.max_incremental_p95_ms:
            print("FAIL: RecallGuard policy/retrieval work exceeded the synthetic acceptance budget")
            return 1
        print("PASS: RecallGuard policy/retrieval overhead remains within the synthetic acceptance budget")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
