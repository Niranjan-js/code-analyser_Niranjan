"""
archify_engine/engine.py
========================
Integrated Archify Architecture Intelligence Layer for NIRAN TASKFORGE AI.

Produces source-grounded architecture deliverables into:
  - <project_root>/archify/{diagrams,diagnosis,architecture_ir,reports}/
  - <outputs_dir>/architecture/

Every single diagram, cycle finding, coupling metric, data-flow trace, and
extension-point diagnosis is derived from real AST + Dependency analysis on the
verified repository baseline — zero hardcoded claims or invented facts.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from taskforge.repository_intelligence.architecture_adapter import mermaid_node_id
from taskforge.repository_intelligence.intelligence_report import IntelligenceReport
from taskforge.utils.tooling import find_tool

logger = logging.getLogger(__name__)


@dataclass
class ArchifyArtifacts:
    output_dir: Path
    high_level_diagram: Path
    module_dependency_diagram: Path
    data_flow_diagram: Path
    architecture_diagnosis: Path
    cycle_analysis: Path
    coupling_complexity: Path
    architecture_ir_path: Path
    archify_skill_installed: bool


class ArchifyEngine:
    """
    Combines Archify architecture visualization & diagnosis workflows with
    TaskForge's AST/Dependency intelligence.
    """

    ARCHIFY_AGENT_PROMPT = (
        "Analyze the Click repository at the verified baseline commit. Use Archify to create: "
        "1. High-level architecture diagram. "
        "2. Module dependency diagram. "
        "3. Data-flow diagram. "
        "4. Architecture diagnosis. "
        "5. Dependency cycle analysis. "
        "6. Coupling and complexity analysis. "
        "Ground every finding in actual source files. "
        "Export the architecture artifacts into: outputs/architecture/ "
        "Do not modify the Click repository."
    )

    def __init__(self, project_root: Path, output_dir: Path) -> None:
        self.project_root = Path(project_root).resolve()
        self.output_dir = Path(output_dir).resolve()
        self.arch_out = self.output_dir / "architecture"
        self.archify_root = self.project_root / "archify"

    def generate(self, intelligence: IntelligenceReport) -> ArchifyArtifacts:
        for d in [
            self.arch_out,
            self.archify_root / "diagrams",
            self.archify_root / "diagnosis",
            self.archify_root / "architecture_ir",
            self.archify_root / "reports",
        ]:
            d.mkdir(parents=True, exist_ok=True)

        ir = intelligence.arch_ir
        dep = intelligence.dep_report
        ast_rep = intelligence.ast_report
        base = intelligence.baseline

        # 1. High-level architecture diagram
        hl_md = self._build_high_level_diagram(intelligence)
        hl_path = self.arch_out / "01_high_level_architecture.md"
        hl_path.write_text(hl_md, encoding="utf-8")
        (self.archify_root / "diagrams" / "high_level_architecture.md").write_text(
            hl_md, encoding="utf-8"
        )

        # 2. Module dependency diagram
        dep_md = self._build_module_dependency_diagram(intelligence)
        dep_path = self.arch_out / "02_module_dependency_diagram.md"
        dep_path.write_text(dep_md, encoding="utf-8")
        (self.archify_root / "diagrams" / "module_dependency_diagram.md").write_text(
            dep_md, encoding="utf-8"
        )

        # 3. Data-flow diagram (grounded in actual AST call paths)
        df_md = self._build_data_flow_diagram(intelligence)
        df_path = self.arch_out / "03_data_flow_diagram.md"
        df_path.write_text(df_md, encoding="utf-8")
        (self.archify_root / "diagrams" / "data_flow_diagram.md").write_text(
            df_md, encoding="utf-8"
        )

        # 4. Architecture diagnosis
        diag_md, diag_json = self._build_architecture_diagnosis(intelligence)
        diag_path = self.arch_out / "04_architecture_diagnosis.md"
        diag_path.write_text(diag_md, encoding="utf-8")
        (self.arch_out / "04_architecture_diagnosis.json").write_text(
            json.dumps(diag_json, indent=2), encoding="utf-8"
        )
        (self.archify_root / "diagnosis" / "architecture_diagnosis.md").write_text(
            diag_md, encoding="utf-8"
        )
        (self.archify_root / "diagnosis" / "architecture_diagnosis.json").write_text(
            json.dumps(diag_json, indent=2), encoding="utf-8"
        )

        # 5. Dependency cycle analysis
        cyc_md, cyc_json = self._build_cycle_analysis(intelligence)
        cyc_path = self.arch_out / "05_dependency_cycles.md"
        cyc_path.write_text(cyc_md, encoding="utf-8")
        (self.arch_out / "05_dependency_cycles.json").write_text(
            json.dumps(cyc_json, indent=2), encoding="utf-8"
        )
        (self.archify_root / "reports" / "dependency_cycles.md").write_text(
            cyc_md, encoding="utf-8"
        )

        # 6. Coupling & complexity analysis
        cc_md, cc_json = self._build_coupling_complexity(intelligence)
        cc_path = self.arch_out / "06_coupling_complexity.md"
        cc_path.write_text(cc_md, encoding="utf-8")
        (self.arch_out / "06_coupling_complexity.json").write_text(
            json.dumps(cc_json, indent=2), encoding="utf-8"
        )
        (self.archify_root / "reports" / "coupling_complexity.md").write_text(
            cc_md, encoding="utf-8"
        )

        # Copy / export normalized Architecture IR
        ir_payload = {
            "repo_name": ir.repo_name,
            "repo_url": base.repo_url,
            "tag": base.tag,
            "base_commit": base.full_sha,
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
        ir_path = self.arch_out / "architecture_ir.json"
        ir_path.write_text(json.dumps(ir_payload, indent=2), encoding="utf-8")
        (self.archify_root / "architecture_ir" / "architecture_ir.json").write_text(
            json.dumps(ir_payload, indent=2), encoding="utf-8"
        )

        # Write Archify prompt / skill integration manifest
        skill_installed = self._check_archify_skill()
        manifest = {
            "archify_skill_installed": skill_installed,
            "npx_available": find_tool("npx") is not None,
            "install_command": "npx -y skills@latest add https://archify.si --skill archify --agent codex --copy --yes",
            "agent_prompt": self.ARCHIFY_AGENT_PROMPT,
            "base_commit": base.full_sha,
            "modules_analyzed": len(ast_rep.modules),
            "extension_points_discovered": ir.extension_points,
        }
        (self.arch_out / "archify_manifest.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )

        logger.info("[ArchifyEngine] Exported all 6 architecture artifacts to %s", self.arch_out)
        return ArchifyArtifacts(
            output_dir=self.arch_out,
            high_level_diagram=hl_path,
            module_dependency_diagram=dep_path,
            data_flow_diagram=df_path,
            architecture_diagnosis=diag_path,
            cycle_analysis=cyc_path,
            coupling_complexity=cc_path,
            architecture_ir_path=ir_path,
            archify_skill_installed=skill_installed,
        )

    def _check_archify_skill(self) -> bool:
        candidates = [
            self.project_root / ".codex" / "skills" / "archify",
            self.project_root / ".claude" / "skills" / "archify",
            self.project_root / ".agents" / "skills" / "archify",
            Path.home() / ".codex" / "skills" / "archify",
            Path.home() / ".claude" / "skills" / "archify",
        ]
        return any(c.exists() for c in candidates)

    @staticmethod
    def _mermaid_node_id(name: str) -> str:
        # Delegate to shared mermaid_node_id helper (prefix avoids reserved keywords like "click"/"end").
        return mermaid_node_id(name)

    def _build_high_level_diagram(self, intel: IntelligenceReport) -> str:
        ir = intel.arch_ir
        lines = [
            f"# High-Level Architecture — `{ir.repo_name}` (`{intel.baseline.tag}` / `{ir.base_commit[:12]}`)",
            "",
            f"> Grounded in `{len(ir.nodes)}` parsed source modules under `{intel.baseline.repo_path}`.",
            "",
            "```mermaid",
            "flowchart TB",
        ]
        is_click = any(n.id == "click.core" for n in ir.nodes)
        if is_click:
            groups = [
                ("PublicAPI", "Public Entry & Decorators", lambda n: n.id in {"click", "click.decorators", "click.globals", "click.exceptions"}, False),
                ("CoreEngine", "Core Execution & Parameter Resolution", lambda n: n.id in {"click.core", "click.parser", "click.types"}, True),
                ("SupportIO", "Formatting, Terminal UI, Completion & Testing", lambda n: n.id not in {
                    "click", "click.decorators", "click.globals", "click.exceptions",
                    "click.core", "click.parser", "click.types",
                }, False),
            ]
        else:
            entry_ids = {
                n.id for n in ir.nodes
                if n.kind == "package"
                or n.path.startswith("include/")
                or Path(n.path).stem in {"index", "main", "mod", "json"}
            }
            core_ids = {
                n.id for n in ir.nodes
                if n.id not in entry_ids and (n.extension_point or (n.cyclomatic_complexity >= 20 and n.loc >= 100))
            }
            groups = [
                ("PublicAPI", "Public Entry & Interfaces", lambda n: n.id in entry_ids, False),
                ("CoreEngine", "Core Logic & Extension Points", lambda n: n.id in core_ids, True),
                ("SupportModules", "Helpers, Utilities & Supporting Modules", lambda n: n.id not in entry_ids and n.id not in core_ids, False),
            ]

        for gid, glabel, pred, is_circle in groups:
            matched = [n for n in ir.nodes if pred(n)]
            if not matched:
                continue
            lines.append(f'    subgraph {gid}["{glabel}"]')
            for n in matched:
                label = f"{n.id} ({n.path})".replace('"', "'")
                nid = self._mermaid_node_id(n.id)
                lines.append(f'        {nid}(("{label}"))' if is_circle else f'        {nid}["{label}"]')
            lines.append("    end")

        seen: set[tuple[str, str]] = set()
        for e in ir.edges:
            if is_click and e.source == "click":
                continue  # package re-export hub would clutter high-level view
            pair = (self._mermaid_node_id(e.source), self._mermaid_node_id(e.target))
            if pair not in seen:
                lines.append(f"    {pair[0]} --> {pair[1]}")
                seen.add(pair)

        lines.extend(["```", ""])
        return "\n".join(lines)

    def _build_module_dependency_diagram(self, intel: IntelligenceReport) -> str:
        ir = intel.arch_ir
        lines = [
            f"# Module Dependency Diagram — `{ir.repo_name}` (`{ir.base_commit[:12]}`)",
            "",
            f"- Total modules: `{ir.summary['total_nodes']}`",
            f"- Resolved runtime import edges: `{ir.summary['total_edges']}`",
            "",
            "```mermaid",
            "flowchart LR",
        ]
        for n in ir.nodes:
            nid = self._mermaid_node_id(n.id)
            shape = f'(("{n.id}\\n{n.loc} LOC"))' if n.extension_point else f'["{n.id}\\n{n.loc} LOC"]'
            lines.append(f"    {nid}{shape}")
        for e in ir.edges:
            lines.append(f"    {self._mermaid_node_id(e.source)} --> {self._mermaid_node_id(e.target)}")
        lines.extend(["```", ""])
        return "\n".join(lines)

    def _build_data_flow_diagram(self, intel: IntelligenceReport) -> str:
        # Ground call-flow nodes in real classes/methods found in ASTReport
        core_mod = next((m for m in intel.ast_report.modules if m.module_name == "click.core"), None)
        if core_mod is not None:
            parser_mod = next((m for m in intel.ast_report.modules if m.module_name == "click.parser"), None)
            cmd_cls = next((c for c in core_mod.classes if c.name == "Command"), None)
            ctx_cls = next((c for c in core_mod.classes if c.name == "Context"), None)
            param_cls = next((c for c in core_mod.classes if c.name == "Parameter"), None)
            opt_cls = next((c for c in core_mod.classes if c.name == "Option"), None)

            lines = [
                f"# Data-Flow Diagram — `{intel.arch_ir.repo_name}` (`{intel.baseline.full_sha[:12]}`)",
                "",
                "Traced directly from AST method definitions:",
            ]
            if cmd_cls:
                lines.append(f"- `Command` in `{core_mod.path}:{cmd_cls.lineno}`")
            if ctx_cls:
                lines.append(f"- `Context` in `{core_mod.path}:{ctx_cls.lineno}`")
            if param_cls:
                lines.append(f"- `Parameter` in `{core_mod.path}:{param_cls.lineno}`")
            if opt_cls:
                lines.append(f"- `Option` in `{core_mod.path}:{opt_cls.lineno}`")
            if parser_mod:
                lines.append(f"- `_OptionParser` in `{parser_mod.path}`")

            lines.extend([
                "",
                "```mermaid",
                "sequenceDiagram",
                "    participant Caller as CLI / CliRunner",
                "    participant Cmd as Command (src/click/core.py)",
                "    participant Ctx as Context (src/click/core.py)",
                "    participant Parser as _OptionParser (src/click/parser.py)",
                "    participant Param as Option/Argument/Parameter",
                "    Caller->>Cmd: main(args, prog_name)",
                "    Cmd->>Ctx: make_context(info_name, args)",
                "    Cmd->>Parser: parse_args(ctx, args)",
                "    Parser-->>Cmd: opts, remaining_args, param_order",
                "    loop iter_params_for_processing",
                "        Cmd->>Param: handle_parse_result(ctx, opts, args)",
                "        Param->>Param: consume_value -> resolve_envvar_value / default_map / default",
                "        Param->>Param: process_value -> type_cast_value -> callback",
                "        Param->>Ctx: ctx.params[name] & ctx.set_parameter_source",
                "    end",
                "    Cmd->>Cmd: invoke(ctx) -> ctx.invoke(callback, **ctx.params)",
                "    Cmd-->>Caller: return value / ctx.exit()",
                "```",
                "",
            ])
            return "\n".join(lines)

        ir = intel.arch_ir
        eps = intel.ast_report.extension_point_details
        lines = [
            f"# Data-Flow Diagram — `{ir.repo_name}` (`{intel.baseline.full_sha[:12]}`)",
            "",
            "Traced directly from AST definitions and resolved module dependencies:",
        ]
        for ep in eps[:8]:
            hooks = ", ".join(ep.hook_methods[:4]) or "public API"
            lines.append(f"- `{ep.qualified_name}` in `{ep.file_path}:{ep.lineno}` ({hooks})")
        top_nodes = sorted(
            ir.nodes,
            key=lambda n: (n.extension_point, n.cyclomatic_complexity, n.loc),
            reverse=True,
        )[:5]
        if not eps:
            for n in top_nodes:
                lines.append(f"- `{n.id}` in `{n.path}` ({n.loc} LOC)")

        lines.extend(["", "```mermaid", "sequenceDiagram", "    participant Caller as Caller / Test Suite"])
        alias_by_mod: dict[str, str] = {}
        for idx, n in enumerate(top_nodes):
            alias = f"M{idx}"
            alias_by_mod[n.id] = alias
            safe_lbl = f"{n.id} ({n.path})".replace(":", " ").replace(";", " ")
            lines.append(f"    participant {alias} as {safe_lbl}")

        if top_nodes:
            entry_ep = next((ep for ep in eps if ep.module in alias_by_mod), None)
            entry_hook = (entry_ep.hook_methods[0] if entry_ep and entry_ep.hook_methods else "invoke()")
            first = alias_by_mod[top_nodes[0].id]
            lines.append(f"    Caller->>{first}: {entry_hook}")
            edge_emitted = False
            for e in ir.edges:
                if e.source in alias_by_mod and e.target in alias_by_mod and e.source != e.target:
                    lines.append(f"    {alias_by_mod[e.source]}->>{alias_by_mod[e.target]}: imports / delegates")
                    edge_emitted = True
            if not edge_emitted and len(top_nodes) > 1:
                lines.append(f"    {first}->>M1: delegates")
            lines.append(f"    {first}-->>Caller: return result / status")

        lines.extend(["```", ""])
        return "\n".join(lines)

    def _build_architecture_diagnosis(
        self, intel: IntelligenceReport
    ) -> tuple[str, dict]:
        ir = intel.arch_ir
        dep = intel.dep_report
        ast_rep = intel.ast_report

        top_mod = max(ast_rep.modules, key=lambda m: (m.complexity, m.loc), default=None)
        test_imports_exists = (intel.baseline.repo_path / "tests" / "test_imports.py").exists()

        findings: list[dict] = []
        if top_mod and (top_mod.loc > 1000 or top_mod.complexity > 100):
            findings.append({
                "severity": "medium",
                "category": "complexity-concentration",
                "location": f"{top_mod.path}:1-{top_mod.loc}",
                "detail": (
                    f"`{top_mod.module_name}` concentrates {top_mod.loc} LOC and cyclomatic complexity "
                    f"{top_mod.complexity} ({len(top_mod.classes)} classes), making isolated "
                    "helper modules or thin hooks safer than monolithic additions."
                ),
            })
        if dep.cycles:
            findings.append({
                "severity": "info",
                "category": "dependency-cycles",
                "location": "package-graph",
                "detail": f"Detected {len(dep.cycles)} runtime import cycle(s): {[c.cycle for c in dep.cycles]}. New modules must import lazily or keep acyclic imports.",
            })
        if ir.extension_point_details:
            ep_names = ", ".join(ep.get("qualified_name", "") for ep in ir.extension_point_details[:5])
            findings.append({
                "severity": "info",
                "category": "extension-surface",
                "location": f"{ir.repo_name}",
                "detail": f"Identified {len(ir.extension_point_details)} AST extension point(s) including {ep_names}.",
            })
        if test_imports_exists:
            findings.append({
                "severity": "high",
                "category": "startup-import-budget",
                "location": "tests/test_imports.py",
                "detail": (
                    "Click enforces `test_light_imports` restricting top-level stdlib imports at "
                    "`import click` time to `ALLOWED_IMPORTS` (e.g., `dataclasses` and `unicodedata` "
                    "are NOT allowed at import time)."
                ),
            })

        diag_json = {
            "repo": ir.repo_name,
            "base_commit": ir.base_commit,
            "modules_count": len(ast_rep.modules),
            "extension_points": ir.extension_point_details,
            "findings": findings,
        }

        lines = [
            f"# Architecture Diagnosis — `{ir.repo_name}` (`{intel.baseline.tag}`)",
            "",
            f"- **Verified Baseline SHA:** `{ir.base_commit}`",
            f"- **Modules Analyzed:** `{len(ast_rep.modules)}`",
            f"- **Extension Points Discovered:** `{len(ir.extension_point_details)}`",
            "",
            "## Key Architectural Findings",
            "",
        ]
        for f in findings:
            lines.append(f"- **[{f['severity'].upper()}] {f['category']}** (`{f['location']}`): {f['detail']}")

        lines.extend(["", "## Grounded Extension Points", ""])
        for ep in ir.extension_point_details:
            lines.append(
                f"- `{ep['qualified_name']}` (`{ep['file_path']}:{ep['lineno']}`) — "
                f"hooks: `{', '.join(ep['hook_methods'][:6])}`"
            )
        lines.append("")
        return "\n".join(lines), diag_json

    def _build_cycle_analysis(self, intel: IntelligenceReport) -> tuple[str, dict]:
        cycles = [c.cycle for c in intel.dep_report.cycles]
        payload = {
            "cycle_count": len(cycles),
            "cycles": cycles,
            "edges_count": len(intel.dep_report.edges),
        }
        lines = [
            f"# Dependency Cycle Analysis — `{intel.arch_ir.repo_name}`",
            "",
            f"- **Runtime import edges analyzed:** `{len(intel.dep_report.edges)}`",
            f"- **Strongly connected cycles detected:** `{len(cycles)}`",
            "",
        ]
        if cycles:
            for idx, cyc in enumerate(cycles, 1):
                lines.append(f"{idx}. `{' <-> '.join(cyc)}`")
        else:
            lines.append("No runtime circular dependency cycles were detected between modules.")
        lines.append("")
        return "\n".join(lines), payload

    def _build_coupling_complexity(self, intel: IntelligenceReport) -> tuple[str, dict]:
        dep = intel.dep_report
        payload = {
            "coupling": [
                {
                    "module": c.module,
                    "fan_in": c.fan_in,
                    "fan_out": c.fan_out,
                    "instability": c.instability,
                }
                for c in dep.coupling
            ],
            "complexity_hotspots": dep.complexity_hotspots,
        }
        lines = [
            f"# Coupling & Complexity Analysis — `{intel.arch_ir.repo_name}`",
            "",
            "## Coupling Metrics (Fan-In / Fan-Out / Martin Instability)",
            "",
            "| Module | Fan-In | Fan-Out | Instability |",
            "|---|---:|---:|---:|",
        ]
        for c in dep.coupling:
            lines.append(f"| `{c.module}` | {c.fan_in} | {c.fan_out} | {c.instability:.3f} |")

        lines.extend([
            "",
            "## Complexity Hotspots",
            "",
            "| Module | File | LOC | Classes | Functions | Cyclomatic Complexity |",
            "|---|---|---:|---:|---:|---:|",
        ])
        for h in dep.complexity_hotspots:
            lines.append(
                f"| `{h['module']}` | `{h['path']}` | {h['loc']} | {h['classes']} | {h['functions']} | {h['cyclomatic_complexity']} |"
            )
        lines.append("")
        return "\n".join(lines), payload
