"""
architecture_adapter.py
=======================
Converts real AST + dependency findings into a normalized Architecture IR
(Intermediate Representation) consumed by Archify and the Task Generation Engine.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from taskforge.repository_intelligence.ast_analyzer import ASTReport
from taskforge.repository_intelligence.dependency_analyzer import DependencyReport

logger = logging.getLogger(__name__)


@dataclass
class ComponentNode:
    id: str
    label: str
    path: str
    kind: str
    loc: int
    cyclomatic_complexity: int
    public_api: list[str]
    classes: list[str]
    extension_point: bool
    has_tests: bool


@dataclass
class ComponentEdge:
    source: str
    target: str
    relation: str


@dataclass
class ArchitectureIR:
    repo_name: str
    base_commit: str
    nodes: list[ComponentNode]
    edges: list[ComponentEdge]
    extension_points: list[str]
    extension_point_details: list[dict]
    hotspots: list[str]
    cycles: list[list[str]]
    summary: dict


def mermaid_node_id(name: str) -> str:
    """Return a Mermaid-safe node identifier prefixed to avoid reserved keywords."""
    return "mod_" + re.sub(r"[^A-Za-z0-9_]", "_", name)


class ArchitectureAdapter:
    """Converts ASTReport + DependencyReport -> normalized ArchitectureIR."""

    def __init__(self, workspace: Path, repo_name: str, base_commit: str) -> None:
        self.workspace = Path(workspace).resolve()
        self.repo_name = repo_name
        self.base_commit = base_commit

    def build_ir(
        self, ast_report: ASTReport, dep_report: DependencyReport
    ) -> ArchitectureIR:
        logger.info("[ArchitectureAdapter] Building Architecture IR ...")

        ep_modules = {ep.module for ep in ast_report.extension_point_details}

        nodes: list[ComponentNode] = []
        for m in ast_report.modules:
            pub_api = [fn.name for fn in m.functions if not fn.name.startswith("_")]
            cls_names = [cls.name for cls in m.classes if not cls.name.startswith("_")]
            nodes.append(
                ComponentNode(
                    id=m.module_name,
                    label=m.module_name.split(".")[-1] or m.module_name,
                    path=m.path,
                    kind="package" if m.is_package else "module",
                    loc=m.loc,
                    cyclomatic_complexity=m.complexity,
                    public_api=pub_api,
                    classes=cls_names,
                    extension_point=m.module_name in ep_modules,
                    has_tests=m.has_tests,
                )
            )

        edges = [
            ComponentEdge(source=src, target=tgt, relation="imports")
            for src, tgt in dep_report.edges
        ]

        hotspots = [h["module"] for h in dep_report.complexity_hotspots[:5]]
        cycles = [c.cycle for c in dep_report.cycles]

        ep_details = [
            {
                "qualified_name": ep.qualified_name,
                "module": ep.module,
                "class_name": ep.class_name,
                "file_path": ep.file_path,
                "lineno": ep.lineno,
                "hook_methods": ep.hook_methods,
                "init_params": ep.init_params,
                "bases": ep.bases,
            }
            for ep in ast_report.extension_point_details
        ]

        summary = {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "extension_points": len(ast_report.extension_points),
            "extension_point_modules": sorted(ep_modules),
            "hotspots": hotspots,
            "cycles": len(cycles),
        }

        ir = ArchitectureIR(
            repo_name=self.repo_name,
            base_commit=self.base_commit,
            nodes=nodes,
            edges=edges,
            extension_points=list(ast_report.extension_points),
            extension_point_details=ep_details,
            hotspots=hotspots,
            cycles=cycles,
            summary=summary,
        )

        self._persist_ir(ir)
        self._generate_mermaid(ir)
        logger.info(
            "[ArchitectureAdapter] IR built: %d nodes, %d edges, %d extension points.",
            len(nodes), len(edges), len(ir.extension_points),
        )
        return ir

    def _persist_ir(self, ir: ArchitectureIR) -> None:
        data = {
            "repo_name": ir.repo_name,
            "base_commit": ir.base_commit,
            "nodes": [
                {
                    "id": n.id,
                    "label": n.label,
                    "path": n.path,
                    "kind": n.kind,
                    "loc": n.loc,
                    "cyclomatic_complexity": n.cyclomatic_complexity,
                    "public_api": n.public_api,
                    "classes": n.classes,
                    "extension_point": n.extension_point,
                    "has_tests": n.has_tests,
                }
                for n in ir.nodes
            ],
            "edges": [
                {"source": e.source, "target": e.target, "relation": e.relation}
                for e in ir.edges
            ],
            "extension_points": ir.extension_points,
            "extension_point_details": ir.extension_point_details,
            "hotspots": ir.hotspots,
            "cycles": ir.cycles,
            "summary": ir.summary,
        }
        out = self.workspace / "architecture_ir.json"
        out.write_text(json.dumps(data, indent=2), encoding="utf-8")
        logger.info("[ArchitectureAdapter] IR written to %s", out)

    def _generate_mermaid(self, ir: ArchitectureIR) -> None:
        lines = ["```mermaid", "flowchart TD"]
        for n in ir.nodes:
            node_id = mermaid_node_id(n.id)
            safe_id = n.id.replace('"', "'")
            if n.extension_point:
                lines.append(f'    {node_id}(("{safe_id}"))')
            else:
                lines.append(f'    {node_id}["{safe_id}"]')

        seen_edges: set[tuple[str, str]] = set()
        for e in ir.edges:
            src = mermaid_node_id(e.source)
            tgt = mermaid_node_id(e.target)
            key = (src, tgt)
            if key not in seen_edges:
                lines.append(f"    {src} --> {tgt}")
                seen_edges.add(key)

        lines.append("```")
        out = self.workspace / "architecture_mermaid.md"
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        logger.info("[ArchitectureAdapter] Mermaid diagram written to %s", out)
