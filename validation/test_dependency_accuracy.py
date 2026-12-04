"""
validation/test_dependency_accuracy.py
======================================
Independent ground-truth validation of `DependencyAnalyzer`, `ArchitectureAdapter`,
and `ArchifyEngine` against a manually constructed 6-module import graph containing
two independent SCC cycles, fan-in/fan-out hubs, Martin instability, and Mermaid IDs.
"""

from __future__ import annotations

import json
from pathlib import Path

from taskforge.archify_engine.engine import ArchifyEngine
from taskforge.repository_intelligence.architecture_adapter import ArchitectureAdapter
from taskforge.repository_intelligence.ast_analyzer import ASTAnalyzer
from taskforge.repository_intelligence.dependency_analyzer import DependencyAnalyzer
from taskforge.repository_intelligence.git_analyzer import GitBaseline
from taskforge.repository_intelligence.intelligence_report import IntelligenceReport


def _build_cyclic_graph_repo(root: Path) -> Path:
    pkg = root / "src" / "click"  # includes reserved-keyword module `click`
    pkg.mkdir(parents=True)
    # Use explicit submodule imports so edges reflect exact direct module links
    (pkg / "__init__.py").write_text(
        "from .mod_a import A\nfrom .mod_c import C\n", encoding="utf-8"
    )
    # 2-node SCC: mod_a <-> mod_b
    (pkg / "mod_a.py").write_text(
        "from .mod_b import B\nclass A:\n    def invoke(self):\n        return 1\n", encoding="utf-8"
    )
    (pkg / "mod_b.py").write_text(
        "from .mod_a import A\nfrom .leaf import VALUE\nclass B:\n    pass\n", encoding="utf-8"
    )
    # 3-node SCC: mod_c -> mod_d -> mod_e -> mod_c
    (pkg / "mod_c.py").write_text("from .mod_d import D\nclass C:\n    pass\n", encoding="utf-8")
    (pkg / "mod_d.py").write_text("from .mod_e import E\nclass D:\n    pass\n", encoding="utf-8")
    (pkg / "mod_e.py").write_text("from .mod_c import C\nclass E:\n    pass\n", encoding="utf-8")
    (pkg / "leaf.py").write_text("VALUE = 1\n", encoding="utf-8")
    return root


def evaluate_dependency_accuracy(tmp_path: Path) -> dict:
    repo = _build_cyclic_graph_repo(tmp_path / "dep_gt_repo")
    ws = tmp_path / "dep_ws"
    out = tmp_path / "dep_out"
    ws.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)

    ast_rep = ASTAnalyzer(repo, ws).analyze()
    dep_rep = DependencyAnalyzer(ws).analyze(ast_rep)

    expected_edges = {
        ("click", "click.mod_a"),
        ("click", "click.mod_c"),
        ("click.mod_a", "click.mod_b"),
        ("click.mod_b", "click.mod_a"),
        ("click.mod_b", "click.leaf"),
        ("click.mod_c", "click.mod_d"),
        ("click.mod_d", "click.mod_e"),
        ("click.mod_e", "click.mod_c"),
    }
    expected_cycles = [
        ["click.mod_a", "click.mod_b"],
        ["click.mod_c", "click.mod_d", "click.mod_e"],
    ]
    actual_cycles = sorted(c.cycle for c in dep_rep.cycles)
    coupling_map = {c.module: c for c in dep_rep.coupling}

    checks = [
        {
            "check": "exact_directed_edges",
            "expected_count": len(expected_edges),
            "actual_count": len(dep_rep.edges),
            "passed": set(dep_rep.edges) == expected_edges,
        },
        {
            "check": "tarjan_scc_cycles",
            "expected": expected_cycles,
            "actual": actual_cycles,
            "passed": actual_cycles == expected_cycles,
        },
        {
            "check": "fan_in_fan_out_and_instability",
            "click_expected": {"fi": 0, "fo": 2, "instability": 1.0},
            "click_actual": {
                "fi": coupling_map["click"].fan_in,
                "fo": coupling_map["click"].fan_out,
                "instability": coupling_map["click"].instability,
            },
            "leaf_expected": {"fi": 1, "fo": 0, "instability": 0.0},
            "leaf_actual": {
                "fi": coupling_map["click.leaf"].fan_in,
                "fo": coupling_map["click.leaf"].fan_out,
                "instability": coupling_map["click.leaf"].instability,
            },
            "passed": (
                coupling_map["click"].fan_in == 0
                and coupling_map["click"].fan_out == 2
                and coupling_map["click"].instability == 1.0
                and coupling_map["click.leaf"].fan_in == 1
                and coupling_map["click.leaf"].fan_out == 0
                and coupling_map["click.leaf"].instability == 0.0
            ),
        },
    ]

    # Also verify ArchitectureAdapter + ArchifyEngine diagrams preserve all edges & escape `click`
    sha = "1" * 40
    ir = ArchitectureAdapter(ws, "click", sha).build_ir(ast_rep, dep_rep)
    baseline = GitBaseline(
        repo_name="click",
        repo_url="https://github.com/pallets/click.git",
        tag="gt-test",
        full_sha=sha,
        repo_path=repo,
        python_exe=Path("python"),
        is_clean=True,
        baseline_tests_passed=True,
    )
    intel = IntelligenceReport(baseline, ast_rep, dep_rep, ir)
    art = ArchifyEngine(tmp_path, out).generate(intel)
    diag_mmd = art.module_dependency_diagram.read_text(encoding="utf-8")
    diag_json = json.loads((out / "architecture" / "05_dependency_cycles.json").read_text(encoding="utf-8"))

    actual_cyc_count = diag_json.get("cycle_count", len(diag_json.get("cycles", [])))
    checks.append({
        "check": "archify_mermaid_escaping_and_cycles",
        "has_mod_click": "mod_click[" in diag_mmd,
        "has_bare_click": "\n    click[" in diag_mmd,
        "cycle_count_in_json": actual_cyc_count,
        "passed": ("mod_click[" in diag_mmd and "\n    click[" not in diag_mmd and actual_cyc_count == 2),
    })

    return {
        "component": "DependencyAnalyzer_and_Archify",
        "all_passed": all(c["passed"] for c in checks),
        "checks": checks,
    }


def test_dependency_and_archify_match_manual_ground_truth(tmp_path: Path):
    res = evaluate_dependency_accuracy(tmp_path)
    for chk in res["checks"]:
        assert chk["passed"], f"Dependency/Archify mismatch in {chk}"
