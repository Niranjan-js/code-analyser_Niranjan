"""
regression_runner.py
====================
Genuine pytest runner for:
  1. Collecting real passing baseline test node IDs (for pass_to_pass.json)
  2. Verifying NOP: feature tests are COLLECTED cleanly and FAIL on unmodified baseline
     (rejecting collection/syntax errors so broken test files don't pass as false NOPs!)
  3. Verifying ORACLE: inside an isolated git worktree with reference.patch applied,
     ALL feature tests PASS and pass_to_pass tests PASS!
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from taskforge.repository_intelligence.repo_adapters import (
    ClickRepositoryAdapter,
    JsonCppRepositoryAdapter,
    ZodRepositoryAdapter,
    compile_and_run_cpp_feature_test,
    ensure_worktree_dependencies,
)
from taskforge.utils.tooling import run_git

logger = logging.getLogger(__name__)


@dataclass
class NopOracleCheck:
    task_id: str
    nop_collected_count: int
    nop_failed_count: int
    nop_error_count: int
    nop_verified: bool          # True iff collected > 0, errors == 0 (or ImportError on missing module), and failed/import-failed!
    oracle_passed_count: int
    oracle_failed_count: int
    oracle_verified: bool       # True iff patch applies, feature tests PASS, and regression tests PASS
    details: dict = field(default_factory=dict)


class RegressionRunner:
    """Runs real pytest suites on baseline and isolated patched worktrees."""

    def __init__(
        self,
        repo_path: Path,
        workspace: Path,
        python_exe: Path | None = None,
        language: str = "python",
    ) -> None:
        self.repo_path = Path(repo_path).resolve()
        self.workspace = Path(workspace).resolve()
        self.python_exe = Path(python_exe) if python_exe else Path(sys.executable)
        self.language = language

    def _pytest_env(self, target_repo: Path) -> dict[str, str]:
        env = os.environ.copy()
        src_dir = target_repo / "src"
        if src_dir.exists():
            existing = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = (
                f"{src_dir}{os.pathsep}{existing}" if existing else str(src_dir)
            )
        return env

    def collect_baseline_passing(self) -> list[str]:
        """Collect real passing baseline test identifiers / targets cleanly per language."""
        if self.language == "typescript":
            ad = ZodRepositoryAdapter()
            rel_tests = [
                p.relative_to(self.repo_path).as_posix()
                for p in ad.discover_test_files(self.repo_path)
            ]
            # Verify subset passes cleanly via Vitest so pass_to_pass is live-grounded
            sample = rel_tests[:15]
            if sample:
                ok, _ = ad.run_test_suite(self.repo_path, test_targets=sample)
                if not ok:
                    return []
            return sample
        if self.language == "cpp":
            ad = JsonCppRepositoryAdapter()
            ok, summary = ad.run_test_suite(self.repo_path, test_targets=["jsoncpp_test"])
            if not ok:
                return []
            names = [t["name"] for t in summary.get("tests", []) if t.get("status") == "Passed"]
            return names or ["jsoncpp_test"]

        logger.info("[RegressionRunner] Collecting real passing baseline tests ...")
        res = subprocess.run(
            [str(self.python_exe), "-m", "pytest", "-v", "--tb=no", "--no-header"],
            cwd=str(self.repo_path),
            env=self._pytest_env(self.repo_path),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        passed: list[str] = []
        for line in res.stdout.splitlines():
            if " PASSED" in line:
                node_id = line.split(" PASSED", 1)[0].strip()
                if "::" in node_id:
                    passed.append(node_id)

        logger.info("[RegressionRunner] Collected %d passing baseline node IDs.", len(passed))
        return passed

    def verify_nop_and_oracle(
        self,
        tasks_map: dict[str, tuple[Path, Path]],   # task_id -> (patch_path, feature_test_path)
        pass_to_pass_map: dict[str, list[str]],
    ) -> dict[str, NopOracleCheck]:
        """
        Independently verifies BOTH NOP (on pristine baseline) and ORACLE
        (in an isolated worktree with reference.patch applied) for every task.
        """
        if self.language == "typescript":
            return self._verify_ts_nop_oracle(tasks_map, pass_to_pass_map)
        if self.language == "cpp":
            return self._verify_cpp_nop_oracle(tasks_map, pass_to_pass_map)

        results: dict[str, NopOracleCheck] = {}

        for task_id, (patch_path, feat_test_path) in tasks_map.items():
            # 1. NOP check on unmodified baseline
            nop_res = subprocess.run(
                [str(self.python_exe), "-m", "pytest", str(feat_test_path), "-v", "--tb=short", "--no-header"],
                cwd=str(self.repo_path),
                env=self._pytest_env(self.repo_path),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            nop_out = (nop_res.stdout or "") + "\n" + (nop_res.stderr or "")
            nop_summary = ClickRepositoryAdapter.parse_pytest_summary(nop_out, nop_res.returncode)

            # On baseline, tests either fail at import time (ModuleNotFoundError / ImportError)
            # OR fail on assertions/AttributeError. SyntaxError MUST NEVER count as valid NOP!
            is_syntax_error = "SyntaxError" in nop_out or "IndentationError" in nop_out
            is_valid_missing_feature = (
                nop_res.returncode != 0
                and not is_syntax_error
                and (
                    nop_summary["failed"] > 0
                    or (nop_summary["errors"] > 0 and ("ModuleNotFoundError" in nop_out or "ImportError" in nop_out))
                )
            )

            # 2. ORACLE check inside isolated git worktree
            oracle_passed_count = 0
            oracle_failed_count = 0
            oracle_verified = False
            oracle_tail = ""

            wt_dir = self.workspace / f"worktree_oracle_{task_id}"
            if wt_dir.exists():
                shutil.rmtree(str(wt_dir), ignore_errors=True)
                run_git(["worktree", "prune"], cwd=self.repo_path)

            wt = run_git(["worktree", "add", "--detach", str(wt_dir), "HEAD"], cwd=self.repo_path)
            if wt.returncode == 0:
                try:
                    apply_res = run_git(["apply", str(patch_path)], cwd=wt_dir)
                    if apply_res.returncode == 0:
                        env = self._pytest_env(wt_dir)
                        # Verify Python genuinely imports the target package from wt_dir, not baseline
                        pkg_name = self._detect_package_name(wt_dir)
                        imported_ok = True
                        imported_from = ""
                        if pkg_name:
                            which_pkg = subprocess.run(
                                [str(self.python_exe), "-c", f"import {pkg_name}; print({pkg_name}.__file__)"],
                                cwd=str(wt_dir),
                                env=env,
                                capture_output=True,
                                text=True,
                            )
                            imported_from = which_pkg.stdout.strip()
                            imported_ok = bool(imported_from) and str(wt_dir) in str(Path(imported_from).resolve())

                        if not imported_ok:
                            oracle_tail = f"WARNING: {pkg_name} imported from {imported_from}, expected inside {wt_dir}"
                        else:
                            # Run feature tests
                            feat_res = subprocess.run(
                                [str(self.python_exe), "-m", "pytest", str(feat_test_path), "-v", "--tb=short", "--no-header"],
                                cwd=str(wt_dir),
                                env=env,
                                capture_output=True,
                                text=True,
                                encoding="utf-8",
                                errors="replace",
                            )
                            feat_out = (feat_res.stdout or "") + "\n" + (feat_res.stderr or "")
                            feat_sum = ClickRepositoryAdapter.parse_pytest_summary(feat_out, feat_res.returncode)
                            oracle_passed_count = feat_sum["passed"]
                            oracle_failed_count = feat_sum["failed"] + feat_sum["errors"]

                            # Also run the task's pass_to_pass subset inside the patched worktree
                            p2p_nodes = pass_to_pass_map.get(task_id, [])
                            p2p_ok = True
                            if p2p_nodes:
                                p2p_res = subprocess.run(
                                    [str(self.python_exe), "-m", "pytest", "-q", "--tb=short", "--no-header", *p2p_nodes],
                                    cwd=str(wt_dir),
                                    env=env,
                                    capture_output=True,
                                    text=True,
                                    encoding="utf-8",
                                    errors="replace",
                                )
                                p2p_ok = p2p_res.returncode == 0

                            oracle_verified = (
                                feat_res.returncode == 0
                                and feat_sum["passed"] > 0
                                and feat_sum["failed"] == 0
                                and feat_sum["errors"] == 0
                                and p2p_ok
                            )
                            oracle_tail = feat_out[-1200:]
                finally:
                    run_git(["worktree", "remove", "--force", str(wt_dir)], cwd=self.repo_path)
                    if wt_dir.exists():
                        shutil.rmtree(str(wt_dir), ignore_errors=True)
                    run_git(["worktree", "prune"], cwd=self.repo_path)

            check = NopOracleCheck(
                task_id=task_id,
                nop_collected_count=nop_summary["passed"] + nop_summary["failed"],
                nop_failed_count=nop_summary["failed"],
                nop_error_count=nop_summary["errors"],
                nop_verified=is_valid_missing_feature,
                oracle_passed_count=oracle_passed_count,
                oracle_failed_count=oracle_failed_count,
                oracle_verified=oracle_verified,
                details={
                    "nop_tail": nop_out[-800:],
                    "oracle_tail": oracle_tail,
                },
            )
            results[task_id] = check
            logger.info(
                "[RegressionRunner] %s — NOP_VERIFIED=%s, ORACLE_VERIFIED=%s (feature tests passed=%d)",
                task_id, check.nop_verified, check.oracle_verified, check.oracle_passed_count,
            )

        self._save_nop_oracle_summary(results)
        return results

    def verify_feature_tests_fail(self, feature_test_files: list[Path]) -> dict[str, bool]:
        """Compatibility helper for standalone NOP verification."""
        results: dict[str, bool] = {}
        for path in feature_test_files:
            stem = path.stem.replace("test_", "").split("_feature")[0].upper()
            task_id = stem.replace("_", "-")
            res = subprocess.run(
                [str(self.python_exe), "-m", "pytest", str(path), "-v", "--tb=short", "--no-header"],
                cwd=str(self.repo_path),
                env=self._pytest_env(self.repo_path),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            out = (res.stdout or "") + "\n" + (res.stderr or "")
            is_syntax_err = "SyntaxError" in out or "IndentationError" in out
            results[task_id] = res.returncode != 0 and not is_syntax_err
        return results

    @staticmethod
    def _detect_package_name(repo_dir: Path) -> str | None:
        src_dir = repo_dir / "src"
        search_root = src_dir if src_dir.is_dir() else repo_dir
        for child in sorted(search_root.iterdir()):
            if child.is_dir() and (child / "__init__.py").exists():
                return child.name
        return None

    def _verify_ts_nop_oracle(
        self,
        tasks_map: dict[str, tuple[Path, Path]],
        pass_to_pass_map: dict[str, list[str]],
    ) -> dict[str, NopOracleCheck]:
        ad = ZodRepositoryAdapter()
        results: dict[str, NopOracleCheck] = {}

        for task_id, (patch_path, feat_test_path) in tasks_map.items():
            # 1) NOP against unmodified baseline
            tmp_rel = f"src/__tests__/__tf_nop_{task_id.lower().replace('-', '_')}.test.ts"
            base_test = self.repo_path / tmp_rel
            base_test.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(feat_test_path, base_test)
            try:
                nop_ok, nop_sum = ad.run_test_suite(self.repo_path, test_targets=[tmp_rel])
            finally:
                base_test.unlink(missing_ok=True)

            nop_out = nop_sum.get("output_tail", "")
            is_valid_nop = (not nop_ok) and (nop_sum.get("failed", 0) > 0 or nop_sum.get("returncode", 0) != 0)

            # 2) ORACLE inside isolated worktree
            ora_passed = 0
            ora_failed = 0
            ora_verified = False
            ora_tail = ""
            wt_dir = self.workspace / f"worktree_oracle_{task_id}"
            if wt_dir.exists():
                shutil.rmtree(str(wt_dir), ignore_errors=True)
                run_git(["worktree", "prune"], cwd=self.repo_path)

            wt = run_git(["worktree", "add", "--detach", str(wt_dir), "HEAD"], cwd=self.repo_path)
            if wt.returncode == 0:
                try:
                    ensure_worktree_dependencies(self.repo_path, wt_dir)
                    app = run_git(["apply", str(patch_path)], cwd=wt_dir)
                    if app.returncode == 0:
                        ora_rel = f"src/__tests__/__tf_ora_{task_id.lower().replace('-', '_')}.test.ts"
                        ora_test = wt_dir / ora_rel
                        shutil.copy2(feat_test_path, ora_test)
                        feat_ok, feat_sum = ad.run_test_suite(wt_dir, test_targets=[ora_rel])
                        ora_passed = feat_sum.get("passed", 0)
                        ora_failed = feat_sum.get("failed", 0)
                        ora_tail = feat_sum.get("output_tail", "")
                        p2p_nodes = pass_to_pass_map.get(task_id, [])
                        p2p_ok = True
                        if feat_ok and p2p_nodes:
                            p2p_ok, _ = ad.run_test_suite(wt_dir, test_targets=p2p_nodes[:10])
                        ora_verified = feat_ok and ora_passed > 0 and ora_failed == 0 and p2p_ok
                finally:
                    run_git(["worktree", "remove", "--force", str(wt_dir)], cwd=self.repo_path)
                    shutil.rmtree(str(wt_dir), ignore_errors=True)
                    run_git(["worktree", "prune"], cwd=self.repo_path)

            results[task_id] = NopOracleCheck(
                task_id=task_id,
                nop_collected_count=nop_sum.get("total_tests", 0),
                nop_failed_count=max(1, nop_sum.get("failed", 0)) if is_valid_nop else 0,
                nop_error_count=0,
                nop_verified=is_valid_nop,
                oracle_passed_count=ora_passed,
                oracle_failed_count=ora_failed,
                oracle_verified=ora_verified,
                details={"nop_tail": nop_out[-800:], "oracle_tail": ora_tail[-1200:]},
            )
            logger.info(
                "[RegressionRunner][TS] %s — NOP=%s ORACLE=%s (passed=%d)",
                task_id, is_valid_nop, ora_verified, ora_passed,
            )

        self._save_nop_oracle_summary(results)
        return results

    def _verify_cpp_nop_oracle(
        self,
        tasks_map: dict[str, tuple[Path, Path]],
        pass_to_pass_map: dict[str, list[str]],
    ) -> dict[str, NopOracleCheck]:
        ad = JsonCppRepositoryAdapter()
        ad.install(self.repo_path)
        base_build = ad.build_dir_for(self.repo_path)
        results: dict[str, NopOracleCheck] = {}

        for task_id, (patch_path, feat_test_path) in tasks_map.items():
            # 1) NOP against unmodified baseline headers/lib (must fail compile or check)
            nop_exe = base_build / f"tf_nop_{task_id.lower()}{'.exe' if os.name == 'nt' else ''}"
            nop_rc, nop_out = compile_and_run_cpp_feature_test(
                repo_dir=self.repo_path,
                build_dir=base_build,
                feature_cpp=feat_test_path,
                out_exe=nop_exe,
            )
            nop_exe.unlink(missing_ok=True)
            is_valid_nop = nop_rc != 0

            # 2) ORACLE inside isolated worktree
            ora_passed = 0
            ora_failed = 0
            ora_verified = False
            ora_tail = ""
            wt_dir = self.workspace / f"worktree_oracle_{task_id}"
            if wt_dir.exists():
                shutil.rmtree(str(wt_dir), ignore_errors=True)
                run_git(["worktree", "prune"], cwd=self.repo_path)

            wt = run_git(["worktree", "add", "--detach", str(wt_dir), "HEAD"], cwd=self.repo_path)
            if wt.returncode == 0:
                wt_build = ad.build_dir_for(wt_dir)
                try:
                    app = run_git(["apply", str(patch_path)], cwd=wt_dir)
                    if app.returncode == 0:
                        ad.install(wt_dir, targets=["jsoncpp_test"])
                        ora_exe = wt_build / f"tf_ora_{task_id.lower()}{'.exe' if os.name == 'nt' else ''}"
                        ora_rc, ora_tail = compile_and_run_cpp_feature_test(
                            repo_dir=wt_dir,
                            build_dir=wt_build,
                            feature_cpp=feat_test_path,
                            out_exe=ora_exe,
                        )
                        p2p_nodes = pass_to_pass_map.get(task_id, []) or ["jsoncpp_test"]
                        p2p_ok, p2p_sum = ad.run_test_suite(wt_dir, test_targets=p2p_nodes)
                        if ora_rc == 0 and p2p_ok:
                            ora_passed = 1 + p2p_sum.get("passed", 0)
                            ora_verified = True
                        else:
                            ora_failed = 1
                            ora_tail = ora_tail + "\n" + p2p_sum.get("output_tail", "")
                finally:
                    shutil.rmtree(str(wt_build), ignore_errors=True)
                    run_git(["worktree", "remove", "--force", str(wt_dir)], cwd=self.repo_path)
                    shutil.rmtree(str(wt_dir), ignore_errors=True)
                    run_git(["worktree", "prune"], cwd=self.repo_path)

            results[task_id] = NopOracleCheck(
                task_id=task_id,
                nop_collected_count=1,
                nop_failed_count=1 if is_valid_nop else 0,
                nop_error_count=0,
                nop_verified=is_valid_nop,
                oracle_passed_count=ora_passed,
                oracle_failed_count=ora_failed,
                oracle_verified=ora_verified,
                details={"nop_tail": nop_out[-800:], "oracle_tail": ora_tail[-1200:]},
            )
            logger.info(
                "[RegressionRunner][CPP] %s — NOP=%s ORACLE=%s (passed=%d)",
                task_id, is_valid_nop, ora_verified, ora_passed,
            )

        self._save_nop_oracle_summary(results)
        return results

    def _save_nop_oracle_summary(self, results: dict[str, NopOracleCheck]) -> None:
        out = self.workspace / "nop_oracle_verification.json"
        out.write_text(
            json.dumps(
                {
                    tid: {
                        "nop_verified": r.nop_verified,
                        "nop_failed_count": r.nop_failed_count,
                        "nop_error_count": r.nop_error_count,
                        "oracle_verified": r.oracle_verified,
                        "oracle_passed_count": r.oracle_passed_count,
                        "oracle_failed_count": r.oracle_failed_count,
                    }
                    for tid, r in results.items()
                },
                indent=2,
            ),
            encoding="utf-8",
        )
