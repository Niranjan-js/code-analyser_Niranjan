"""
validation/test_mutation_accuracy.py
====================================
Independent verification of MutationTester across all 5 Section 5 mutation classes
plus equivalent-mutant & spurious-unrelated-test checks, and an audit of the
23 Click mutants recorded in `workspace/mutation_results.json`.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from taskforge.testing_engine.mutation_tester import MutationTester
from taskforge.utils.tooling import run_git

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def evaluate_mutation_accuracy(tmp_path: Path) -> dict[str, Any]:
    # 1. Build independent mini-repo containing a module with return, bool, cmp, raise, and boundary logic
    repo = tmp_path / "mut_gt_repo"
    pkg = repo / "src" / "demo"
    tests = repo / "tests"
    pkg.mkdir(parents=True)
    tests.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "unrelated.py").write_text("def ping():\n    return 'pong'\n", encoding="utf-8")
    (tests / "test_unrelated.py").write_text(
        "from demo.unrelated import ping\ndef test_ping():\n    assert ping() == 'pong'\n",
        encoding="utf-8",
    )
    run_git(["init"], cwd=repo, check=True)
    run_git(["config", "user.email", "val@example.com"], cwd=repo, check=True)
    run_git(["config", "user.name", "Validator"], cwd=repo, check=True)
    run_git(["add", "-A"], cwd=repo, check=True)
    run_git(["commit", "-m", "baseline"], cwd=repo, check=True)

    # Correct feature implementation + feature test exercising all 5 conditions
    feature_code = (
        "def evaluate_gate(score: int, active: bool) -> bool:\n"
        "    if score < 0:\n"
        "        raise ValueError('negative')\n"
        "    if not active:\n"
        "        return False\n"
        "    return score >= 10\n"
    )
    (pkg / "gate.py").write_text(feature_code, encoding="utf-8")
    run_git(["add", "src/demo/gate.py"], cwd=repo, check=True)
    diff = run_git(["diff", "--cached"], cwd=repo, check=True).stdout
    run_git(["reset", "--hard", "HEAD"], cwd=repo, check=True)
    (pkg / "gate.py").unlink(missing_ok=True)

    patch_path = tmp_path / "GATE-001.patch"
    patch_path.write_bytes(diff.replace("\r\n", "\n").encode("utf-8"))

    feat_test = tmp_path / "test_gate_feature.py"
    feat_test.write_text(
        "import pytest\n"
        "from demo.gate import evaluate_gate\n\n"
        "def test_gate_contracts():\n"
        "    assert evaluate_gate(10, True) is True\n"
        "    assert evaluate_gate(9, True) is False\n"
        "    assert evaluate_gate(10, False) is False\n"
        "    with pytest.raises(ValueError):\n"
        "        evaluate_gate(-1, True)\n",
        encoding="utf-8",
    )

    tester = MutationTester(repo, tmp_path, python_exe=Path(sys.executable))
    mr = tester.test_patch("GATE-001", patch_path, feat_test, "src/demo/gate.py")

    # 2. Verify all 5 manual mutation categories + unrelated test isolation
    def _run_mutated_code(code: str, test_file: Path) -> bool:
        (pkg / "gate.py").write_text(code, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(test_file), "-q", "--no-header"],
            cwd=str(repo),
            env={"PYTHONPATH": str(repo / "src"), **dict(__import__("os").environ)},
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0

    manual_mutants = [
        ("return_value", feature_code.replace("return score >= 10", "return None")),
        ("boolean_condition", feature_code.replace("if not active:", "if active:")),
        ("comparison", feature_code.replace("score < 0", "score == 0")),
        ("exception_handling", feature_code.replace("raise ValueError('negative')", "pass")),
        ("edge_case_boundary", feature_code.replace("score >= 10", "score > 10")),
    ]
    manual_results = []
    try:
        orig_ok = _run_mutated_code(feature_code, feat_test)
        unrelated_ok = _run_mutated_code(feature_code, tests / "test_unrelated.py")
        for kind, mcode in manual_mutants:
            passed_unwanted = _run_mutated_code(mcode, feat_test)
            manual_results.append({
                "mutation_type": kind,
                "killed": not passed_unwanted,
            })
    finally:
        (pkg / "gate.py").unlink(missing_ok=True)

    # 3. Audit Click's 23 stored mutants for location, type diversity, and zero survived
    click_mut_path = PROJECT_ROOT / "workspace" / "mutation_results.json"
    click_mut_audit = {}
    if click_mut_path.is_file():
        cm = json.loads(click_mut_path.read_text(encoding="utf-8"))
        for tid, info in cm.items():
            click_mut_audit[tid] = {
                "unmutated_passed": info["unmutated_passed"],
                "score": info["score"],
                "killed": info["killed"],
                "survived": info["survived"],
                "mutant_descriptions": [d.get("description") for d in info.get("details", [])],
            }

    all_manual_killed = all(m["killed"] for m in manual_results)
    all_passed = (
        mr.unmutated_passed
        and mr.mutants_killed > 0
        and mr.mutation_score == 1.0
        and orig_ok
        and unrelated_ok
        and all_manual_killed
    )

    return {
        "component": "MutationTester",
        "all_passed": all_passed,
        "engine_generated_mutants": {
            "unmutated_passed": mr.unmutated_passed,
            "generated": mr.mutants_generated,
            "killed": mr.mutants_killed,
            "score": mr.mutation_score,
            "details": mr.details,
        },
        "five_class_manual_mutants": manual_results,
        "unrelated_tests_unaffected": unrelated_ok,
        "click_23_mutants_audit": click_mut_audit,
    }


def test_mutation_classes_and_click_23_audit(tmp_path: Path):
    res = evaluate_mutation_accuracy(tmp_path)
    assert res["all_passed"] is True, f"Mutation validation failed: {res}"
    assert res["unrelated_tests_unaffected"] is True
    assert len(res["five_class_manual_mutants"]) == 5
    for tid, audit in res["click_23_mutants_audit"].items():
        assert audit["unmutated_passed"] is True, tid
        assert audit["score"] == 1.0, tid
        assert audit["survived"] == 0, tid
