"""
validation/test_ast_accuracy.py
===============================
Independent ground-truth validation of `ASTAnalyzer` against manually
constructed Python files with exact known classes, methods, functions,
runtime vs TYPE_CHECKING imports, LOC, cyclomatic complexity, and decorators.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

from taskforge.repository_intelligence.ast_analyzer import ASTAnalyzer


def _build_manual_repo(root: Path) -> Path:
    src = root / "src" / "samplepkg"
    tests = root / "tests"
    src.mkdir(parents=True)
    tests.mkdir()

    (src / "__init__.py").write_text("from .core import Runner as Runner\n", encoding="utf-8")
    (src / "core.py").write_text(
        textwrap.dedent("""\
            import typing as t
            from .helpers import clamp
            from .testing import Harness

            if t.TYPE_CHECKING:
                from .type_only import GhostType

            def deprecated(fn):
                return fn

            @deprecated
            def public_entry(x: int, y: int = 0) -> int:
                if x > 0 and y >= 0:
                    for i in range(x):
                        y += i
                return clamp(y)

            class Runner:
                def __init__(self, name: str, *, strict: bool = False):
                    self.name = name
                    self.strict = strict

                def invoke(self, value: int) -> int:
                    return public_entry(value)
        """),
        encoding="utf-8",
    )
    (src / "helpers.py").write_text(
        "def clamp(val: int) -> int:\n    return 0 if val < 0 else val\n",
        encoding="utf-8",
    )
    (src / "testing.py").write_text(
        "class Harness:\n    def run(self):\n        return True\n",
        encoding="utf-8",
    )
    (src / "type_only.py").write_text("class GhostType:\n    pass\n", encoding="utf-8")
    (tests / "test_core.py").write_text(
        "from samplepkg.core import Runner\ndef test_runner():\n    assert Runner('ok')\n",
        encoding="utf-8",
    )
    return root


def evaluate_ast_accuracy(tmp_path: Path) -> dict:
    repo = _build_manual_repo(tmp_path / "ast_gt_repo")
    ws = tmp_path / "ast_ws"
    ws.mkdir(parents=True, exist_ok=True)
    report = ASTAnalyzer(repo, ws).analyze()

    mods = {m.module_name: m for m in report.modules}
    checks = []

    # 1. Exact module set including testing.py (must NOT be excluded)
    expected_mods = {"samplepkg", "samplepkg.core", "samplepkg.helpers", "samplepkg.testing", "samplepkg.type_only"}
    checks.append({
        "check": "module_discovery_and_testing_py",
        "expected": sorted(expected_mods),
        "actual": sorted(mods.keys()),
        "passed": set(mods.keys()) == expected_mods,
    })

    # 2. TYPE_CHECKING imports separated from runtime imports (module-normalized graph)
    core = mods["samplepkg.core"]
    runtime_mods = sorted(report.import_graph.get("samplepkg.core", []))
    known_mods = set(mods.keys())
    type_only_mods = sorted(t for t in core.type_imports if t in known_mods)
    checks.append({
        "check": "runtime_vs_type_checking_imports",
        "expected_runtime": ["samplepkg.helpers", "samplepkg.testing"],
        "actual_runtime": runtime_mods,
        "expected_type_only": ["samplepkg.type_only"],
        "actual_type_only": type_only_mods,
        "passed": (
            runtime_mods == ["samplepkg.helpers", "samplepkg.testing"]
            and type_only_mods == ["samplepkg.type_only"]
        ),
    })

    # 3. Exact classes, functions, __init__ params, hook methods
    runner_cls = next(c for c in core.classes if c.name == "Runner")
    checks.append({
        "check": "class_methods_and_init_signature",
        "expected_methods": ["__init__", "invoke"],
        "actual_methods": runner_cls.methods,
        "expected_init_params": ["self", "name", "strict"],
        "actual_init_params": runner_cls.method_signatures.get("__init__"),
        "passed": (
            runner_cls.methods == ["__init__", "invoke"]
            and runner_cls.method_signatures.get("__init__") == ["self", "name", "strict"]
        ),
    })

    # 4. Extension point discovery
    checks.append({
        "check": "extension_point_discovery",
        "expected": ["samplepkg.core.Runner"],
        "actual": report.extension_points,
        "passed": "samplepkg.core.Runner" in report.extension_points,
    })

    # 5. Decorator counting & public functions
    checks.append({
        "check": "decorators_and_public_functions",
        "expected_decorator": "deprecated",
        "actual_decorator_count": report.decorator_usage.get("deprecated", 0),
        "passed": (
            report.decorator_usage.get("deprecated", 0) == 1
            and "samplepkg.core.public_entry" in report.all_public_functions
        ),
    })

    # 6. Cyclomatic complexity > 1 on branching `public_entry`
    fn_entry = next(f for f in core.functions if f.name == "public_entry")
    checks.append({
        "check": "branch_complexity_accuracy",
        "expected_min_cc": 4,
        "actual_cc": fn_entry.complexity,
        "passed": fn_entry.complexity >= 4,
    })

    return {
        "component": "ASTAnalyzer",
        "all_passed": all(c["passed"] for c in checks),
        "checks": checks,
    }


def test_ast_analyzer_matches_manual_ground_truth(tmp_path: Path):
    res = evaluate_ast_accuracy(tmp_path)
    for chk in res["checks"]:
        assert chk["passed"], f"AST ground-truth mismatch in {chk}"
