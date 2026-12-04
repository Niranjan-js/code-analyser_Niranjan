"""
intelligence_report.py
======================
Combines all analysis outputs into a single IntelligenceReport
consumed by ArchifyEngine and the Task Generation Engine.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from taskforge.repository_intelligence.git_analyzer import GitBaseline
from taskforge.repository_intelligence.ast_analyzer import ASTReport
from taskforge.repository_intelligence.dependency_analyzer import DependencyReport
from taskforge.repository_intelligence.architecture_adapter import ArchitectureIR


@dataclass
class IntelligenceReport:
    baseline: GitBaseline
    ast_report: ASTReport
    dep_report: DependencyReport
    arch_ir: ArchitectureIR

    def to_dict(self) -> dict:
        return {
            "repo_name": self.baseline.repo_name,
            "repo": self.baseline.repo_url,
            "tag": self.baseline.tag,
            "base_commit": self.baseline.full_sha,
            "is_clean": self.baseline.is_clean,
            "baseline_tests_passed": self.baseline.baseline_tests_passed,
            "test_summary": self.baseline.test_summary,
            "ast_summary": {
                "modules": len(self.ast_report.modules),
                "public_functions": len(self.ast_report.all_public_functions),
                "public_classes": len(self.ast_report.all_public_classes),
                "extension_points": self.ast_report.extension_points,
                "extension_point_details": self.arch_ir.extension_point_details,
                "decorator_usage": self.ast_report.decorator_usage,
            },
            "dependency_summary": self.dep_report.summary,
            "architecture_summary": self.arch_ir.summary,
        }

    def save(self, workspace: Path) -> Path:
        out = Path(workspace) / "intelligence_report.json"
        out.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return out
