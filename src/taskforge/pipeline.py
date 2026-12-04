"""
pipeline.py
===========
Full 6-phase orchestrator for NIRAN TASKFORGE AI — Architecture Intelligence Edition.

Guarantees:
  - Real Git clone, 40-char SHA resolution, clean tree verification, full upstream pytest
  - Real AST analysis + Tarjan dependency cycles + coupling/complexity hotspots
  - Integrated Archify engine exporting all 6 architecture deliverables to outputs/architecture/
  - Strict 4-layer novelty verification (zero false positives)
  - Git worktree patch generation + isolated full-file AST & upstream regression validation
  - Independent local worktree verification of BOTH NOP (feature tests FAIL) and ORACLE (PASS)
  - Real AST mutation testing AFTER verifying unmutated patched tests pass 100%
  - Strict Harbor v0.25.x packaging + real `harbor.lint` / `Task` schema validation
  - Real Docker `harbor run` when Docker daemon is running; honest reporting otherwise
"""

from __future__ import annotations

import html as _html
import json
import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from taskforge.archify_engine.engine import ArchifyEngine
from taskforge.harbor_engine.harbor_runner import HarborRunner
from taskforge.harbor_engine.package_builder import HarborPackageBuilder
from taskforge.reference_engine.patch_generator import PatchGenerator
from taskforge.reference_engine.patch_validator import PatchValidator
from taskforge.repository_intelligence.architecture_adapter import ArchitectureAdapter
from taskforge.repository_intelligence.ast_analyzer import ASTAnalyzer
from taskforge.repository_intelligence.dependency_analyzer import DependencyAnalyzer
from taskforge.repository_intelligence.git_analyzer import GitAnalyzer
from taskforge.repository_intelligence.intelligence_report import IntelligenceReport
from taskforge.repository_intelligence.repo_adapters import get_repository_adapter
from taskforge.task_generation.multilang_catalog import ALL_MULTILANG_MUTATION_TARGETS
from taskforge.task_generation.task_generator import TaskGenerator
from taskforge.task_generation.task_validator import TaskValidator
from taskforge.testing_engine.feature_test_generator import FeatureTestGenerator
from taskforge.testing_engine.mutation_tester import MutationTester
from taskforge.testing_engine.regression_runner import RegressionRunner

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    success: bool
    workspace: Path
    base_commit: str
    tasks_generated: int
    tasks_validated: int
    patches_generated: int
    patches_regression_safe: int
    local_nop_verified: int
    local_oracle_verified: int
    harbor_schema_valid: int
    harbor_docker_executed: bool
    harbor_nop_pass: int
    harbor_oracle_pass: int
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    duration_seconds: float = 0.0
    report_path: Path | None = None


class TaskForgePipeline:
    """Full end-to-end NIRAN TASKFORGE AI pipeline with zero simulated results."""

    _MUTATION_TARGETS = {
        "CLICK-001": "src/click/precedence.py",
        "CLICK-002": "src/click/presets.py",
        "CLICK-003": "src/click/invocation.py",
        "CLICK-004": "src/click/normalizers.py",
        "CLICK-005": "src/click/hooks.py",
        **ALL_MULTILANG_MUTATION_TARGETS,
    }

    def __init__(
        self,
        workspace: Path,
        repo_name: str = "click",
        tag: str = "8.5.1",
        output_dir: Path | None = None,
        project_root: Path | None = None,
        python_exe: Path | None = None,
        llm_adapter=None,
        skip_harbor: bool = False,
        skip_mutation: bool = False,
    ) -> None:
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.repo_name = repo_name
        self.tag = tag
        self.output_dir = Path(output_dir).resolve() if output_dir else (self.workspace.parent / "outputs").resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.project_root = Path(project_root).resolve() if project_root else self.output_dir.parent
        self.python_exe = Path(python_exe) if python_exe else Path(sys.executable)
        self.llm_adapter = llm_adapter
        self.skip_harbor = skip_harbor
        self.skip_mutation = skip_mutation

    def run(self) -> PipelineResult:
        start = time.time()
        errors: list[str] = []
        warnings: list[str] = []

        logger.info("=" * 72)
        logger.info("NIRAN TASKFORGE AI — Architecture Intelligence Edition")
        logger.info("Repository: %s @ %s", self.repo_name, self.tag)
        logger.info("=" * 72)

        # ============================================================
        # Phase 1 — Repository Intelligence + Archify Engine
        # ============================================================
        logger.info("\n[Phase 1] Repository Intelligence & Archify Engine...")
        git = GitAnalyzer(self.workspace, python_exe=self.python_exe)
        try:
            baseline = git.prepare(self.repo_name, self.tag)
        except Exception as exc:
            logger.error("[Phase 1] FAILED: %s", exc)
            return PipelineResult(
                success=False,
                workspace=self.workspace,
                base_commit="",
                tasks_generated=0,
                tasks_validated=0,
                patches_generated=0,
                patches_regression_safe=0,
                local_nop_verified=0,
                local_oracle_verified=0,
                harbor_schema_valid=0,
                harbor_docker_executed=False,
                harbor_nop_pass=0,
                harbor_oracle_pass=0,
                errors=[f"Git prepare failed: {exc}"],
                duration_seconds=round(time.time() - start, 2),
            )

        if not baseline.baseline_tests_passed:
            msg = (
                f"Baseline upstream test suite FAILED (exit={baseline.test_summary.get('returncode')}); "
                "cannot forge benchmark tasks on an unstable baseline."
            )
            logger.error("[Phase 1] %s", msg)
            return PipelineResult(
                success=False,
                workspace=self.workspace,
                base_commit=baseline.full_sha,
                tasks_generated=0,
                tasks_validated=0,
                patches_generated=0,
                patches_regression_safe=0,
                local_nop_verified=0,
                local_oracle_verified=0,
                harbor_schema_valid=0,
                harbor_docker_executed=False,
                harbor_nop_pass=0,
                harbor_oracle_pass=0,
                errors=[msg],
                duration_seconds=round(time.time() - start, 2),
            )

        repo_path = baseline.repo_path
        adapter = get_repository_adapter(self.repo_name)
        repo_lang = adapter.metadata.language
        ast_rep = ASTAnalyzer(
            repo_path,
            self.workspace,
            language=repo_lang,
        ).analyze()
        ast_report = ast_rep
        dep_report = DependencyAnalyzer(self.workspace).analyze(ast_report)
        arch_ir = ArchitectureAdapter(self.workspace, self.repo_name, baseline.full_sha).build_ir(
            ast_report, dep_report
        )
        intelligence = IntelligenceReport(baseline, ast_report, dep_report, arch_ir)
        intelligence.save(self.workspace)

        archify_artifacts = ArchifyEngine(self.project_root, self.output_dir).generate(intelligence)
        logger.info("[Phase 1] Archify deliverables exported to %s", archify_artifacts.output_dir)

        # ============================================================
        # Phase 2 — Task Generation & Novelty Verification
        # ============================================================
        logger.info("\n[Phase 2] Task Generation & Novelty Verification...")
        tasks = TaskGenerator(intelligence, repo_path, self.workspace, self.llm_adapter).generate()
        tasks_validated = 0
        try:
            TaskValidator().validate_all(tasks, expected_count=5)
            tasks_validated = len(tasks)
        except Exception as exc:
            errors.append(f"Task validation failed: {exc}")
            logger.error("[Phase 2] %s", exc)

        # ============================================================
        # Phase 3 — Reference Patch Generation & Regression Validation
        # ============================================================
        logger.info("\n[Phase 3] Reference Implementation Engine...")
        patches = PatchGenerator(repo_path, self.workspace).generate_all(tasks)
        patch_validator = PatchValidator(
            repo_path, self.workspace, repo_name=self.repo_name, python_exe=self.python_exe
        )
        patch_val_results = {}
        patches_regression_safe = 0
        for task_id, patch_path in patches.items():
            pv = patch_validator.validate(task_id, patch_path)
            patch_val_results[task_id] = pv
            if not pv.applies_cleanly or not pv.syntax_valid or not pv.regression_safe:
                errors.append(f"{task_id} patch validation failed: {pv.errors}")
            else:
                patches_regression_safe += 1

        # ============================================================
        # Phase 4 — Testing Engine (Feature Tests + Local NOP/ORACLE + Mutation)
        # ============================================================
        logger.info("\n[Phase 4] Testing Engine...")
        feat_test_dir = self.workspace / "feature_tests"
        feature_tests = FeatureTestGenerator(feat_test_dir).generate_all(tasks)

        reg_runner = RegressionRunner(repo_path, self.workspace, python_exe=self.python_exe, language=repo_lang)
        baseline_passing = reg_runner.collect_baseline_passing()
        if not baseline_passing:
            errors.append("Failed to collect baseline passing tests from upstream test suite.")

        pass_to_pass: dict[str, list[str]] = {}
        for task in tasks:
            # Deterministic curated regression guard (up to 40 real passing baseline node IDs)
            p2p = baseline_passing[:40]
            task.pass_to_pass_tests = p2p
            pass_to_pass[task.task_id] = p2p

        # Save finalized generated tasks (with pass_to_pass populated) into outputs/generated_tasks/
        gen_tasks_out = self.output_dir / "generated_tasks"
        gen_tasks_out.mkdir(parents=True, exist_ok=True)
        (gen_tasks_out / "tasks.json").write_text(
            json.dumps([t.model_dump() for t in tasks], indent=2), encoding="utf-8"
        )

        # Real worktree NOP + ORACLE verification
        tasks_map = {
            t.task_id: (patches[t.task_id], feature_tests[t.task_id])
            for t in tasks
            if t.task_id in patches and t.task_id in feature_tests
        }
        nop_oracle_results = reg_runner.verify_nop_and_oracle(tasks_map, pass_to_pass)
        local_nop_verified = sum(1 for r in nop_oracle_results.values() if r.nop_verified)
        local_oracle_verified = sum(1 for r in nop_oracle_results.values() if r.oracle_verified)

        for tid, r in nop_oracle_results.items():
            if not r.nop_verified:
                errors.append(f"{tid}: NOP verification failed (feature tests did not fail cleanly on baseline).")
            if not r.oracle_verified:
                errors.append(f"{tid}: ORACLE verification failed (feature or regression tests failed with patch).")

        mutation_results: dict[str, dict] = {}
        if not self.skip_mutation:
            mut_tester = MutationTester(repo_path, self.workspace, python_exe=self.python_exe, language=repo_lang)
            for task in tasks:
                target_rel = self._MUTATION_TARGETS.get(task.task_id)
                patch_p = patches.get(task.task_id)
                feat_p = feature_tests.get(task.task_id)
                if target_rel and patch_p and feat_p:
                    mr = mut_tester.test_patch(task.task_id, patch_p, feat_p, target_rel)
                    mutation_results[task.task_id] = {
                        "unmutated_passed": mr.unmutated_passed,
                        "score": mr.mutation_score,
                        "killed": mr.mutants_killed,
                        "survived": mr.mutants_survived,
                        "details": mr.details,
                    }
                    if not mr.unmutated_passed:
                        errors.append(f"{task.task_id}: MutationTester aborted because unmutated patch failed.")
                    elif mr.mutants_generated > 0 and mr.mutation_score < 0.7:
                        warnings.append(
                            f"{task.task_id}: low mutation score {mr.mutation_score:.2f}"
                        )
            (self.workspace / "mutation_results.json").write_text(
                json.dumps(mutation_results, indent=2), encoding="utf-8"
            )

        # ============================================================
        # Phase 5 — Harbor v0.25.x Packaging, Lint & Docker Validation
        # ============================================================
        logger.info("\n[Phase 5] Harbor v0.25.x Packaging & Validation...")
        packages_dir = self.output_dir / "packages"
        packages = HarborPackageBuilder(packages_dir).build_all(
            tasks, patches, feature_tests, pass_to_pass,
            language=repo_lang, repo_name=self.repo_name,
        )

        harbor_runner = HarborRunner(self.output_dir / "validation_reports" / "harbor_runs")
        lint_checks = harbor_runner.lint_and_validate_schemas(packages)
        harbor_schema_valid = sum(1 for c in lint_checks.values() if c.schema_valid)

        for tid, chk in lint_checks.items():
            if chk.harbor_installed and not chk.schema_valid:
                errors.append(f"{tid}: Harbor schema validation failed: {chk.error}")

        harbor_docker_executed = False
        harbor_nop_pass = 0
        harbor_oracle_pass = 0
        harbor_runs_summary: dict = {}

        if not self.skip_harbor:
            if harbor_runner.harbor_exe and harbor_runner.docker_running:
                harbor_docker_executed = True
                runs = harbor_runner.run_all(packages)
                for tid, pair in runs.items():
                    if pair["nop"].passed:
                        harbor_nop_pass += 1
                    else:
                        errors.append(f"{tid}: Harbor Docker NOP failed ({pair['nop'].reason})")
                    if pair["oracle"].passed:
                        harbor_oracle_pass += 1
                    else:
                        errors.append(f"{tid}: Harbor Docker ORACLE failed ({pair['oracle'].reason})")
                    harbor_runs_summary[tid] = {
                        "nop": {"reward": pair["nop"].reward, "passed": pair["nop"].passed},
                        "oracle": {"reward": pair["oracle"].reward, "passed": pair["oracle"].passed},
                    }
            else:
                reason = (
                    "Docker daemon not running/installed"
                    if not harbor_runner.docker_running
                    else "harbor CLI not found"
                )
                warnings.append(
                    f"Containerized Harbor execution skipped ({reason}). "
                    "Local git-worktree NOP/ORACLE and Harbor 0.25.0 schema/lint checks were run honestly."
                )
        else:
            warnings.append("Harbor execution skipped by --skip-harbor flag.")

        # ============================================================
        # Phase 6 — Validation Reports (JSON + HTML)
        # ============================================================
        report_path = self._generate_report(
            baseline=baseline,
            tasks=tasks,
            patches=patches,
            feature_tests=feature_tests,
            patch_val=patch_val_results,
            nop_oracle=nop_oracle_results,
            mutation_results=mutation_results,
            lint_checks=lint_checks,
            harbor_docker_executed=harbor_docker_executed,
            harbor_nop_pass=harbor_nop_pass,
            harbor_oracle_pass=harbor_oracle_pass,
            harbor_runs=harbor_runs_summary,
            errors=errors,
            warnings=warnings,
        )

        duration = round(time.time() - start, 2)
        logger.info("\n" + "=" * 72)
        logger.info("NIRAN TASKFORGE AI — Pipeline Complete in %.1fs", duration)
        logger.info(
            "Tasks: %d | Patches Safe: %d | Local NOP: %d | Local ORACLE: %d | Harbor Schema: %d | Docker Harbor: %s",
            len(tasks), patches_regression_safe, local_nop_verified, local_oracle_verified,
            harbor_schema_valid, "EXECUTED" if harbor_docker_executed else "NOT_AVAILABLE",
        )
        logger.info("Report: %s", report_path)
        logger.info("=" * 72)

        return PipelineResult(
            success=len(errors) == 0,
            workspace=self.workspace,
            base_commit=baseline.full_sha,
            tasks_generated=len(tasks),
            tasks_validated=tasks_validated,
            patches_generated=len(patches),
            patches_regression_safe=patches_regression_safe,
            local_nop_verified=local_nop_verified,
            local_oracle_verified=local_oracle_verified,
            harbor_schema_valid=harbor_schema_valid,
            harbor_docker_executed=harbor_docker_executed,
            harbor_nop_pass=harbor_nop_pass,
            harbor_oracle_pass=harbor_oracle_pass,
            errors=errors,
            warnings=warnings,
            duration_seconds=duration,
            report_path=report_path,
        )

    def _generate_report(
        self,
        *,
        baseline,
        tasks,
        patches,
        feature_tests,
        patch_val,
        nop_oracle,
        mutation_results,
        lint_checks,
        harbor_docker_executed,
        harbor_nop_pass,
        harbor_oracle_pass,
        harbor_runs,
        errors,
        warnings,
    ) -> Path:
        val_dir = self.output_dir / "validation_reports"
        val_dir.mkdir(parents=True, exist_ok=True)

        report = {
            "niran_taskforge_ai": "1.0.0",
            "repo": self.repo_name,
            "repo_url": baseline.repo_url,
            "tag": baseline.tag,
            "base_commit": baseline.full_sha,
            "baseline_tests_passed": baseline.baseline_tests_passed,
            "baseline_test_summary": baseline.test_summary,
            "tasks": [t.model_dump() for t in tasks],
            "patches_generated": {k: str(v) for k, v in patches.items()},
            "feature_tests_generated": {k: str(v) for k, v in feature_tests.items()},
            "patch_validation": {
                k: {
                    "applies_cleanly": v.applies_cleanly,
                    "syntax_valid": v.syntax_valid,
                    "regression_safe": v.regression_safe,
                    "changed_files": v.changed_files,
                    "upstream_passed": v.test_summary.get("passed"),
                    "errors": v.errors,
                }
                for k, v in patch_val.items()
            },
            "local_worktree_nop_oracle": {
                k: {
                    "nop_verified": r.nop_verified,
                    "nop_failed_count": r.nop_failed_count,
                    "nop_error_count": r.nop_error_count,
                    "oracle_verified": r.oracle_verified,
                    "oracle_passed_count": r.oracle_passed_count,
                    "oracle_failed_count": r.oracle_failed_count,
                }
                for k, r in nop_oracle.items()
            },
            "mutation_testing": mutation_results,
            "harbor_schema_lint": {
                k: {
                    "harbor_installed": c.harbor_installed,
                    "schema_valid": c.schema_valid,
                    "lint_findings_count": len(c.lint_findings),
                    "lint_findings": c.lint_findings,
                    "error": c.error,
                }
                for k, c in lint_checks.items()
            },
            "harbor_docker_validation": {
                "executed": harbor_docker_executed,
                "nop_pass": harbor_nop_pass if harbor_docker_executed else None,
                "oracle_pass": harbor_oracle_pass if harbor_docker_executed else None,
                "runs": harbor_runs,
            },
            "pipeline_warnings": warnings,
            "pipeline_errors": errors,
        }

        report_json = val_dir / "taskforge_report.json"
        report_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
        # Also mirror at output_dir root for CLI compatibility
        (self.output_dir / "taskforge_report.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
        self._generate_html_report(report, val_dir / "taskforge_report.html")
        self._generate_html_report(report, self.output_dir / "taskforge_report.html")
        return report_json

    def _generate_html_report(self, report: dict, path: Path) -> None:
        esc = lambda v: _html.escape(str(v), quote=True)
        rows = ""
        for task in report.get("tasks", []):
            tid = task["task_id"]
            nop_ok = report.get("local_worktree_nop_oracle", {}).get(tid, {}).get("nop_verified", False)
            ora_ok = report.get("local_worktree_nop_oracle", {}).get(tid, {}).get("oracle_verified", False)
            reg_ok = report.get("patch_validation", {}).get(tid, {}).get("regression_safe", False)
            mut_score = report.get("mutation_testing", {}).get(tid, {}).get("score", "N/A")
            sch_ok = report.get("harbor_schema_lint", {}).get(tid, {}).get("schema_valid", False)
            rows += (
                f"<tr><td><code>{esc(tid)}</code></td>"
                f"<td>{esc(task['title'])}</td>"
                f"<td><code>{esc(task['extension_point'])}</code></td>"
                f"<td>{'PASS (0.0)' if nop_ok else 'FAIL'}</td>"
                f"<td>{'PASS (1.0)' if ora_ok else 'FAIL'}</td>"
                f"<td>{'PASS' if reg_ok else 'FAIL'}</td>"
                f"<td>{esc(mut_score)}</td>"
                f"<td>{'VALID' if sch_ok else 'INVALID'}</td></tr>\n"
            )

        docker_status = (
            f"NOP {report['harbor_docker_validation']['nop_pass']} / ORACLE {report['harbor_docker_validation']['oracle_pass']}"
            if report["harbor_docker_validation"]["executed"]
            else "Not executed (Docker daemon unavailable on host)"
        )
        warnings_html = "".join(f"<li>{esc(w)}</li>" for w in report.get("pipeline_warnings", [])) or "<li>None</li>"
        errors_html = "".join(f"<li>{esc(e)}</li>" for e in report.get("pipeline_errors", [])) or "<li>None</li>"

        html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>NIRAN TASKFORGE AI — Validation Report</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 1100px; margin: 40px auto; padding: 0 20px; color: #1f2937; }}
  h1, h2 {{ color: #0f172a; }}
  table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 10px; text-align: left; font-size: 0.92em; }}
  th {{ background: #0f172a; color: white; }}
  tr:nth-child(even) {{ background: #f8fafc; }}
  code {{ background: #f1f5f9; padding: 2px 5px; border-radius: 3px; }}
</style>
</head>
<body>
<h1>NIRAN TASKFORGE AI — Architecture Intelligence Edition</h1>
<p><strong>Repository:</strong> {esc(report.get('repo_url', ''))} @ <code>{esc(report.get('tag', ''))}</code> (SHA: <code>{esc(report.get('base_commit', ''))}</code>)</p>
<p><strong>Baseline Upstream Tests:</strong> {esc(report.get('baseline_test_summary', {}).get('passed', 0))} passed</p>
<h2>Task Validation Matrix</h2>
<table>
  <tr>
    <th>ID</th><th>Title</th><th>Extension Point</th>
    <th>Local NOP</th><th>Local ORACLE</th><th>Full Upstream Reg.</th>
    <th>Mutation Score</th><th>Harbor Schema</th>
  </tr>
  {rows}
</table>
<h2>Docker Harbor Execution</h2>
<p>{esc(docker_status)}</p>
<h2>Warnings</h2>
<ul>{warnings_html}</ul>
<h2>Errors</h2>
<ul>{errors_html}</ul>
</body>
</html>"""
        path.write_text(html_doc, encoding="utf-8")
