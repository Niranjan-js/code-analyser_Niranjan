"""
harbor_runner.py
================
Genuine Harbor v0.25.x validation & linting runner.

Capabilities:
  1. Validates every task package using Harbor 0.25.x's own `Task(pkg_dir)` parser
     and `harbor.lint.lint_task(pkg_dir)` checker (when harbor is installed).
  2. Checks real Docker daemon availability (`docker info`) and `harbor` CLI availability.
  3. When BOTH Docker daemon and harbor CLI are available, executes real:
       harbor run -p <task_dir> -a nop    -k 1 -o <out_dir> --no-delete -y
       harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y
     and reads the real reward from Harbor's trial result/verifier output files.
  4. When Docker daemon is NOT available, explicitly records `docker_available=False`
     and `executed=False` instead of fabricating NOP/ORACLE passes!
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from taskforge.utils.tooling import find_tool

logger = logging.getLogger(__name__)


@dataclass
class HarborLintCheck:
    task_id: str
    harbor_installed: bool
    schema_valid: bool
    lint_findings: list[dict] = field(default_factory=list)
    error: str = ""


@dataclass
class HarborRunResult:
    task_id: str
    agent: str
    executed: bool
    reward: float | None
    exit_code: int
    stdout: str
    stderr: str
    passed: bool
    reason: str = ""


EXPECTED_REWARDS = {"nop": 0.0, "oracle": 1.0}


class HarborRunner:
    """Validates packages with Harbor 0.25.x schema/linter and executes Harbor Docker runs."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = Path(output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.harbor_exe = find_tool("harbor")
        self.docker_exe = find_tool("docker")
        self.docker_running = self._check_docker_daemon()

    def lint_and_validate_schemas(
        self, packages: dict[str, Path]
    ) -> dict[str, HarborLintCheck]:
        """Use the real harbor 0.25.x Python library (Task + lint_task) to check packages."""
        results: dict[str, HarborLintCheck] = {}
        try:
            from harbor.lint import lint_task
            from harbor.lint.models import DEFAULT_RULES, LintConfig
            from harbor.models.task.task import Task

            harbor_py_ok = True
        except ImportError:
            harbor_py_ok = False
            lint_task = None
            DEFAULT_RULES = None
            LintConfig = None
            Task = None

        for task_id, pkg_dir in packages.items():
            if not harbor_py_ok:
                results[task_id] = HarborLintCheck(
                    task_id=task_id,
                    harbor_installed=False,
                    schema_valid=False,
                    error="harbor Python package is not installed in this environment",
                )
                continue

            schema_valid = False
            err = ""
            findings_list: list[dict] = []
            task_obj = None
            try:
                task_obj = Task(pkg_dir)
                schema_valid = True
            except Exception as exc:
                err = str(exc)

            try:
                import tomllib

                selected = set(DEFAULT_RULES) if DEFAULT_RULES else None
                cfg_path = pkg_dir / "task.toml"
                if selected is not None and cfg_path.is_file() and LintConfig is not None:
                    raw_cfg = tomllib.loads(cfg_path.read_text(encoding="utf-8", errors="replace"))
                    lint_section = (
                        raw_cfg.get("metadata", {}).get("harbor", {}).get("lint", {})
                    )
                    if isinstance(lint_section, dict) and lint_section:
                        selected = LintConfig.model_validate(lint_section).apply(selected)
                raw_findings = lint_task(pkg_dir, selected_rules=selected)
                for f in raw_findings:
                    findings_list.append({
                        "rule": str(f.rule.value if hasattr(f.rule, "value") else f.rule),
                        "path": f.path,
                        "message": f.message,
                        "line": f.line,
                    })
            except Exception as exc:
                err = f"{err}; lint_task error: {exc}".strip("; ")

            results[task_id] = HarborLintCheck(
                task_id=task_id,
                harbor_installed=True,
                schema_valid=schema_valid,
                lint_findings=findings_list,
                error=err,
            )
            logger.info(
                "[HarborRunner] %s schema_valid=%s lint_findings=%d",
                task_id, schema_valid, len(findings_list),
            )

        out = self.output_dir / "harbor_schema_lint.json"
        out.write_text(
            json.dumps(
                {
                    tid: {
                        "harbor_installed": r.harbor_installed,
                        "schema_valid": r.schema_valid,
                        "lint_findings": r.lint_findings,
                        "error": r.error,
                    }
                    for tid, r in results.items()
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return results

    def run_nop(self, task_id: str, task_package_dir: Path) -> HarborRunResult:
        return self._run(task_id, task_package_dir, "nop")

    def run_oracle(self, task_id: str, task_package_dir: Path) -> HarborRunResult:
        return self._run(task_id, task_package_dir, "oracle")

    def run_all(
        self, packages: dict[str, Path]
    ) -> dict[str, dict[str, HarborRunResult]]:
        all_results: dict[str, dict[str, HarborRunResult]] = {}
        for task_id, pkg_dir in packages.items():
            nop_result = self.run_nop(task_id, pkg_dir)
            oracle_result = self.run_oracle(task_id, pkg_dir)
            all_results[task_id] = {"nop": nop_result, "oracle": oracle_result}
            logger.info(
                "[HarborRunner] %s — NOP: executed=%s reward=%s passed=%s | ORACLE: executed=%s reward=%s passed=%s",
                task_id,
                nop_result.executed, nop_result.reward, nop_result.passed,
                oracle_result.executed, oracle_result.reward, oracle_result.passed,
            )
        self._persist(all_results)
        return all_results

    def _run(
        self, task_id: str, task_package_dir: Path, agent: str
    ) -> HarborRunResult:
        out_dir = self.output_dir / task_id / agent
        out_dir.mkdir(parents=True, exist_ok=True)

        if not self.harbor_exe:
            return HarborRunResult(
                task_id=task_id,
                agent=agent,
                executed=False,
                reward=None,
                exit_code=-1,
                stdout="",
                stderr="",
                passed=False,
                reason="harbor CLI binary not found",
            )

        if not self.docker_running:
            return HarborRunResult(
                task_id=task_id,
                agent=agent,
                executed=False,
                reward=None,
                exit_code=-1,
                stdout="",
                stderr="",
                passed=False,
                reason="Docker daemon is not running or Docker is not installed on host",
            )

        cmd = [
            self.harbor_exe,
            "run",
            "-p", str(task_package_dir),
            "-a", agent,
            "-k", "1",
            "-o", str(out_dir),
            "--no-delete",
            "-y",
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        reward = self._extract_reward(out_dir, (result.stdout or "") + "\n" + (result.stderr or ""))
        expected = EXPECTED_REWARDS[agent]
        passed = reward is not None and abs(reward - expected) < 1e-6

        return HarborRunResult(
            task_id=task_id,
            agent=agent,
            executed=True,
            reward=reward,
            exit_code=result.returncode,
            stdout=result.stdout or "",
            stderr=result.stderr or "",
            passed=passed,
            reason="" if passed else f"Expected reward={expected}, observed reward={reward}",
        )

    def _extract_reward(self, out_dir: Path, output: str) -> float | None:
        # 1. Authoritative: look for Harbor verifier reward.txt / reward.json inside out_dir
        for rtxt in sorted(out_dir.rglob("reward.txt"), reverse=True):
            try:
                return float(rtxt.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                pass
        for rjson in sorted(out_dir.rglob("reward.json"), reverse=True):
            try:
                data = json.loads(rjson.read_text(encoding="utf-8"))
                if isinstance(data, dict) and "reward" in data:
                    return float(data["reward"])
                if isinstance(data, (int, float)):
                    return float(data)
            except (OSError, json.JSONDecodeError, ValueError):
                pass
        # 2. Fallback: stdout patterns
        for pattern in [r"reward[:\s=]+([0-9.]+)", r"score[:\s=]+([0-9.]+)"]:
            m = re.search(pattern, output, re.IGNORECASE)
            if m:
                try:
                    return float(m.group(1))
                except ValueError:
                    pass
        return None

    def _check_docker_daemon(self) -> bool:
        if not self.docker_exe:
            return False
        try:
            res = subprocess.run(
                [self.docker_exe, "info"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return res.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def _persist(self, all_results: dict[str, dict[str, HarborRunResult]]) -> None:
        summary = {
            "docker_running": self.docker_running,
            "harbor_cli_available": self.harbor_exe is not None,
            "tasks": {
                task_id: {
                    agent: {
                        "executed": r.executed,
                        "reward": r.reward,
                        "passed": r.passed,
                        "exit_code": r.exit_code,
                        "reason": r.reason,
                    }
                    for agent, r in runs.items()
                }
                for task_id, runs in all_results.items()
            },
        }
        out = self.output_dir / "harbor_validation_summary.json"
        out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        logger.info("[HarborRunner] Validation summary written to %s", out)
