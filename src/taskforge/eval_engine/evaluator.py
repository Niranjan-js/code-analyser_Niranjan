"""
evaluator.py
============
Isolated worktree evaluation harness comparing coding agents against generated
Harbor task packages (`CLICK-*`, `ZOD-*`, `JSONCPP-*`).

Key guarantees:
  - Candidate / LLM agents receive ONLY `instruction.md` and read-only repo baseline paths
    (zero exposure to `solution/` or `tests/`).
  - Grading always runs hidden feature_tests + pass_to_pass inside clean worktrees.
  - Emits reproducible per-task and per-agent leaderboard JSON + Markdown reports.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from taskforge.repository_intelligence.repo_adapters import (
    ClickRepositoryAdapter,
    JsonCppRepositoryAdapter,
    ZodRepositoryAdapter,
    compile_and_run_cpp_feature_test,
    ensure_worktree_dependencies,
)
from taskforge.utils.tooling import run_git, write_lf_text

logger = logging.getLogger(__name__)


@dataclass
class TaskPromptContext:
    """Sanitized blind prompt payload visible to evaluated coding agents."""

    task_id: str
    repo_name: str
    language: str
    base_commit: str
    instruction_markdown: str
    repo_files_sample: list[str]


@dataclass
class AgentEvalRecord:
    task_id: str
    agent_name: str
    difficulty: str
    prompt_leakage_free: bool
    patch_applied: bool
    fail_to_pass_passed: bool
    pass_to_pass_passed: bool
    reward: float
    elapsed_seconds: float
    diff_lines: int
    error: str = ""


class BaseCodingAgent(ABC):
    """Pluggable agent interface for solving TaskForge coding benchmarks."""

    name: str
    mode: str = "blind"  # "nop" | "oracle" | "blind"

    @abstractmethod
    def solve(
        self,
        prompt: TaskPromptContext,
        worktree_dir: Path,
        pkg_dir: Path | None = None,
    ) -> str:
        """Return a unified git diff solving *prompt* (must NOT mutate *worktree_dir* permanently)."""


class NopBaselineAgent(BaseCodingAgent):
    name = "nop-baseline"
    mode = "nop"

    def solve(
        self,
        prompt: TaskPromptContext,
        worktree_dir: Path,
        pkg_dir: Path | None = None,
    ) -> str:
        return ""


class OracleReferenceAgent(BaseCodingAgent):
    name = "oracle-reference"
    mode = "oracle"

    def solve(
        self,
        prompt: TaskPromptContext,
        worktree_dir: Path,
        pkg_dir: Path | None = None,
    ) -> str:
        if pkg_dir is None:
            return ""
        patch = pkg_dir / "solution" / "reference.patch"
        return patch.read_text(encoding="utf-8", errors="replace") if patch.is_file() else ""


class BlindCandidateAgent(BaseCodingAgent):
    """Applies externally produced patches under strict blind evaluation (`pkg_dir` ignored)."""

    def __init__(self, name: str, patches_by_task: dict[str, str | Path]) -> None:
        self.name = name
        self.mode = "blind"
        self._patches = dict(patches_by_task)

    def solve(
        self,
        prompt: TaskPromptContext,
        worktree_dir: Path,
        pkg_dir: Path | None = None,
    ) -> str:
        raw = self._patches.get(prompt.task_id)
        if not raw:
            return ""
        p = Path(raw) if isinstance(raw, Path) or (isinstance(raw, str) and len(raw) < 260 and Path(raw).is_file()) else None
        if p and p.is_file():
            return p.read_text(encoding="utf-8", errors="replace")
        return str(raw)


class BlindLLMAgent(BaseCodingAgent):
    """Queries configured OpenAI/Anthropic/Gemini endpoints using ONLY `instruction.md`."""

    def __init__(
        self,
        provider: str,
        api_key: str,
        model: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self.name = f"llm-{provider}-{model or 'default'}"
        self.mode = "blind"
        self.provider = provider
        self.api_key = api_key
        self.model = model
        self.base_url = base_url

    def solve(
        self,
        prompt: TaskPromptContext,
        worktree_dir: Path,
        pkg_dir: Path | None = None,
    ) -> str:
        import requests

        system_prompt = (
            f"You are solving a {prompt.language} feature engineering task on repository '{prompt.repo_name}' "
            f"at commit {prompt.base_commit}.\nReturn ONLY a valid unified git diff patch applying cleanly from repo root."
        )
        user_msg = (
            f"{prompt.instruction_markdown}\n\nRepository files:\n"
            + "\n".join(f"- {f}" for f in prompt.repo_files_sample[:40])
        )
        if self.provider == "openai":
            url = (self.base_url or "https://api.openai.com").rstrip("/") + "/v1/chat/completions"
            res = requests.post(
                url,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={
                    "model": self.model or "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_msg},
                    ],
                    "temperature": 0.1,
                },
                timeout=60,
            )
            res.raise_for_status()
            text = res.json()["choices"][0]["message"]["content"]
        elif self.provider == "anthropic":
            url = (self.base_url or "https://api.anthropic.com").rstrip("/") + "/v1/messages"
            res = requests.post(
                url,
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model or "claude-3-5-sonnet-latest",
                    "max_tokens": 2048,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_msg}],
                },
                timeout=60,
            )
            res.raise_for_status()
            text = res.json()["content"][0]["text"]
        elif self.provider == "gemini":
            m = self.model or "gemini-1.5-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
            res = requests.post(
                url,
                headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
                json={"contents": [{"parts": [{"text": system_prompt + "\n\n" + user_msg}]}]},
                timeout=60,
            )
            res.raise_for_status()
            text = res.json()["candidates"][0]["content"]["parts"][0]["text"]
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

        m_diff = re.search(r"```(?:diff|patch)?\n(.*?)```", text, flags=re.DOTALL)
        return (m_diff.group(1) if m_diff else text).strip() + "\n"


class AgentBenchmarkEvaluator:
    """Runs isolated agent benchmarks against generated Harbor packages."""

    def __init__(
        self,
        repo_path: Path,
        packages_dir: Path,
        workspace: Path,
        output_dir: Path | None = None,
        python_exe: Path | None = None,
    ) -> None:
        self.repo_path = Path(repo_path).resolve()
        self.packages_dir = Path(packages_dir).resolve()
        self.workspace = Path(workspace).resolve()
        self.output_dir = Path(output_dir).resolve() if output_dir else (self.workspace.parent / "outputs" / "eval_reports")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.python_exe = Path(python_exe) if python_exe else Path(sys.executable)

    def _discover_packages(self, task_ids: list[str] | None = None) -> list[Path]:
        pkgs = [
            p for p in sorted(self.packages_dir.iterdir())
            if p.is_dir() and (p / "task.toml").is_file()
        ]
        if task_ids:
            wanted = set(task_ids)
            pkgs = [p for p in pkgs if p.name in wanted]
        return pkgs

    @staticmethod
    def _detect_package_language(pkg_dir: Path, meta: dict[str, Any]) -> str:
        tid = str(meta.get("task_id", pkg_dir.name)).upper()
        if tid.startswith("ZOD-") or any((pkg_dir / "tests" / "feature_tests").glob("*.ts")):
            return "typescript"
        if tid.startswith("JSONCPP-") or any((pkg_dir / "tests" / "feature_tests").glob("*.cpp")):
            return "cpp"
        return "python"

    def evaluate_agents(
        self,
        agents: list[BaseCodingAgent],
        task_ids: list[str] | None = None,
        include_regression: bool = True,
    ) -> dict[str, Any]:
        packages = self._discover_packages(task_ids)
        records: list[AgentEvalRecord] = []

        for agent in agents:
            for pkg_dir in packages:
                rec = self._evaluate_one(agent, pkg_dir, include_regression=include_regression)
                records.append(rec)
                logger.info(
                    "[EvalHarness] agent=%s task=%s reward=%.1f apply=%s feat=%s p2p=%s (%.1fs)",
                    rec.agent_name, rec.task_id, rec.reward, rec.patch_applied,
                    rec.fail_to_pass_passed, rec.pass_to_pass_passed, rec.elapsed_seconds,
                )

        summary = self._build_summary(records, packages)
        (self.output_dir / "leaderboard.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        (self.output_dir / "leaderboard.md").write_text(
            self._render_markdown(summary), encoding="utf-8"
        )
        return summary

    def _evaluate_one(
        self,
        agent: BaseCodingAgent,
        pkg_dir: Path,
        include_regression: bool = True,
    ) -> AgentEvalRecord:
        started = time.time()
        toml_data = tomllib.loads((pkg_dir / "task.toml").read_text(encoding="utf-8"))
        meta = toml_data.get("metadata", {})
        task_id = str(meta.get("task_id", pkg_dir.name))
        difficulty = str(meta.get("difficulty", "medium"))
        lang = self._detect_package_language(pkg_dir, meta)
        repo_name = "zod" if lang == "typescript" else "jsoncpp" if lang == "cpp" else "click"
        instruction_md = (pkg_dir / "instruction.md").read_text(encoding="utf-8", errors="replace")
        leakage_free = ("diff --git" not in instruction_md) and ("@@ -" not in instruction_md)

        wt_dir = Path(tempfile.mkdtemp(prefix=f"tf_eval_{task_id}_"))
        shutil.rmtree(wt_dir, ignore_errors=True)
        wt = run_git(["worktree", "add", "--detach", str(wt_dir), "HEAD"], cwd=self.repo_path)
        if wt.returncode != 0:
            return AgentEvalRecord(
                task_id=task_id,
                agent_name=agent.name,
                difficulty=difficulty,
                prompt_leakage_free=leakage_free,
                patch_applied=False,
                fail_to_pass_passed=False,
                pass_to_pass_passed=False,
                reward=0.0,
                elapsed_seconds=round(time.time() - started, 2),
                diff_lines=0,
                error=f"Worktree creation failed: {wt.stderr}",
            )

        try:
            repo_sample = sorted(
                p.relative_to(wt_dir).as_posix()
                for p in wt_dir.rglob("*")
                if p.is_file() and ".git" not in p.parts and "node_modules" not in p.parts
            )[:80]
            prompt = TaskPromptContext(
                task_id=task_id,
                repo_name=repo_name,
                language=lang,
                base_commit=str(meta.get("base_commit", "")),
                instruction_markdown=instruction_md,
                repo_files_sample=repo_sample,
            )

            # Blind agents never receive pkg_dir containing reference.patch or hidden tests
            passed_pkg = pkg_dir if agent.mode == "oracle" else None
            diff_text = agent.solve(prompt, wt_dir, pkg_dir=passed_pkg)
            diff_lines = len([l for l in diff_text.splitlines() if l.startswith(("+", "-")) and not l.startswith(("+++", "---"))])

            patch_applied = True
            if agent.mode != "nop":
                if not diff_text.strip():
                    patch_applied = False
                else:
                    patch_file = wt_dir / ".tf_candidate.patch"
                    write_lf_text(patch_file, diff_text)
                    app = run_git(["apply", "--whitespace=fix", str(patch_file)], cwd=wt_dir)
                    patch_file.unlink(missing_ok=True)
                    patch_applied = app.returncode == 0
                    if not patch_applied:
                        return AgentEvalRecord(
                            task_id=task_id,
                            agent_name=agent.name,
                            difficulty=difficulty,
                            prompt_leakage_free=leakage_free,
                            patch_applied=False,
                            fail_to_pass_passed=False,
                            pass_to_pass_passed=False,
                            reward=0.0,
                            elapsed_seconds=round(time.time() - started, 2),
                            diff_lines=diff_lines,
                            error=f"git apply failed: {app.stderr.strip()}",
                        )

            feat_ok, reg_ok, err = self._grade_worktree(
                wt_dir=wt_dir,
                pkg_dir=pkg_dir,
                language=lang,
                include_regression=include_regression,
            )
            reward = 1.0 if (feat_ok and reg_ok) else 0.0
            return AgentEvalRecord(
                task_id=task_id,
                agent_name=agent.name,
                difficulty=difficulty,
                prompt_leakage_free=leakage_free,
                patch_applied=patch_applied,
                fail_to_pass_passed=feat_ok,
                pass_to_pass_passed=reg_ok,
                reward=reward,
                elapsed_seconds=round(time.time() - started, 2),
                diff_lines=diff_lines,
                error=err,
            )
        finally:
            run_git(["worktree", "remove", "--force", str(wt_dir)], cwd=self.repo_path)
            shutil.rmtree(wt_dir, ignore_errors=True)
            run_git(["worktree", "prune"], cwd=self.repo_path)

    def _grade_worktree(
        self,
        *,
        wt_dir: Path,
        pkg_dir: Path,
        language: str,
        include_regression: bool,
    ) -> tuple[bool, bool, str]:
        feat_files = list((pkg_dir / "tests" / "feature_tests").glob("*"))
        if not feat_files:
            return False, False, "Missing hidden feature_tests artifact"
        feat_path = feat_files[0]
        p2p_file = pkg_dir / "tests" / "pass_to_pass.json"
        p2p_list = json.loads(p2p_file.read_text(encoding="utf-8")) if p2p_file.is_file() else []

        if language == "python":
            env = os.environ.copy()
            src_dir = wt_dir / "src"
            if src_dir.is_dir():
                env["PYTHONPATH"] = str(src_dir) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
            f_res = subprocess.run(
                [str(self.python_exe), "-m", "pytest", str(feat_path), "-q", "--tb=short", "--no-header"],
                cwd=str(wt_dir), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            feat_ok = f_res.returncode == 0
            reg_ok = True
            if include_regression and p2p_list:
                r_res = subprocess.run(
                    [str(self.python_exe), "-m", "pytest", "-q", "--tb=short", "--no-header", *p2p_list],
                    cwd=str(wt_dir), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                )
                reg_ok = r_res.returncode == 0
            err = "" if (feat_ok and reg_ok) else ((f_res.stdout or "")[-400:].strip())
            return feat_ok, reg_ok, err

        if language == "typescript":
            ensure_worktree_dependencies(self.repo_path, wt_dir)
            ad = ZodRepositoryAdapter()
            tmp_rel = f"src/__tests__/__tf_eval_{feat_path.stem}.test.ts"
            tmp_dst = wt_dir / tmp_rel
            tmp_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(feat_path, tmp_dst)
            try:
                feat_ok, f_sum = ad.run_test_suite(wt_dir, test_targets=[tmp_rel])
            finally:
                tmp_dst.unlink(missing_ok=True)
            reg_ok = True
            if include_regression and p2p_list:
                reg_ok, _ = ad.run_test_suite(wt_dir, test_targets=p2p_list[:10])
            return feat_ok, reg_ok, "" if (feat_ok and reg_ok) else f_sum.get("output_tail", "")[-400:]

        # C++ (JsonCpp)
        ad = JsonCppRepositoryAdapter()
        try:
            ad.install(
                wt_dir,
                targets=["jsoncpp_test"] if include_regression else ["jsoncpp_static"],
                configure_tests=include_regression,
            )
        except Exception as exc:
            return False, False, f"Build failed: {exc}"
        build_dir = ad.build_dir_for(wt_dir)
        try:
            exe_path = build_dir / f"tf_eval{'.exe' if os.name == 'nt' else ''}"
            rc, out = compile_and_run_cpp_feature_test(wt_dir, build_dir, feat_path, exe_path)
            feat_ok = rc == 0
            reg_ok = True
            if include_regression:
                reg_ok, _ = ad.run_test_suite(wt_dir, test_targets=p2p_list[:2] or ["jsoncpp_test"])
            return feat_ok, reg_ok, "" if (feat_ok and reg_ok) else out[-400:]
        finally:
            shutil.rmtree(build_dir, ignore_errors=True)

    @staticmethod
    def _build_summary(records: list[AgentEvalRecord], packages: list[Path]) -> dict[str, Any]:
        agents_seen = list(dict.fromkeys(r.agent_name for r in records))
        leaderboard: list[dict[str, Any]] = []
        for agent_name in agents_seen:
            subset = [r for r in records if r.agent_name == agent_name]
            n = len(subset)
            solved = sum(1 for r in subset if r.reward >= 1.0)
            applied = sum(1 for r in subset if r.patch_applied)
            feat_pass = sum(1 for r in subset if r.fail_to_pass_passed)
            reg_pass = sum(1 for r in subset if r.pass_to_pass_passed)
            by_diff: dict[str, dict[str, Any]] = {}
            for diff in sorted({r.difficulty for r in subset}):
                ds = [r for r in subset if r.difficulty == diff]
                d_solved = sum(1 for r in ds if r.reward >= 1.0)
                by_diff[diff] = {
                    "tasks": len(ds),
                    "solved": d_solved,
                    "pass_rate": round(d_solved / len(ds), 4) if ds else 0.0,
                }
            leaderboard.append({
                "agent": agent_name,
                "tasks_evaluated": n,
                "solved": solved,
                "pass_at_1": round(solved / n, 4) if n else 0.0,
                "patch_apply_rate": round(applied / n, 4) if n else 0.0,
                "fail_to_pass_rate": round(feat_pass / n, 4) if n else 0.0,
                "regression_preservation_rate": round(reg_pass / n, 4) if n else 0.0,
                "avg_elapsed_seconds": round(sum(r.elapsed_seconds for r in subset) / n, 2) if n else 0.0,
                "by_difficulty": by_diff,
            })
        leaderboard.sort(key=lambda x: (-x["pass_at_1"], x["avg_elapsed_seconds"]))
        return {
            "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "tasks_count": len(packages),
            "leaderboard": leaderboard,
            "runs": [
                {
                    "agent": r.agent_name,
                    "task_id": r.task_id,
                    "difficulty": r.difficulty,
                    "prompt_leakage_free": r.prompt_leakage_free,
                    "patch_applied": r.patch_applied,
                    "fail_to_pass_passed": r.fail_to_pass_passed,
                    "pass_to_pass_passed": r.pass_to_pass_passed,
                    "reward": r.reward,
                    "elapsed_seconds": r.elapsed_seconds,
                    "diff_lines": r.diff_lines,
                    "error": r.error,
                }
                for r in records
            ],
        }

    @staticmethod
    def _render_markdown(summary: dict[str, Any]) -> str:
        lines = [
            "# NIRAN TASKFORGE AI — Agent Evaluation Leaderboard",
            "",
            f"- **Generated:** `{summary['generated_at_utc']}`",
            f"- **Tasks Evaluated:** `{summary['tasks_count']}`",
            "",
            "| Agent | Solved | pass@1 | Apply Rate | Feature Pass | Regression Pass | Avg Time (s) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for row in summary["leaderboard"]:
            lines.append(
                f"| `{row['agent']}` | {row['solved']}/{row['tasks_evaluated']} | "
                f"{row['pass_at_1']*100:.1f}% | {row['patch_apply_rate']*100:.1f}% | "
                f"{row['fail_to_pass_rate']*100:.1f}% | {row['regression_preservation_rate']*100:.1f}% | "
                f"{row['avg_elapsed_seconds']:.2f} |"
            )
        return "\n".join(lines) + "\n"
