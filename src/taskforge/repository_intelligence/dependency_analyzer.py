"""
dependency_analyzer.py
======================
Builds a real intra-package import graph from resolved AST imports and detects:
  - dependency cycles via Tarjan's Strongly Connected Components
  - coupling metrics (fan-in, fan-out, Martin instability)
  - cyclomatic complexity + LOC hotspots
  - modules with zero inbound internal imports (entry points / candidates)
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from taskforge.repository_intelligence.ast_analyzer import ASTReport, ModuleInfo

logger = logging.getLogger(__name__)


@dataclass
class DependencyCycle:
    cycle: list[str]


@dataclass
class CouplingMetrics:
    module: str
    fan_in: int
    fan_out: int
    instability: float


@dataclass
class DependencyReport:
    cycles: list[DependencyCycle]
    coupling: list[CouplingMetrics]
    complexity_hotspots: list[dict]
    dead_code_candidates: list[str]
    edges: list[tuple[str, str]]
    summary: dict


class DependencyAnalyzer:
    """Analyses real intra-package dependency structure from an ASTReport."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = Path(workspace).resolve()

    def analyze(self, ast_report: ASTReport) -> DependencyReport:
        logger.info("[DependencyAnalyzer] Building resolved intra-package import graph ...")

        known = {m.module_name for m in ast_report.modules}
        graph: dict[str, set[str]] = defaultdict(set)

        for m in ast_report.modules:
            for target in m.imports:
                if target in known and target != m.module_name:
                    graph[m.module_name].add(target)

        edges = sorted(
            (src, tgt) for src, targets in graph.items() for tgt in targets
        )
        cycles = self._detect_cycles(graph, known)
        coupling = self._compute_coupling(graph, known)
        hotspots = self._complexity_hotspots(ast_report.modules)
        dead = self._dead_code_candidates(graph, known)

        summary = {
            "total_modules": len(known),
            "total_edges": len(edges),
            "cycle_count": len(cycles),
            "max_fan_in": max((c.fan_in for c in coupling), default=0),
            "max_fan_out": max((c.fan_out for c in coupling), default=0),
            "unreferenced_modules": len(dead),
        }

        report = DependencyReport(
            cycles=cycles,
            coupling=coupling,
            complexity_hotspots=hotspots,
            dead_code_candidates=dead,
            edges=edges,
            summary=summary,
        )
        self._persist(report)
        logger.info(
            "[DependencyAnalyzer] Done. %d edges, %d cycles, %d modules.",
            len(edges), len(cycles), len(known),
        )
        return report

    def _detect_cycles(
        self, graph: dict[str, set[str]], nodes: set[str]
    ) -> list[DependencyCycle]:
        index_counter = [0]
        stack: list[str] = []
        lowlinks: dict[str, int] = {}
        index: dict[str, int] = {}
        on_stack: dict[str, bool] = {}
        sccs: list[list[str]] = []

        def strongconnect(v: str) -> None:
            index[v] = lowlinks[v] = index_counter[0]
            index_counter[0] += 1
            stack.append(v)
            on_stack[v] = True
            for w in sorted(graph.get(v, ())):
                if w not in index:
                    strongconnect(w)
                    lowlinks[v] = min(lowlinks[v], lowlinks[w])
                elif on_stack.get(w, False):
                    lowlinks[v] = min(lowlinks[v], index[w])
            if lowlinks[v] == index[v]:
                scc: list[str] = []
                while True:
                    w = stack.pop()
                    on_stack[w] = False
                    scc.append(w)
                    if w == v:
                        break
                if len(scc) > 1:
                    sccs.append(sorted(scc))

        for v in sorted(nodes):
            if v not in index:
                strongconnect(v)

        return [DependencyCycle(cycle=scc) for scc in sccs]

    def _compute_coupling(
        self, graph: dict[str, set[str]], nodes: set[str]
    ) -> list[CouplingMetrics]:
        fan_in: dict[str, int] = defaultdict(int)
        fan_out: dict[str, int] = defaultdict(int)
        for src, dests in graph.items():
            fan_out[src] += len(dests)
            for dest in dests:
                fan_in[dest] += 1

        metrics = []
        for mod in sorted(nodes):
            fi = fan_in.get(mod, 0)
            fo = fan_out.get(mod, 0)
            total = fi + fo
            instability = fo / total if total > 0 else 0.0
            metrics.append(
                CouplingMetrics(
                    module=mod,
                    fan_in=fi,
                    fan_out=fo,
                    instability=round(instability, 3),
                )
            )
        return sorted(metrics, key=lambda m: (m.fan_in + m.fan_out, m.module), reverse=True)

    def _complexity_hotspots(self, modules: list[ModuleInfo]) -> list[dict]:
        scored = [
            {
                "module": m.module_name,
                "path": m.path,
                "loc": m.loc,
                "functions": len(m.functions),
                "classes": len(m.classes),
                "cyclomatic_complexity": m.complexity,
                "complexity_score": m.loc + m.complexity * 5 + len(m.classes) * 15,
            }
            for m in modules
        ]
        return sorted(scored, key=lambda x: x["complexity_score"], reverse=True)[:15]

    def _dead_code_candidates(
        self, graph: dict[str, set[str]], nodes: set[str]
    ) -> list[str]:
        imported: set[str] = set()
        for dests in graph.values():
            imported.update(dests)
        return sorted(
            mod for mod in nodes
            if mod not in imported
            and not mod.endswith(("__init__", "__main__"))
            and "." in mod
        )

    def _persist(self, report: DependencyReport) -> None:
        data = {
            "cycles": [{"cycle": c.cycle} for c in report.cycles],
            "edges": [{"source": s, "target": t} for s, t in report.edges],
            "coupling": [
                {
                    "module": c.module,
                    "fan_in": c.fan_in,
                    "fan_out": c.fan_out,
                    "instability": c.instability,
                }
                for c in report.coupling
            ],
            "complexity_hotspots": report.complexity_hotspots,
            "dead_code_candidates": report.dead_code_candidates,
            "summary": report.summary,
        }
        out = self.workspace / "dependency_analysis.json"
        out.write_text(json.dumps(data, indent=2), encoding="utf-8")
        logger.info("[DependencyAnalyzer] Report written to %s", out)
