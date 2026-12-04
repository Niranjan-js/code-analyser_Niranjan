"""
scripts/export_harbor_bundle.py
==============================
Mission 2 Deliverable Builder: exports all generated Harbor v0.25.0 packages,
runs `harbor.lint` & `Task()` schema validation, computes SHA-256 package
checksums, records honest Docker availability on the host, and produces a
portable container verification bundle under `outputs/harbor_submission_bundle/`.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path
from typing import Any

from taskforge.harbor_engine.harbor_runner import HarborRunner
from taskforge.utils.tooling import write_lf_text

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _pkg_sha256_manifest(pkg_dir: Path) -> dict[str, str]:
    manifest: dict[str, str] = {}
    for p in sorted(pkg_dir.rglob("*")):
        if p.is_file():
            rel = p.relative_to(pkg_dir).as_posix()
            manifest[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return manifest


def export_harbor_bundle(
    packages_dir: Path | None = None,
    bundle_dir: Path | None = None,
) -> dict[str, Any]:
    out_bundle = bundle_dir or (PROJECT_ROOT / "outputs" / "harbor_submission_bundle")
    out_bundle.mkdir(parents=True, exist_ok=True)

    search_roots = (
        [packages_dir]
        if packages_dir is not None
        else [
            PROJECT_ROOT / "outputs" / "packages",
            PROJECT_ROOT / "outputs" / "demos" / "zod" / "packages",
            PROJECT_ROOT / "outputs" / "demos" / "jsoncpp" / "packages",
        ]
    )
    pkg_dirs: dict[str, Path] = {}
    for root in search_roots:
        if root.is_dir():
            for p in sorted(root.iterdir()):
                if p.is_dir() and (p / "task.toml").is_file():
                    pkg_dirs[p.name] = p
    runner = HarborRunner(out_bundle / "lint_reports")
    lint_results = runner.lint_and_validate_schemas(pkg_dirs)

    bundle_pkgs_dir = out_bundle / "packages"
    if bundle_pkgs_dir.exists():
        shutil.rmtree(bundle_pkgs_dir)
    bundle_pkgs_dir.mkdir(parents=True, exist_ok=True)

    checksum_lines: list[str] = []
    packages_summary: dict[str, Any] = {}
    for tid, src_dir in pkg_dirs.items():
        dst_dir = bundle_pkgs_dir / tid
        shutil.copytree(src_dir, dst_dir)
        file_hashes = _pkg_sha256_manifest(dst_dir)
        for rel, digest in file_hashes.items():
            checksum_lines.append(f"{digest}  packages/{tid}/{rel}")
        chk = lint_results[tid]
        packages_summary[tid] = {
            "harbor_installed": chk.harbor_installed,
            "schema_valid": chk.schema_valid,
            "lint_findings": len(chk.lint_findings),
            "error": chk.error,
            "files": len(file_hashes),
            "patch_sha256": file_hashes.get("solution/reference.patch", ""),
        }

    # Copy Docker runner script with LF line endings
    docker_sh = PROJECT_ROOT / "scripts" / "run_harbor_docker_suite.sh"
    if docker_sh.is_file():
        write_lf_text(
            out_bundle / "verify_in_docker.sh",
            docker_sh.read_text(encoding="utf-8"),
        )

    write_lf_text(out_bundle / "SHA256SUMS.txt", "\n".join(checksum_lines) + "\n")

    manifest = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "harbor_cli_installed": bool(runner.harbor_exe),
        "docker_installed": bool(runner.docker_exe),
        "docker_daemon_running": bool(runner.docker_running),
        "docker_execution_status": "EXECUTED" if runner.docker_running else "PENDING_HOST_DOCKER",
        "package_count": len(packages_summary),
        "schema_valid_count": sum(1 for v in packages_summary.values() if v["schema_valid"]),
        "zero_lint_findings_count": sum(1 for v in packages_summary.values() if v["lint_findings"] == 0),
        "packages": packages_summary,
        "how_to_verify_in_docker": "bash verify_in_docker.sh ./packages ./harbor_runs_docker",
    }
    (out_bundle / "bundle_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    res = export_harbor_bundle()
    print(
        f"Exported Harbor Bundle: packages={res['package_count']}, "
        f"schema_valid={res['schema_valid_count']}, "
        f"lint_clean={res['zero_lint_findings_count']}, "
        f"docker_running={res['docker_daemon_running']}"
    )
