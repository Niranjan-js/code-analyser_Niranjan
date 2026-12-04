"""
patch_validator.py
==================
Genuine isolated worktree validation for generated patches:
  1. Verifies `git apply --check` cleanly on the unmodified baseline
  2. Creates an isolated git worktree and applies the patch
  3. Parses EVERY modified/added .py file with ast.parse() (no broken hunk-snippet false errors)
  4. Verifies `click.__file__` resolves inside the isolated worktree (via PYTHONPATH)
  5. Runs the full upstream Click test suite to confirm ZERO regressions
"""

from __future__ import annotations

import ast
import logging
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from taskforge.repository_intelligence.repo_adapters import (
    ensure_worktree_dependencies,
    get_repository_adapter,
)
from taskforge.utils.tooling import run_git

logger = logging.getLogger(__name__)


@dataclass
class PatchValidationResult:
    task_id: str
    applies_cleanly: bool
    syntax_valid: bool
    regression_safe: bool
    changed_files: list[str] = field(default_factory=list)
    test_summary: dict = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


class PatchValidator:
    """Validates patches in isolated git worktrees without mutating the baseline clone."""

    def __init__(
        self,
        repo_path: Path,
        workspace: Path,
        repo_name: str = "click",
        python_exe: Path | None = None,
    ) -> None:
        self.repo_path = Path(repo_path).resolve()
        self.workspace = Path(workspace).resolve()
        self.repo_name = repo_name
        self.python_exe = Path(python_exe) if python_exe else Path(sys.executable)

    def validate(self, task_id: str, patch_path: Path) -> PatchValidationResult:
        errors: list[str] = []
        changed_files: list[str] = []
        test_summary: dict = {}

        applies = self._check_git_apply(patch_path, errors)
        if not applies:
            return PatchValidationResult(
                task_id=task_id,
                applies_cleanly=False,
                syntax_valid=False,
                regression_safe=False,
                changed_files=[],
                test_summary={},
                errors=errors,
            )

        worktree_path = self.workspace / f"worktree_val_{task_id}"
        if worktree_path.exists():
            shutil.rmtree(str(worktree_path), ignore_errors=True)
            run_git(["worktree", "prune"], cwd=self.repo_path)

        wt = run_git(
            ["worktree", "add", "--detach", str(worktree_path), "HEAD"],
            cwd=self.repo_path,
        )
        if wt.returncode != 0:
            errors.append(f"Failed to create validation worktree: {wt.stderr}")
            return PatchValidationResult(
                task_id=task_id,
                applies_cleanly=True,
                syntax_valid=False,
                regression_safe=False,
                errors=errors,
            )

        syntax_valid = False
        regression_safe = False
        try:
            app = run_git(["apply", str(patch_path)], cwd=worktree_path)
            if app.returncode != 0:
                errors.append(f"git apply inside worktree failed: {app.stderr}")
                return PatchValidationResult(
                    task_id=task_id,
                    applies_cleanly=False,
                    syntax_valid=False,
                    regression_safe=False,
                    errors=errors,
                )

            status_res = run_git(["status", "--porcelain"], cwd=worktree_path, check=True)
            for line in status_res.stdout.splitlines():
                rel = line[3:].strip().split(" -> ")[-1]
                if rel:
                    changed_files.append(rel)

            # Parse every modified/added source file
            syntax_valid = self._check_changed_files_syntax(worktree_path, changed_files, errors)

            # Run full upstream regression suite against the worktree
            if syntax_valid:
                adapter = get_repository_adapter(self.repo_name)
                ensure_worktree_dependencies(self.repo_path, worktree_path)
                passed, test_summary = adapter.run_test_suite(
                    worktree_path,
                    python_exe=self.python_exe,
                )
                regression_safe = passed
                if not passed:
                    errors.append(
                        f"Regression suite failed for {task_id}: {test_summary.get('output_tail', '')[-600:]}"
                    )
        finally:
            run_git(["worktree", "remove", "--force", str(worktree_path)], cwd=self.repo_path)
            if worktree_path.exists():
                shutil.rmtree(str(worktree_path), ignore_errors=True)
            run_git(["worktree", "prune"], cwd=self.repo_path)

        logger.info(
            "[PatchValidator] %s — apply=%s syntax=%s regression=%s (passed=%s)",
            task_id, applies, syntax_valid, regression_safe, test_summary.get("passed"),
        )
        return PatchValidationResult(
            task_id=task_id,
            applies_cleanly=applies,
            syntax_valid=syntax_valid,
            regression_safe=regression_safe,
            changed_files=changed_files,
            test_summary=test_summary,
            errors=errors,
        )

    def _check_git_apply(self, patch_path: Path, errors: list[str]) -> bool:
        res = run_git(["apply", "--check", str(patch_path)], cwd=self.repo_path)
        if res.returncode != 0:
            errors.append(f"git apply --check failed: {res.stderr.strip()}")
            return False
        return True

    @staticmethod
    def _check_changed_files_syntax(
        worktree_path: Path, changed_files: list[str], errors: list[str]
    ) -> bool:
        import json

        all_ok = True
        for rel in changed_files:
            full = worktree_path / rel
            if not full.exists():
                continue
            text = full.read_text(encoding="utf-8", errors="replace")
            if rel.endswith(".py"):
                try:
                    ast.parse(text, filename=rel)
                except SyntaxError as exc:
                    errors.append(f"Syntax error in {rel}:{exc.lineno}: {exc.msg}")
                    all_ok = False
            elif rel.endswith(".json"):
                try:
                    json.loads(text)
                except json.JSONDecodeError as exc:
                    errors.append(f"JSON syntax error in {rel}:{exc.lineno}: {exc.msg}")
                    all_ok = False
        return all_ok
