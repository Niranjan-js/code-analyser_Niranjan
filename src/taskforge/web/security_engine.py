"""
security_engine.py
==================
STRIDE Threat Modelling + Attack Tree engine for NIRAN TASKFORGE AI.
Analyses any Architecture IR (nodes, edges, cycles, extension points) and produces:
  - STRIDE threat catalogue per component (data-driven from IR metrics + known patterns)
  - Hierarchical Attack Tree built directly from discovered threats & extension points
  - Risk score matrix (0-100)
  - Prioritised improvement recommendations

All analysis is deterministic when no AI key is provided.
"""

from __future__ import annotations

import hashlib
import re
import time
from typing import Any

from taskforge.utils.tooling import strip_c_style_comments

STRIDE_CATEGORIES = {
    "S": {
        "name": "Spoofing",
        "color": "#95002A",
        "description": "Attacker impersonates a legitimate component or user",
        "icon": "person_off",
    },
    "T": {
        "name": "Tampering",
        "color": "#B45309",
        "description": "Unauthorized modification of code, data or configuration",
        "icon": "edit_off",
    },
    "R": {
        "name": "Repudiation",
        "color": "#7C3AED",
        "description": "Inability to prove actions were or were not performed",
        "icon": "receipt_long",
    },
    "I": {
        "name": "Information Disclosure",
        "color": "#0369A1",
        "description": "Exposure of sensitive information to unauthorized parties",
        "icon": "visibility_off",
    },
    "D": {
        "name": "Denial of Service",
        "color": "#B91C1C",
        "description": "Availability attack that disrupts service",
        "icon": "block",
    },
    "E": {
        "name": "Elevation of Privilege",
        "color": "#065F46",
        "description": "Attacker gains capabilities beyond their authorization",
        "icon": "admin_panel_settings",
    },
}

# Known module-specific threat enrichments (only applied when that exact module is present)
_KNOWN_MODULE_THREATS: dict[str, list[dict[str, Any]]] = {
    "click.core": [
        {
            "stride": "T",
            "title": "Command argument tampering",
            "severity": "HIGH",
            "detail": "Malicious input via CLI arguments can bypass validation in `BaseCommand.make_context`.",
            "mitigation": "Add strict type callbacks and input sanitization before parameter binding.",
        },
        {
            "stride": "D",
            "title": "Recursive group invocation DoS",
            "severity": "MEDIUM",
            "detail": "`Group.invoke` recurses for subcommands; crafted input may cause deep recursion.",
            "mitigation": "Add recursion depth guard in `Group.invoke`.",
        },
        {
            "stride": "E",
            "title": "Context object privilege escalation",
            "severity": "HIGH",
            "detail": "`Context.obj` is untyped; a malicious plugin could replace it with a privileged object.",
            "mitigation": "Type-annotate `Context.obj` and validate on assignment in extension code.",
        },
        {
            "stride": "I",
            "title": "Sensitive value leakage in help text",
            "severity": "LOW",
            "detail": "Default values including secrets may appear in `--help` output.",
            "mitigation": "Use `show_default=False` and `hide_input=True` for sensitive options.",
        },
    ],
    "click.decorators": [
        {
            "stride": "T",
            "title": "Decorator chain injection",
            "severity": "MEDIUM",
            "detail": "Third-party decorators injected into the chain could silently alter option handling.",
            "mitigation": "Validate decorator order and type at application startup.",
        },
        {
            "stride": "R",
            "title": "No command audit trail",
            "severity": "MEDIUM",
            "detail": "No built-in logging of which commands were invoked with which arguments.",
            "mitigation": "Add a `result_callback` audit hook that logs invocations.",
        },
    ],
    "click.testing": [
        {
            "stride": "I",
            "title": "Test credential exposure",
            "severity": "HIGH",
            "detail": "`CliRunner.invoke` captures all stdout; test suites may leak credentials.",
            "mitigation": "Scrub sensitive patterns from `CliRunner` output in CI pipelines.",
        },
        {
            "stride": "T",
            "title": "Mix_stderr bypass in test isolation",
            "severity": "LOW",
            "detail": "With `mix_stderr=True` test assertions on stderr are impossible.",
            "mitigation": "Always use `mix_stderr=False` in security-sensitive test cases.",
        },
    ],
    "click.parser": [
        {
            "stride": "T",
            "title": "Option prefix injection",
            "severity": "MEDIUM",
            "detail": "Custom `token_normalize_func` can remap option names arbitrarily.",
            "mitigation": "Restrict `token_normalize_func` to allow-listed transformations only.",
        },
        {
            "stride": "D",
            "title": "Nargs unbounded accumulation",
            "severity": "LOW",
            "detail": "nargs=-1 arguments accumulate unboundedly from argv.",
            "mitigation": "Add a maximum argument count guard for nargs=-1 options.",
        },
    ],
    "click.types": [
        {
            "stride": "I",
            "title": "Path type traversal",
            "severity": "HIGH",
            "detail": "`click.Path` does not canonicalize paths by default; `../` traversal is possible.",
            "mitigation": "Always use `resolve=True` and validate against an allowed root.",
        },
        {
            "stride": "T",
            "title": "Custom type convert side-effects",
            "severity": "MEDIUM",
            "detail": "Custom `ParamType.convert` can execute arbitrary code during parameter parsing.",
            "mitigation": "Audit and sandbox custom `ParamType` implementations.",
        },
    ],
    "click.formatting": [
        {
            "stride": "I",
            "title": "Terminal escape code injection",
            "severity": "MEDIUM",
            "detail": "User-controlled strings rendered via `HelpFormatter` may inject ANSI escape codes.",
            "mitigation": "Strip ANSI escape codes from user-provided strings before formatting.",
        },
    ],
    "click.globals": [
        {
            "stride": "E",
            "title": "Global context manipulation",
            "severity": "HIGH",
            "detail": "`push_context`/`pop_context` are global thread-local; concurrent threads can corrupt state.",
            "mitigation": "Use context managers and ensure thread-local isolation in multi-threaded CLIs.",
        },
    ],
}


def _severity_score(severity: str) -> int:
    return {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}.get(severity.upper(), 1)


def _extract_cycle_members(arch_ir: dict[str, Any]) -> set[str]:
    members: set[str] = set()
    for cyc in arch_ir.get("cycles", []) or arch_ir.get("scc_cycles", []) or []:
        if isinstance(cyc, list):
            members.update(str(x) for x in cyc)
        elif isinstance(cyc, dict):
            for x in cyc.get("nodes", []) or cyc.get("members", []) or []:
                members.add(str(x))
    return members


def _compute_edge_degrees(edges: list[dict[str, Any]]) -> tuple[dict[str, int], dict[str, int]]:
    inbound: dict[str, int] = {}
    outbound: dict[str, int] = {}
    for e in edges:
        src = e.get("source") or e.get("from") or ""
        dst = e.get("target") or e.get("to") or ""
        if src:
            outbound[src] = outbound.get(src, 0) + 1
        if dst:
            inbound[dst] = inbound.get(dst, 0) + 1
    return inbound, outbound


def _derive_node_threats(
    node: dict[str, Any],
    name: str,
    is_ep: bool,
    loc: int,
    complexity: int,
    in_deg: int,
    out_deg: int,
    in_cycle: bool,
) -> list[dict[str, Any]]:
    """Derive threats genuinely from node metrics, IR topology, and known module patterns."""
    threats: list[dict[str, Any]] = list(_KNOWN_MODULE_THREATS.get(name, []))
    seen_titles = {t["title"] for t in threats}

    def add_threat(t: dict[str, Any]) -> None:
        if t["title"] not in seen_titles:
            seen_titles.add(t["title"])
            threats.append(t)

    lower_name = name.lower()
    public_api = node.get("public_api", []) or []

    # 1. Extension point privilege escalation
    if is_ep:
        add_threat({
            "stride": "E",
            "title": f"Extension point privilege abuse in {name}",
            "severity": "HIGH",
            "detail": f"{name} is an identified extension point; plugins hooking here can elevate privileges.",
            "mitigation": "Enforce a capability model and hook allowlist when registering extensions.",
        })

    # 2. High complexity / LOC -> Denial of Service
    if loc > 1000 or complexity > 100:
        sev = "HIGH" if (loc > 2500 or complexity > 300) else "MEDIUM"
        add_threat({
            "stride": "D",
            "title": f"Complexity-induced failure in {name}",
            "severity": sev,
            "detail": f"{name} has {loc} LOC and CC {complexity}; elevated risk of logic/availability errors under edge-case input.",
            "mitigation": "Refactor into smaller modules; add bounds checks and circuit-breaker guards.",
        })

    # 3. High fan-in (central dependency) -> Tampering / Blast radius
    if in_deg >= 5:
        add_threat({
            "stride": "T",
            "title": f"High blast-radius tampering surface in {name}",
            "severity": "HIGH",
            "detail": f"{in_deg} modules depend on {name}; any tampering or regression propagates across the codebase.",
            "mitigation": "Lock down public interfaces with strict input validation and contract tests.",
        })

    # 4. Dependency cycle membership -> Tampering / Init order
    if in_cycle:
        add_threat({
            "stride": "T",
            "title": f"Circular dependency initialization risk in {name}",
            "severity": "MEDIUM",
            "detail": f"{name} participates in a strongly connected dependency cycle, making initialization order fragile.",
            "mitigation": "Break the import cycle by extracting shared interfaces into an acyclic base module.",
        })

    # 5. Auth / session / token / identity keywords -> Spoofing
    if any(kw in lower_name for kw in ("auth", "token", "session", "login", "user", "identity", "oauth")):
        add_threat({
            "stride": "S",
            "title": f"Identity spoofing risk in {name}",
            "severity": "HIGH",
            "detail": f"{name} handles authentication or identity state; weak verification enables impersonation.",
            "mitigation": "Enforce cryptographic signature/token validation and constant-time comparison.",
        })

    # 6. Untested module -> Repudiation / unverified behaviour
    if node.get("has_tests") is False:
        add_threat({
            "stride": "R",
            "title": f"Unverified execution path in {name}",
            "severity": "MEDIUM",
            "detail": f"{name} has no associated test coverage (has_tests=false), reducing auditability of state changes.",
            "mitigation": "Add unit/regression tests and structured audit logging for state-mutating calls.",
        })

    # 7. Broad public API -> Information Disclosure
    if len(public_api) > 15 or not threats:
        add_threat({
            "stride": "I",
            "title": f"Module-level information exposure in {name}",
            "severity": "LOW",
            "detail": f"{name} exposes {len(public_api)} public symbol(s) without explicit export boundaries.",
            "mitigation": "Review public API surface and define `__all__` to restrict internal symbol exposure.",
        })

    return threats


def build_threat_model(arch_ir: dict[str, Any]) -> dict[str, Any]:
    """Generate a data-driven STRIDE threat model from any architecture_ir dict."""
    nodes = arch_ir.get("nodes", []) or []
    extension_points = arch_ir.get("extension_points", []) or []
    ep_names = set(extension_points) if isinstance(extension_points, list) else set()
    edges = arch_ir.get("edges", []) or []

    inbound_deg, outbound_deg = _compute_edge_degrees(edges)
    cycle_members = _extract_cycle_members(arch_ir)

    components: list[dict[str, Any]] = []
    all_threats: list[dict[str, Any]] = []
    risk_counts: dict[str, int] = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    stride_counts: dict[str, int] = {"S": 0, "T": 0, "R": 0, "I": 0, "D": 0, "E": 0}

    for node in nodes:
        name = node.get("id") or node.get("name") or node.get("label") or "unknown"
        is_ep = name in ep_names or bool(node.get("extension_point", False) or node.get("is_extension_point", False))
        loc = int(node.get("loc", 0) or 0)
        complexity = int(node.get("cyclomatic_complexity", node.get("complexity", 0)) or 0)
        in_deg = inbound_deg.get(name, 0)
        out_deg = outbound_deg.get(name, 0)
        in_cycle = name in cycle_members

        threats = _derive_node_threats(
            node=node,
            name=name,
            is_ep=is_ep,
            loc=loc,
            complexity=complexity,
            in_deg=in_deg,
            out_deg=out_deg,
            in_cycle=in_cycle,
        )

        for t in threats:
            sev = t["severity"].upper()
            risk_counts[sev] = risk_counts.get(sev, 0) + 1
            stride_key = t.get("stride", "")
            if stride_key in stride_counts:
                stride_counts[stride_key] += 1
            all_threats.append({**t, "component": name})

        components.append({
            "name": name,
            "is_extension_point": is_ep,
            "loc": loc,
            "complexity": complexity,
            "inbound_edges": in_deg,
            "outbound_edges": out_deg,
            "in_cycle": in_cycle,
            "threat_count": len(threats),
            "max_severity": max(threats, key=lambda x: _severity_score(x["severity"]))["severity"] if threats else "LOW",
            "threats": threats,
        })

    # Normalize risk score 0-100 based on threat density & severity
    raw_points = (
        risk_counts["CRITICAL"] * 25
        + risk_counts["HIGH"] * 10
        + risk_counts["MEDIUM"] * 4
        + risk_counts["LOW"] * 1
    )
    risk_score = min(100, raw_points)

    recommendations = _generate_recommendations(components, risk_counts, arch_ir)

    return {
        "generated_at": time.time(),
        "risk_score": risk_score,
        "risk_level": "CRITICAL" if risk_score >= 75 else "HIGH" if risk_score >= 50 else "MEDIUM" if risk_score >= 25 else "LOW",
        "stride_summary": stride_counts,
        "severity_summary": risk_counts,
        "components": components,
        "all_threats": sorted(all_threats, key=lambda x: _severity_score(x["severity"]), reverse=True),
        "recommendations": recommendations,
        "stride_categories": STRIDE_CATEGORIES,
        "total_threats": len(all_threats),
        "components_count": len(components),
        "extension_points_count": len(ep_names),
    }


def _generate_recommendations(
    components: list[dict[str, Any]],
    risk_counts: dict[str, int],
    arch_ir: dict[str, Any],
) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    priority = 1

    # 1. High-severity threats
    high_sev = [c for c in components if c["max_severity"] in ("HIGH", "CRITICAL")]
    if high_sev:
        recs.append({
            "priority": priority,
            "category": "Security",
            "title": f"Address {len(high_sev)} high-severity threat surface(s)",
            "detail": f"Components {', '.join(c['name'] for c in high_sev[:3])} contain HIGH/CRITICAL threats. Prioritize security review.",
            "effort": "HIGH",
            "impact": "CRITICAL",
        })
        priority += 1

    # 2. Extension point hardening
    ep_comps = [c["name"] for c in components if c.get("is_extension_point")]
    ep_count = len(ep_comps) or arch_ir.get("extension_point_count", len(arch_ir.get("extension_points", [])))
    if ep_count > 0:
        recs.append({
            "priority": priority,
            "category": "Architecture",
            "title": f"Add capability model to {ep_count} extension point(s)",
            "detail": f"Extension points ({', '.join(ep_comps[:3]) or 'registered hooks'}) lack a formal permission boundary.",
            "effort": "MEDIUM",
            "impact": "HIGH",
        })
        priority += 1

    # 3. SCC cycles
    cycles = arch_ir.get("cycles", []) or arch_ir.get("scc_cycles", []) or []
    if cycles:
        recs.append({
            "priority": priority,
            "category": "Architecture",
            "title": f"Break {len(cycles)} circular dependency cycle(s)",
            "detail": "Circular dependencies increase attack surface for tampering by making initialization order-dependent.",
            "effort": "HIGH",
            "impact": "MEDIUM",
        })
        priority += 1

    # 4. Complexity hotspots
    hotspots = [c for c in components if c.get("loc", 0) > 1000 or c.get("complexity", 0) > 100]
    if hotspots:
        recs.append({
            "priority": priority,
            "category": "Quality",
            "title": f"Refactor {len(hotspots)} complexity hotspot(s)",
            "detail": f"High-complexity modules: {', '.join(c['name'] for c in hotspots[:4])}. Complexity correlates with defect & vulnerability density.",
            "effort": "HIGH",
            "impact": "MEDIUM",
        })
        priority += 1

    # 5. Untested modules
    untested = [c for c in components if any(t.get("stride") == "R" for t in c.get("threats", []))]
    if untested:
        recs.append({
            "priority": priority,
            "category": "Observability",
            "title": f"Add audit logging & test coverage for {len(untested)} module(s)",
            "detail": f"Modules {', '.join(c['name'] for c in untested[:3])} lack full execution auditability.",
            "effort": "LOW",
            "impact": "MEDIUM",
        })
        priority += 1

    # 6. Input boundary validation (only if T/I threats exist)
    ti_threats = [
        c["name"] for c in components
        if any(t.get("stride") in ("T", "I") and _severity_score(t.get("severity", "LOW")) >= 2 for t in c.get("threats", []))
    ]
    if ti_threats:
        recs.append({
            "priority": priority,
            "category": "Security",
            "title": "Harden input validation at parameter & API boundaries",
            "detail": f"Tampering/disclosure risks detected in {', '.join(ti_threats[:3])}. Enforce canonical validation and strict types.",
            "effort": "LOW",
            "impact": "HIGH",
        })

    return recs


def build_attack_tree(arch_ir: dict[str, Any]) -> dict[str, Any]:
    """
    Build a hierarchical attack tree directly from the data-driven STRIDE threat model
    and extension points of `arch_ir`.
    """
    model = build_threat_model(arch_ir)
    all_threats = model["all_threats"]
    ep_names = [c["name"] for c in model["components"] if c["is_extension_point"]]
    repo_label = arch_ir.get("repo_name") or arch_ir.get("repository") or "Target Application"

    def _to_leaf(t: dict[str, Any], idx: int, prefix: str) -> dict[str, Any]:
        return {
            "id": f"{prefix}-{idx}",
            "name": t["title"],
            "type": "leaf",
            "severity": t["severity"],
            "component": t["component"],
            "mitigation": t["mitigation"],
            "stride": t["stride"],
        }

    # Group real discovered threats into attack branches
    exec_threats = [t for t in all_threats if t["stride"] == "E"]
    data_threats = [t for t in all_threats if t["stride"] == "I"]
    dos_threats = [t for t in all_threats if t["stride"] == "D"]
    tamper_threats = [t for t in all_threats if t["stride"] == "T"]
    identity_threats = [t for t in all_threats if t["stride"] in ("S", "R")]

    branches: list[dict[str, Any]] = []

    # Branch 1: Privilege Escalation / Execution
    exec_children = [_to_leaf(t, i, "atk-exec") for i, t in enumerate(exec_threats[:5])]
    if ep_names:
        exec_children.append({
            "id": "atk-exec-ep",
            "name": "Hook extension point with untrusted plugin",
            "type": "or",
            "severity": "HIGH",
            "component": "extension_points",
            "children": [
                {
                    "id": f"atk-ep-{i}",
                    "name": f"Exploit {ep}",
                    "type": "leaf",
                    "severity": "HIGH",
                    "component": ep,
                    "mitigation": "Enforce allowlist of registered hooks",
                    "stride": "E",
                }
                for i, ep in enumerate(ep_names[:5])
            ],
        })
    if exec_children:
        branches.append({
            "id": "atk-exec",
            "name": "Privilege Escalation & Code Execution",
            "type": "or",
            "severity": max((c["severity"] for c in exec_children), key=_severity_score),
            "children": exec_children,
        })

    # Branch 2: Data Exfiltration
    if data_threats:
        branches.append({
            "id": "atk-data",
            "name": "Sensitive Data Exfiltration",
            "type": "or",
            "severity": max((t["severity"] for t in data_threats[:6]), key=_severity_score),
            "children": [_to_leaf(t, i, "atk-data") for i, t in enumerate(data_threats[:6])],
        })

    # Branch 3: Denial of Service
    if dos_threats:
        branches.append({
            "id": "atk-dos",
            "name": "Denial of Service",
            "type": "or",
            "severity": max((t["severity"] for t in dos_threats[:5]), key=_severity_score),
            "children": [_to_leaf(t, i, "atk-dos") for i, t in enumerate(dos_threats[:5])],
        })

    # Branch 4: Data & Config Tampering
    if tamper_threats:
        branches.append({
            "id": "atk-tamper",
            "name": "Data & Config Tampering",
            "type": "or",
            "severity": max((t["severity"] for t in tamper_threats[:5]), key=_severity_score),
            "children": [_to_leaf(t, i, "atk-tamper") for i, t in enumerate(tamper_threats[:5])],
        })

    # Branch 5: Spoofing & Repudiation
    if identity_threats:
        branches.append({
            "id": "atk-id",
            "name": "Spoofing & Repudiation",
            "type": "or",
            "severity": max((t["severity"] for t in identity_threats[:5]), key=_severity_score),
            "children": [_to_leaf(t, i, "atk-id") for i, t in enumerate(identity_threats[:5])],
        })

    root_severity = (
        max((b["severity"] for b in branches), key=_severity_score)
        if branches
        else "LOW"
    )

    tree = {
        "id": "root",
        "name": f"Compromise {repo_label}",
        "type": "goal",
        "severity": root_severity,
        "children": branches,
    }

    _assign_ids(tree, "")
    return {
        "generated_at": time.time(),
        "tree": tree,
        "node_count": _count_nodes(tree),
        "leaf_count": _count_leaves(tree),
        "max_depth": _tree_depth(tree),
    }


def _assign_ids(node: dict[str, Any], prefix: str) -> None:
    if "id" not in node:
        node["id"] = hashlib.md5((prefix + node.get("name", "")).encode()).hexdigest()[:8]
    for i, child in enumerate(node.get("children", [])):
        _assign_ids(child, f"{node['id']}-{i}")


def _count_nodes(node: dict[str, Any]) -> int:
    return 1 + sum(_count_nodes(c) for c in node.get("children", []))


def _count_leaves(node: dict[str, Any]) -> int:
    children = node.get("children", [])
    if not children:
        return 1
    return sum(_count_leaves(c) for c in children)


def _tree_depth(node: dict[str, Any]) -> int:
    children = node.get("children", [])
    if not children:
        return 1
    return 1 + max(_tree_depth(c) for c in children)


# ---------------------------------------------------------------------------
# Uploaded file / archive AST + Security Analyzer
# ---------------------------------------------------------------------------

def _eval_static_str(expr: Any, str_env: dict[str, str] | None = None) -> str | None:
    """Fold statically known Python string constants, concatenations, and tracked variables."""
    import ast

    env = str_env or {}
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return expr.value
    if isinstance(expr, ast.Name) and expr.id in env:
        return env[expr.id]
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        left = _eval_static_str(expr.left, env)
        right = _eval_static_str(expr.right, env)
        if left is not None and right is not None:
            return left + right
    return None


def _is_dynamic_sql_expr(
    expr: Any,
    str_env: dict[str, str] | None = None,
    dynamic_vars: set[str] | None = None,
) -> bool:
    """Return True only when an execute() SQL argument is constructed dynamically."""
    import ast

    if _eval_static_str(expr, str_env) is not None:
        return False
    if isinstance(expr, ast.Name) and dynamic_vars and expr.id in dynamic_vars:
        return True
    if isinstance(expr, ast.JoinedStr):
        return True
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Add, ast.Mod)):
        return True
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and expr.func.attr == "format":
        return True
    return False


def _analyze_python_source(module_name: str, text: str) -> tuple[dict[str, Any], list[str], list[dict[str, Any]]]:
    """Parse Python source with `ast` using scoped constant folding and local alias tracking."""
    import ast

    loc = len(text.splitlines())
    findings: list[dict[str, Any]] = []
    imports: list[str] = []
    public_api: list[str] = []
    complexity = 1
    syntax_error: str | None = None

    module_aliases: dict[str, str] = {}   # local alias -> real module name (e.g. pkl -> pickle)
    base_symbol_aliases: dict[str, str] = {}   # imported symbol -> qualified name (e.g. system -> os.system)

    def _resolve_name(expr: ast.AST, sym_aliases: dict[str, str]) -> str:
        if isinstance(expr, ast.Name):
            return sym_aliases.get(expr.id, expr.id)
        if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
            base = module_aliases.get(expr.value.id, sym_aliases.get(expr.value.id, expr.value.id))
            return f"{base}.{expr.attr}"
        if isinstance(expr, ast.Attribute):
            return expr.attr
        return ""

    def _is_safe_yaml_loader(call_node: ast.Call) -> bool:
        for kw in call_node.keywords:
            if kw.arg == "Loader":
                val = kw.value
                loader_name = (
                    val.attr if isinstance(val, ast.Attribute)
                    else val.id if isinstance(val, ast.Name)
                    else ""
                )
                if loader_name in {"SafeLoader", "CSafeLoader", "BaseLoader"}:
                    return True
        return False

    def _inspect_calls_in_expr(
        root_expr: ast.AST | None,
        str_env: dict[str, str],
        bool_env: dict[str, bool],
        sym_aliases: dict[str, str],
        dynamic_vars: set[str],
    ) -> None:
        if root_expr is None:
            return
        for sub in ast.walk(root_expr):
            if not isinstance(sub, ast.Call):
                continue
            call_name = _resolve_name(sub.func, sym_aliases)
            lineno = getattr(sub, "lineno", 0)
            if call_name == "yaml.load" and _is_safe_yaml_loader(sub):
                continue
            if call_name in {
                "eval", "exec", "builtins.eval", "builtins.exec",
                "pickle.loads", "yaml.load", "os.system",
                "os.popen", "marshal.loads", "tempfile.mktemp",
            }:
                findings.append({
                    "stride": "E",
                    "severity": "HIGH",
                    "title": f"Dangerous call `{call_name}()` in {module_name}",
                    "line": lineno,
                    "mitigation": f"Avoid `{call_name}()`; use safe alternatives (`ast.literal_eval`, `yaml.safe_load`, `subprocess.run`, `tempfile.mkstemp`).",
                })
            elif call_name == "compile":
                src_arg = sub.args[0] if sub.args else next((kw.value for kw in sub.keywords if kw.arg == "source"), None)
                if src_arg is not None and _eval_static_str(src_arg, str_env) is None:
                    findings.append({
                        "stride": "E",
                        "severity": "HIGH",
                        "title": f"Dynamic code compilation `{call_name}()` in {module_name}",
                        "line": lineno,
                        "mitigation": "Avoid passing runtime-controlled strings to `compile()`.",
                    })
            elif call_name == "__import__":
                mod_arg = sub.args[0] if sub.args else next((kw.value for kw in sub.keywords if kw.arg == "name"), None)
                if mod_arg is not None and _eval_static_str(mod_arg, str_env) is None:
                    findings.append({
                        "stride": "E",
                        "severity": "HIGH",
                        "title": f"Dynamic module import `{call_name}()` in {module_name}",
                        "line": lineno,
                        "mitigation": "Validate module names against a strict allowlist and prefer explicit imports.",
                    })
            elif call_name == "getattr" and len(sub.args) >= 2:
                target_arg, attr_arg = sub.args[0], sub.args[1]
                is_builtins = isinstance(target_arg, ast.Name) and target_arg.id in {"__builtins__", "builtins"}
                attr_val = _eval_static_str(attr_arg, str_env)
                if is_builtins and (
                    attr_val is None
                    or attr_val in {"eval", "exec", "compile", "__import__"}
                ):
                    findings.append({
                        "stride": "E",
                        "severity": "HIGH",
                        "title": f"Dynamic builtins lookup via `getattr()` in {module_name}",
                        "line": lineno,
                        "mitigation": "Avoid reflecting dynamic execution helpers out of `__builtins__`.",
                    })
            elif call_name in {
                "subprocess.Popen", "subprocess.run", "subprocess.call",
                "subprocess.check_call", "subprocess.check_output",
            }:
                for kw in sub.keywords:
                    if kw.arg == "shell":
                        shell_on = (
                            (isinstance(kw.value, ast.Constant) and kw.value.value is True)
                            or (isinstance(kw.value, ast.Name) and bool_env.get(kw.value.id) is True)
                        )
                        if shell_on:
                            findings.append({
                                "stride": "E",
                                "severity": "HIGH",
                                "title": f"`{call_name}(shell=True)` command injection risk in {module_name}",
                                "line": lineno,
                                "mitigation": "Pass argument list with `shell=False`.",
                            })
            elif call_name.endswith((".execute", ".executemany")):
                sql_arg = sub.args[0] if sub.args else next((kw.value for kw in sub.keywords if kw.arg in {"sql", "statement", "query"}), None)
                if sql_arg is not None and _is_dynamic_sql_expr(sql_arg, str_env=str_env, dynamic_vars=dynamic_vars):
                    findings.append({
                        "stride": "T",
                        "severity": "HIGH",
                        "title": f"Potential SQL injection in `{call_name}()` in {module_name}",
                        "line": lineno,
                        "mitigation": "Use parameterized SQL placeholders instead of formatting or concatenating SQL strings.",
                    })

    def _visit_block(
        stmts: list[ast.stmt],
        str_env: dict[str, str],
        bool_env: dict[str, bool],
        sym_aliases: dict[str, str],
        dynamic_vars: set[str],
    ) -> None:
        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in stmt.decorator_list:
                    _inspect_calls_in_expr(dec, str_env, bool_env, sym_aliases, dynamic_vars)
                for default in stmt.args.defaults + [d for d in stmt.args.kw_defaults if d is not None]:
                    _inspect_calls_in_expr(default, str_env, bool_env, sym_aliases, dynamic_vars)
                _visit_block(
                    stmt.body,
                    dict(str_env),
                    dict(bool_env),
                    dict(sym_aliases),
                    set(dynamic_vars),
                )
            elif isinstance(stmt, ast.ClassDef):
                for base in stmt.bases:
                    _inspect_calls_in_expr(base, str_env, bool_env, sym_aliases, dynamic_vars)
                _visit_block(
                    stmt.body,
                    dict(str_env),
                    dict(bool_env),
                    dict(sym_aliases),
                    set(dynamic_vars),
                )
            elif isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                val = stmt.value
                _inspect_calls_in_expr(val, str_env, bool_env, sym_aliases, dynamic_vars)
                targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                folded = _eval_static_str(val, str_env) if val is not None else None
                rhs_alias = _resolve_name(val, sym_aliases) if val is not None else ""
                if (
                    not rhs_alias
                    and isinstance(val, ast.Call)
                    and _resolve_name(val.func, sym_aliases) == "getattr"
                    and len(val.args) >= 2
                    and isinstance(val.args[0], ast.Name)
                    and val.args[0].id in {"__builtins__", "builtins"}
                ):
                    attr_v = _eval_static_str(val.args[1], str_env)
                    if attr_v:
                        rhs_alias = attr_v
                is_dyn_sql = bool(val is not None and _is_dynamic_sql_expr(val, str_env=str_env, dynamic_vars=dynamic_vars))
                bool_val: bool | None = None
                if isinstance(val, ast.Constant) and isinstance(val.value, bool):
                    bool_val = val.value
                elif isinstance(val, ast.Name) and val.id in bool_env:
                    bool_val = bool_env[val.id]

                for tgt in targets:
                    tname = tgt.id if isinstance(tgt, ast.Name) else tgt.attr if isinstance(tgt, ast.Attribute) else ""
                    if (
                        tname
                        and isinstance(folded, str)
                        and len(folded) >= 8
                        and folded.strip().lower() not in _PLACEHOLDER_SECRETS
                        and _SECRET_ID_RE.search(tname)
                        and not _NON_SECRET_SUFFIX_RE.search(tname)
                    ):
                        findings.append({
                            "stride": "I",
                            "severity": "HIGH",
                            "title": f"Potential hardcoded secret in {module_name} (`{tname}`)",
                            "line": getattr(stmt, "lineno", 0),
                            "mitigation": "Move credentials to environment variables or a secret manager.",
                        })
                    if isinstance(tgt, ast.Name):
                        name = tgt.id
                        if folded is not None:
                            str_env[name] = folded
                        else:
                            str_env.pop(name, None)
                        if bool_val is not None:
                            bool_env[name] = bool_val
                        else:
                            bool_env.pop(name, None)
                        if rhs_alias:
                            sym_aliases[name] = rhs_alias
                        else:
                            sym_aliases.pop(name, None)
                        if is_dyn_sql:
                            dynamic_vars.add(name)
                        else:
                            dynamic_vars.discard(name)
            elif isinstance(stmt, ast.If):
                _inspect_calls_in_expr(stmt.test, str_env, bool_env, sym_aliases, dynamic_vars)
                _visit_block(stmt.body, dict(str_env), dict(bool_env), dict(sym_aliases), set(dynamic_vars))
                _visit_block(stmt.orelse, dict(str_env), dict(bool_env), dict(sym_aliases), set(dynamic_vars))
            elif isinstance(stmt, (ast.For, ast.AsyncFor)):
                _inspect_calls_in_expr(stmt.iter, str_env, bool_env, sym_aliases, dynamic_vars)
                _visit_block(stmt.body, str_env, bool_env, sym_aliases, dynamic_vars)
                _visit_block(stmt.orelse, str_env, bool_env, sym_aliases, dynamic_vars)
            elif isinstance(stmt, ast.While):
                _inspect_calls_in_expr(stmt.test, str_env, bool_env, sym_aliases, dynamic_vars)
                _visit_block(stmt.body, str_env, bool_env, sym_aliases, dynamic_vars)
                _visit_block(stmt.orelse, str_env, bool_env, sym_aliases, dynamic_vars)
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                for item in stmt.items:
                    _inspect_calls_in_expr(item.context_expr, str_env, bool_env, sym_aliases, dynamic_vars)
                _visit_block(stmt.body, str_env, bool_env, sym_aliases, dynamic_vars)
            elif isinstance(stmt, ast.Try):
                _visit_block(stmt.body, str_env, bool_env, sym_aliases, dynamic_vars)
                for h in stmt.handlers:
                    _visit_block(h.body, str_env, bool_env, sym_aliases, dynamic_vars)
                _visit_block(stmt.orelse, str_env, bool_env, sym_aliases, dynamic_vars)
                _visit_block(stmt.finalbody, str_env, bool_env, sym_aliases, dynamic_vars)
            else:
                _inspect_calls_in_expr(stmt, str_env, bool_env, sym_aliases, dynamic_vars)

    try:
        tree = ast.parse(text)
        branch_types = (
            ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try,
            ast.ExceptHandler, ast.With, ast.AsyncWith, ast.BoolOp,
            ast.IfExp, ast.comprehension,
        )
        for node in ast.walk(tree):
            if isinstance(node, branch_types):
                complexity += 1
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
                    local = alias.asname or alias.name.split(".")[0]
                    module_aliases[local] = alias.name
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
                for alias in node.names:
                    if alias.name != "*":
                        local = alias.asname or alias.name
                        base_symbol_aliases[local] = f"{node.module}.{alias.name}"

        _visit_block(tree.body, {}, {}, dict(base_symbol_aliases), set())

        for stmt in tree.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not stmt.name.startswith("_"):
                public_api.append(stmt.name)
    except SyntaxError as exc:
        syntax_error = f"Line {exc.lineno}: {exc.msg}"

    node_dict = {
        "id": module_name,
        "loc": loc,
        "cyclomatic_complexity": complexity,
        "public_api": public_api,
        "imports": sorted(set(imports)),
        "has_tests": "test" in module_name.lower(),
        "syntax_error": syntax_error,
    }
    return node_dict, sorted(set(imports)), findings


_GENERIC_SECRET_ASSIGN_RE = re.compile(
    r"""(?ix)
    (?:const|let|var|static|inline|std::string|char\s*\*?|auto)?\s*
    ([A-Za-z_][A-Za-z0-9_]*)
    \s*(?::\s*[A-Za-z0-9_<>\[\]|: &*]+)?\s*[=:]\s*
    (["'])([^"'\n]{6,})\2
    """
)
_SECRET_ID_RE = re.compile(
    r"(api_?key|secret|password|passwd|pwd|auth_?token|access_?token|private_?key|access_?key|bearer_?token|token)",
    re.IGNORECASE,
)
_NON_SECRET_SUFFIX_RE = re.compile(
    r"_(?:file|path|dir|url|uri|env|header|schema|name|field|type|label|msg|message|hint|prompt|pattern|regex|count|len|length|size|enabled|flag|mode|prefix|suffix)$",
    re.IGNORECASE,
)
_PLACEHOLDER_SECRETS = {
    "changeme", "change-me", "placeholder", "example", "your-api-key",
    "your_api_key", "dummy", "redacted", "undefined", "localhost",
}

_TS_JS_EXTS = {".ts", ".tsx", ".js", ".mjs"}
_CPP_EXTS = {".cpp", ".cc", ".c", ".h", ".hpp"}
_ZIP_MAX_UNCOMPRESSED_BYTES = 25 * 1024 * 1024


def _mask_c_like_strings(stripped: str) -> str:
    """Replace contents of quoted/template string literals with spaces while preserving line structure."""
    out: list[str] = []
    n = len(stripped)
    i = 0
    while i < n:
        ch = stripped[i]
        if ch in ('"', "'", "`") and not (
            ch == "'" and i > 0 and stripped[i - 1].isalnum() and i + 1 < n and stripped[i + 1].isalnum()
        ):
            quote = ch
            out.append(quote)
            i += 1
            while i < n:
                cur = stripped[i]
                if cur == "\\":
                    out.append(" ")
                    i += 1
                    if i < n:
                        out.append("\n" if stripped[i] == "\n" else " ")
                        i += 1
                    continue
                if cur == quote:
                    out.append(quote)
                    i += 1
                    break
                if cur == "\n":
                    out.append("\n")
                    i += 1
                    if quote != "`":
                        break
                    continue
                out.append(" ")
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _scan_c_like_rules(
    module_name: str,
    stripped: str,
    rules: list[tuple[re.Pattern[str], str, str, str, str]],
) -> list[dict[str, Any]]:
    """Run call-sink regexes on string-masked code and secret checks on literal assignments."""
    findings: list[dict[str, Any]] = []
    seen_line_titles: set[tuple[int, str]] = set()
    masked_lines = _mask_c_like_strings(stripped).splitlines()
    raw_lines = stripped.splitlines()

    for lineno, (masked_line, line) in enumerate(zip(masked_lines, raw_lines), start=1):
        for pat, stride, severity, title_tpl, mitigation in rules:
            m = pat.search(masked_line)
            if m:
                title = title_tpl.format(match=m.group(0).strip(), module=module_name)
                key = (lineno, title)
                if key not in seen_line_titles:
                    seen_line_titles.add(key)
                    findings.append({
                        "stride": stride,
                        "severity": severity,
                        "title": title,
                        "line": lineno,
                        "mitigation": mitigation,
                    })

        for sm in _GENERIC_SECRET_ASSIGN_RE.finditer(line):
            var_name, val = sm.group(1), sm.group(3).strip()
            if not _SECRET_ID_RE.search(var_name) or _NON_SECRET_SUFFIX_RE.search(var_name):
                continue
            low = val.lower()
            if low in _PLACEHOLDER_SECRETS or (low.startswith("<") and low.endswith(">")) or set(low) <= {"x", "*"}:
                continue
            if "process.env" in line or "getenv(" in line:
                continue
            title = f"Possible hardcoded secret `{var_name}` in {module_name}"
            key = (lineno, title)
            if key not in seen_line_titles:
                seen_line_titles.add(key)
                findings.append({
                    "stride": "I",
                    "severity": "CRITICAL",
                    "title": title,
                    "line": lineno,
                    "mitigation": f"Load `{var_name}` from environment variables or a secrets manager.",
                })

    return findings


def _build_code_node(
    mod_name: str,
    text: str,
    language: str,
    complexity: int,
    classes: list[str],
    functions: list[str],
    public_api: list[str],
) -> dict[str, Any]:
    return {
        "id": mod_name,
        "name": mod_name,
        "label": mod_name,
        "language": language,
        "loc": len(text.splitlines()),
        "complexity": complexity,
        "cyclomatic_complexity": complexity,
        "classes": classes[:50],
        "functions": functions[:80],
        "public_api": public_api[:80],
        "has_tests": True,
    }


def _analyze_ts_js_source(module_name: str, text: str) -> tuple[dict[str, Any], list[str], list[dict[str, Any]]]:
    """Static + security analyzer for TypeScript/JavaScript source files (e.g., Zod)."""
    stripped = strip_c_style_comments(text)
    imports = re.findall(r"""(?:import\s+[\s\S]*?\s+from\s+|require\s*\(\s*)["']([^"']+)["']""", stripped)
    classes = re.findall(r"\bclass\s+([A-Za-z_$][\w$]*)", stripped)
    functions = re.findall(r"\b(?:function\s+([A-Za-z_$][\w$]*)|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>)", stripped)
    flat_funcs = [a or b for a, b in functions if (a or b)]
    exports = re.findall(r"\bexport\s+(?:default\s+)?(?:abstract\s+)?(?:async\s+)?(?:class|function|const|let|type|interface|enum)\s+([A-Za-z_$][\w$]*)", stripped)
    complexity = 1 + len(re.findall(r"(?:\b(?:if|for|while|case|catch)\b|&&|\|\|)", stripped))

    rules: list[tuple[re.Pattern[str], str, str, str, str]] = [
        (re.compile(r"\beval\s*\("), "E", "HIGH", "Dangerous call `eval()` in {module}", "Avoid `eval()`; use structured parsers such as JSON.parse or Zod schemas."),
        (re.compile(r"\bnew\s+Function\s*\("), "E", "HIGH", "Dangerous dynamic constructor `new Function()` in {module}", "Avoid dynamic code generation with `new Function()`."),
        (re.compile(r"\.\s*innerHTML\s*=|\bdangerouslySetInnerHTML\b"), "T", "HIGH", "DOM XSS sink `{match}` in {module}", "Use `textContent` or sanitize HTML with a strict allowlist."),
        (re.compile(r"\bdocument\.write\s*\("), "T", "HIGH", "DOM XSS sink `document.write()` in {module}", "Use safe DOM APIs (`createElement`/`textContent`)."),
    ]
    if "child_process" in stripped:
        rules.append((
            re.compile(r"(?:child_process\s*\.\s*(?:exec|execSync)|(?<!\.)\b(?:exec|execSync))\s*\("),
            "E",
            "HIGH",
            "Command execution via `child_process` `{match}` in {module}",
            "Use `execFile`/`spawn` with `shell: false` and explicit argument arrays.",
        ))

    findings = _scan_c_like_rules(module_name, stripped, rules)
    norm_imports = [imp.lstrip("./").replace("/", ".") for imp in imports]
    node_dict = _build_code_node(
        mod_name=module_name,
        text=text,
        language="typescript",
        complexity=complexity,
        classes=classes,
        functions=flat_funcs,
        public_api=exports or classes + flat_funcs,
    )
    return node_dict, norm_imports, findings


def _analyze_cpp_source(module_name: str, text: str) -> tuple[dict[str, Any], list[str], list[dict[str, Any]]]:
    """Static + security analyzer for C/C++ source and header files (e.g., JsonCpp)."""
    stripped = strip_c_style_comments(text)
    includes = re.findall(r'^\s*#\s*include\s*[<"]([^">]+)[">]', stripped, flags=re.MULTILINE)
    classes = re.findall(r"\b(?:class|struct)\s+([A-Za-z_]\w*)\b", stripped)
    raw_funcs = re.findall(r"^[ \t]*(?:[A-Za-z_][\w:<>*&]*[ \t]+){0,6}([A-Za-z_]\w*(?:::[A-Za-z_]\w*)?)\s*\([^;{}]*\)\s*(?:const\s*)?\{", stripped, flags=re.MULTILINE)
    skip_kw = {"if", "for", "while", "switch", "catch", "else"}
    functions = [f for f in raw_funcs if f.split("::")[-1] not in skip_kw]
    complexity = 1 + len(re.findall(r"(?:\b(?:if|for|while|case|catch)\b|&&|\|\|)", stripped))

    rules: list[tuple[re.Pattern[str], str, str, str, str]] = [
        (re.compile(r"(?<![.\w>])\b(gets|strcpy|strcat|sprintf|vsprintf)\s*\("), "T", "HIGH", "Unsafe unbounded C function `{match}` in {module}", "Replace with bounded alternatives (`fgets`, `snprintf`, `std::string`)."),
        (re.compile(r"(?<![.\w>])\b(system|popen)\s*\("), "E", "HIGH", "Dangerous OS command execution `{match}` in {module}", "Avoid shell command execution; validate inputs strictly or use non-shell process APIs."),
    ]

    findings = _scan_c_like_rules(module_name, stripped, rules)
    norm_includes = [inc.replace("\\", "/") for inc in includes]
    node_dict = _build_code_node(
        mod_name=module_name,
        text=text,
        language="cpp",
        complexity=complexity,
        classes=classes,
        functions=functions,
        public_api=classes + functions,
    )
    return node_dict, norm_includes, findings


def _dispatch_code_analyzer(
    mod_name: str, ext: str, text: str
) -> tuple[dict[str, Any], list[str], list[dict[str, Any]]] | None:
    if ext == ".py":
        node_dict, imps, findings = _analyze_python_source(mod_name, text)
        node_dict.setdefault("language", "python")
        return node_dict, imps, findings
    if ext in _TS_JS_EXTS:
        return _analyze_ts_js_source(mod_name, text)
    if ext in _CPP_EXTS:
        return _analyze_cpp_source(mod_name, text)
    return None


def analyze_uploaded_source(filename: str, raw_bytes: bytes) -> dict[str, Any]:
    """Analyze an uploaded `.py`, `.ts`, `.js`, `.cpp`, `.zip`, or config file into real IR + STRIDE + Attack Tree."""
    import io
    import zipfile
    from pathlib import Path

    # Strip internal `<10-hex>_` upload prefix so module names match the user's real file
    display_name = re.sub(r"^[0-9a-f]{10}_", "", Path(filename).name)
    ext = Path(display_name).suffix.lower()
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    code_findings: list[dict[str, Any]] = []
    supported_zip_exts = {".py"} | _TS_JS_EXTS | _CPP_EXTS

    if ext == ".zip":
        import stat

        max_member_bytes = 2 * 1024 * 1024
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            infos = [m for m in zf.infolist() if not m.is_dir()]
            if sum(max(0, m.file_size) for m in infos) > _ZIP_MAX_UNCOMPRESSED_BYTES:
                raise ValueError("ZIP archive uncompressed size exceeds 25 MB limit.")
            for m in infos:
                norm_name = m.filename.replace("\\", "/")
                if (
                    norm_name.startswith("/")
                    or (len(norm_name) >= 2 and norm_name[1] == ":")
                    or ".." in Path(norm_name).parts
                ):
                    raise ValueError(f"Unsafe path in ZIP archive: {m.filename}")
                mode = (m.external_attr >> 16) & 0o170000
                if mode == stat.S_IFLNK:
                    raise ValueError(f"Symlink entries are forbidden in ZIP archives: {m.filename}")
                if m.file_size > 65536 and (m.compress_size == 0 or (m.file_size / m.compress_size) > 100.0):
                    raise ValueError(f"Suspicious ZIP compression ratio detected for {m.filename}.")

            code_members = [
                m for m in infos
                if Path(m.filename).suffix.lower() in supported_zip_exts
                and m.file_size <= max_member_bytes
            ][:50]
            module_imports: dict[str, list[str]] = {}
            stem_to_mod: dict[str, str] = {}
            total_streamed = 0
            for member in code_members:
                m_path = Path(member.filename)
                m_ext = m_path.suffix.lower()
                mod_name = member.filename.replace("/", ".").replace("\\", ".")
                if m_ext in supported_zip_exts:
                    mod_name = mod_name[: -len(m_ext)]
                chunks: list[bytes] = []
                member_read = 0
                with zf.open(member) as mf:
                    while True:
                        blk = mf.read(65536)
                        if not blk:
                            break
                        member_read += len(blk)
                        total_streamed += len(blk)
                        if member_read > max_member_bytes:
                            raise ValueError(f"ZIP entry {member.filename} exceeds 2 MB decompressed limit.")
                        if total_streamed > _ZIP_MAX_UNCOMPRESSED_BYTES:
                            raise ValueError("ZIP archive decompressed stream exceeds 25 MB limit.")
                        chunks.append(blk)
                text = b"".join(chunks).decode("utf-8", errors="replace")
                res = _dispatch_code_analyzer(mod_name, m_ext, text)
                if res is None:
                    continue
                node_dict, imps, findings = res
                nodes.append(node_dict)
                module_imports[mod_name] = imps
                stem_to_mod.setdefault(m_path.stem, mod_name)
                code_findings.extend(findings)
            known_mods = {n["id"] for n in nodes}
            for src, imps in module_imports.items():
                for imp in imps:
                    imp_clean = imp.replace("/", ".").replace("\\", ".")
                    imp_no_ext = next(
                        (imp_clean[: -len(e)] for e in supported_zip_exts if imp_clean.endswith(e)),
                        imp_clean,
                    )
                    imp_stem = Path(imp).stem
                    target = (
                        imp_no_ext if imp_no_ext in known_mods
                        else next((m for m in known_mods if m.endswith("." + imp_no_ext)), None)
                        or stem_to_mod.get(imp_stem)
                    )
                    if target and target in known_mods and target != src:
                        edge = {"source": src, "target": target}
                        if edge not in edges:
                            edges.append(edge)
    elif ext in supported_zip_exts:
        mod_name = Path(display_name).stem
        text = raw_bytes.decode("utf-8", errors="replace")
        res = _dispatch_code_analyzer(mod_name, ext, text)
        if res is not None:
            node_dict, _, findings = res
            nodes.append(node_dict)
            code_findings.extend(findings)
    else:
        text = raw_bytes.decode("utf-8", errors="replace")
        loc = len(text.splitlines())
        nodes.append({
            "id": display_name,
            "loc": loc,
            "cyclomatic_complexity": 1,
            "public_api": [],
            "has_tests": True,
        })
        if "../" in text or "..\\" in text:
            code_findings.append({
                "stride": "I",
                "severity": "MEDIUM",
                "title": f"Path traversal sequence (`../`) found in {display_name}",
                "line": 0,
                "mitigation": "Canonicalize and validate all file paths against an allowed base directory.",
            })

    arch_ir = {
        "repo_name": display_name,
        "nodes": nodes,
        "edges": edges,
        "cycles": [],
        "extension_points": [],
    }
    threat_model = build_threat_model(arch_ir)
    attack_tree = build_attack_tree(arch_ir)

    return {
        "filename": filename,
        "file_type": ext or "unknown",
        "modules_analyzed": len(nodes),
        "nodes": nodes,
        "edges": edges,
        "code_findings": code_findings,
        "threat_model": threat_model,
        "attack_tree": attack_tree,
    }
