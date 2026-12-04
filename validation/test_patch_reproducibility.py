"""
validation/test_patch_reproducibility.py
========================================
Independent reproducibility & SHA-256 verification of all 5 generated patches:
  - Verifies package `solution/reference.patch` SHA-256 == `task.toml` `patch_checksum`
  - Verifies package patch matches `workspace/patches/<ID>.patch` byte-for-byte
  - Verifies baseline `workspace/click` matches `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
  - Independently creates a detached git worktree and reproduces:
      * NOP (unmodified baseline): feature test fails cleanly (0 syntax errors)
      * ORACLE (patch applied): feature tests + sampled pass_to_pass tests PASS
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

from taskforge.utils.tooling import run_git

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_BASE_SHA = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def evaluate_patch_reproducibility(run_execution: bool = True, tmp_root: Path | None = None) -> dict[str, Any]:
    click_repo = PROJECT_ROOT / "workspace" / "click"
    pkgs_dir = PROJECT_ROOT / "outputs" / "packages"
    ws_patches = PROJECT_ROOT / "workspace" / "patches"

    head_sha = run_git(["rev-parse", "HEAD"], cwd=click_repo, check=True).stdout.strip()
    is_clean = run_git(["status", "--porcelain"], cwd=click_repo, check=True).stdout.strip() == ""

    records: list[dict[str, Any]] = []
    all_passed = (head_sha == EXPECTED_BASE_SHA and is_clean)

    work_base = tmp_root or (PROJECT_ROOT / "workspace")
    for pkg in sorted(pkgs_dir.iterdir()):
        if not pkg.is_dir():
            continue
        tid = pkg.name
        toml_data = tomllib.loads((pkg / "task.toml").read_text(encoding="utf-8"))
        recorded_sha = toml_data["metadata"]["patch_checksum"]
        pkg_patch = pkg / "solution" / "reference.patch"
        ws_patch = ws_patches / f"{tid}.patch"

        actual_sha = hashlib.sha256(pkg_patch.read_bytes()).hexdigest()
        ws_sha = hashlib.sha256(ws_patch.read_bytes()).hexdigest() if ws_patch.is_file() else ""
        checksum_ok = (actual_sha == recorded_sha == ws_sha)

        feat_files = list((pkg / "tests" / "feature_tests").glob("*.py"))
        assert len(feat_files) == 1
        feat_test = feat_files[0]
        p2p_list = json.loads((pkg / "tests" / "pass_to_pass.json").read_text(encoding="utf-8"))

        nop_ok = None
        oracle_ok = None
        p2p_ok = None
        err = ""

        if run_execution:
            # Verify NOP on unmodified repo
            env_base = os.environ.copy()
            env_base["PYTHONPATH"] = str(click_repo / "src")
            nop_proc = subprocess.run(
                [sys.executable, "-m", "pytest", str(feat_test), "-q", "--tb=short", "--no-header"],
                cwd=str(click_repo),
                env=env_base,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            nop_out = (nop_proc.stdout or "") + (nop_proc.stderr or "")
            nop_ok = (nop_proc.returncode != 0) and ("SyntaxError" not in nop_out)

            # Verify ORACLE in clean detached worktree
            wt = work_base / f"_repro_wt_{tid}"
            if wt.exists():
                shutil.rmtree(wt, ignore_errors=True)
                run_git(["worktree", "prune"], cwd=click_repo)
            run_git(["worktree", "add", "--detach", str(wt), EXPECTED_BASE_SHA], cwd=click_repo, check=True)
            try:
                apply_res = run_git(["apply", str(pkg_patch)], cwd=wt)
                if apply_res.returncode != 0:
                    oracle_ok = False
                    p2p_ok = False
                    err = apply_res.stderr
                else:
                    env_wt = os.environ.copy()
                    env_wt["PYTHONPATH"] = str(wt / "src")
                    ora_proc = subprocess.run(
                        [sys.executable, "-m", "pytest", str(feat_test), "-q", "--tb=short", "--no-header"],
                        cwd=str(wt),
                        env=env_wt,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                    )
                    oracle_ok = ora_proc.returncode == 0
                    # Run first 5 pass_to_pass regression targets cleanly in patched worktree
                    p2p_proc = subprocess.run(
                        [sys.executable, "-m", "pytest", "-q", "--tb=short", "--no-header", *p2p_list[:5]],
                        cwd=str(wt),
                        env=env_wt,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                    )
                    p2p_ok = p2p_proc.returncode == 0
            finally:
                run_git(["worktree", "remove", "--force", str(wt)], cwd=click_repo)
                if wt.exists():
                    shutil.rmtree(wt, ignore_errors=True)
                run_git(["worktree", "prune"], cwd=click_repo)

        item_ok = checksum_ok and (True if not run_execution else bool(nop_ok and oracle_ok and p2p_ok))
        if not item_ok:
            all_passed = False

        records.append({
            "task_id": tid,
            "patch_sha256": actual_sha,
            "checksum_matches_toml_and_workspace": checksum_ok,
            "nop_failed_cleanly": nop_ok,
            "oracle_feature_passed": oracle_ok,
            "pass_to_pass_sample_passed": p2p_ok,
            "error": err,
            "passed": item_ok,
        })

    return {
        "component": "PatchReproducibility_and_NopOracle",
        "base_commit_expected": EXPECTED_BASE_SHA,
        "base_commit_actual": head_sha,
        "baseline_clean": is_clean,
        "all_passed": all_passed,
        "tasks": records,
    }


def test_all_five_patches_reproducible_from_clean_worktrees(tmp_path: Path):
    res = evaluate_patch_reproducibility(run_execution=True, tmp_root=tmp_path)
    assert res["base_commit_actual"] == EXPECTED_BASE_SHA
    assert res["baseline_clean"] is True
    assert res["all_passed"] is True, f"Reproducibility failed: {res}"
    assert len(res["tasks"]) == 5
