#!/usr/bin/env python3
"""Fail if the documented scenario matrix points to missing automated tests."""
from __future__ import annotations
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRIX = Path(__file__).with_name("scenario-matrix.json")
TEST_FILES = [ROOT / "solution/tests/test_recall.py", ROOT / "solution/tests/test_hook_roundtrip.py", ROOT / "solution/tests/test_demo_runner.py"]
VERIFIER = ROOT / "demo/verify-roundtrip.py"


def discover_tests():
    found = set()
    for path in TEST_FILES:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                found.add(node.name)
    return found


def main() -> int:
    doc = json.loads(MATRIX.read_text(encoding="utf-8"))
    scenarios = doc.get("scenarios", [])
    tests = discover_tests()
    verifier_source = VERIFIER.read_text(encoding="utf-8")
    missing = []
    seen_ids = set()
    for scenario in scenarios:
        sid = scenario.get("id", "")
        if not sid or sid in seen_ids:
            missing.append(f"duplicate/missing scenario id: {sid!r}")
        seen_ids.add(sid)
        refs = scenario.get("tests", [])
        if not refs:
            missing.append(f"{sid}: no automated test mapping")
        for ref in refs:
            if ref not in tests:
                missing.append(f"{sid}: mapped test not found: {ref}")
        live_assertion = scenario.get("live")
        if live_assertion and live_assertion not in verifier_source:
            missing.append(f"{sid}: live assertion not found in verifier: {live_assertion}")
    live = [s for s in scenarios if s.get("live")]
    print(f"Scenario contract: {len(scenarios)} scenarios; {len(tests)} discovered automated tests; {len(live)} live acceptance assertions")
    for scenario in scenarios:
        print(f"  {'FAIL' if any(scenario.get('id','') in e for e in missing) else 'PASS'} {scenario['id']} {scenario['name']}")
    if missing:
        print("\nScenario matrix is inconsistent:")
        for issue in missing:
            print(f"  - {issue}")
        return 1
    print("Scenario-to-test mappings are complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
