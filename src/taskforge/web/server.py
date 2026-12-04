"""
web/server.py
=============
Production FastAPI server powering the NIRAN TASKFORGE AI web dashboard.

Provides:
  - Read endpoints over real generated artifacts (`outputs/`, `workspace/`, `config/factory.toml`)
  - Safe path-guarded file inspection for patches, feature tests, and Harbor packages
  - Real background CLI job runner with Server-Sent Events (SSE) log streaming
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import html as html_lib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator, Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from taskforge import __version__
from taskforge.utils.tooling import find_tool
from taskforge.web.security_engine import analyze_uploaded_source, build_attack_tree, build_threat_model

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_SAFE_TAG_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_MERMAID_BLOCK_RE = re.compile(r"```mermaid\s*\n(.*?)```", re.DOTALL)


def _read_json(path: Path) -> Any | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return None


def _read_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


_DOCKER_CHECK_CACHE: tuple[float, bool] | None = None
_DOCKER_CHECK_LOCK = threading.Lock()
_DOCKER_CHECK_TTL_SECONDS = 30.0


def _detect_docker_running(force: bool = False) -> bool:
    global _DOCKER_CHECK_CACHE
    if os.environ.get("VERCEL"):
        return False
    now = time.monotonic()
    with _DOCKER_CHECK_LOCK:
        if (
            not force
            and _DOCKER_CHECK_CACHE is not None
            and (now - _DOCKER_CHECK_CACHE[0]) < _DOCKER_CHECK_TTL_SECONDS
        ):
            return _DOCKER_CHECK_CACHE[1]

    docker = find_tool("docker")
    running = False
    if docker:
        try:
            res = subprocess.run([docker, "info"], capture_output=True, text=True, timeout=1.2)
            running = res.returncode == 0
        except (OSError, subprocess.SubprocessError):
            running = False

    with _DOCKER_CHECK_LOCK:
        _DOCKER_CHECK_CACHE = (time.monotonic(), running)
    return running


def _detect_harbor_installed() -> bool:
    try:
        import harbor  # noqa: F401
        return True
    except ImportError:
        return False


def _extract_mermaid_code(markdown_text: str) -> str:
    match = _MERMAID_BLOCK_RE.search(markdown_text)
    if match:
        return match.group(1).strip()
    return markdown_text.strip()


def _parse_unified_diff(raw_diff: str) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in raw_diff.splitlines():
        if line.startswith("diff --git "):
            if current is not None:
                files.append(current)
            parts = line.split()
            b_path = parts[3][2:] if len(parts) >= 4 and parts[3].startswith("b/") else line
            current = {
                "path": b_path,
                "header": line,
                "additions": 0,
                "deletions": 0,
                "lines": [],
            }
            continue
        if current is None:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            current["additions"] += 1
        elif line.startswith("-") and not line.startswith("---"):
            current["deletions"] += 1
        current["lines"].append(line)
    if current is not None:
        files.append(current)
    return files


class JobTriggerRequest(BaseModel):
    action: str = Field(default="run", description="run | prepare | analyze | validate")
    repo: str = Field(default="click")
    tag: Optional[str] = Field(default=None)
    skip_harbor: bool = Field(default=False)
    skip_mutation: bool = Field(default=False)


class ApiKeyRequest(BaseModel):
    provider: str = Field(..., description="openai | anthropic | gemini | custom")
    api_key: str = Field(..., min_length=1)
    model: Optional[str] = Field(default=None)
    base_url: Optional[str] = Field(default=None)
    label: Optional[str] = Field(default=None)


class AutonomousAnalysisRequest(BaseModel):
    provider: str = Field(default="gemini", description="openai | anthropic | gemini")
    task: str = Field(default="full", description="full | threats | improvements | summary")
    context: Optional[str] = Field(default=None)
    repo: str = Field(default="click", description="click | zod | jsoncpp")


class ManualCodeAnalyzeRequest(BaseModel):
    filename: str = Field(default="manual_input.py", min_length=1, max_length=120)
    code: str = Field(..., min_length=1)


class EvalRunRequest(BaseModel):
    repo: str = Field(default="click", pattern=r"^(click|zod|jsoncpp)$")
    agents: list[str] = Field(default_factory=lambda: ["nop", "oracle"])
    task_ids: Optional[list[str]] = Field(default=None)
    include_regression: bool = Field(default=True)


@dataclass
class PipelineJob:
    job_id: str
    action: str
    command: list[str]
    status: str = "running"          # running | completed | failed | cancelled
    phase: int = 1
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    returncode: int | None = None
    logs: list[str] = field(default_factory=list)
    process: subprocess.Popen[str] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "action": self.action,
            "command": " ".join(self.command),
            "status": self.status,
            "phase": self.phase,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "returncode": self.returncode,
            "line_count": len(self.logs),
            "logs": list(self.logs),
        }


class PipelineJobManager:
    """Thread-safe background CLI executor for taskforge subcommands."""

    def __init__(self, project_root: Path, workspace: Path, output_dir: Path) -> None:
        self.project_root = project_root
        self.workspace = workspace
        self.output_dir = output_dir
        self._lock = threading.Lock()
        self._jobs: dict[str, PipelineJob] = {}
        self._active_job_id: str | None = None

    def active_job(self) -> PipelineJob | None:
        with self._lock:
            if not self._active_job_id:
                return None
            job = self._jobs.get(self._active_job_id)
            if job and job.status == "running":
                return job
            return None

    def get(self, job_id: str) -> PipelineJob | None:
        with self._lock:
            return self._jobs.get(job_id)

    def list_jobs(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                j.to_dict()
                for j in sorted(self._jobs.values(), key=lambda x: x.started_at, reverse=True)
            ]

    def start(self, req: JobTriggerRequest) -> PipelineJob:
        if os.environ.get("VERCEL"):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Live CLI pipeline execution is unavailable on read-only serverless deployments. "
                    "Pre-computed Click, Zod, and JsonCpp artifacts are loaded automatically."
                ),
            )
        action = req.action.strip().lower()
        if action not in {"run", "prepare", "analyze", "validate"}:
            raise HTTPException(status_code=400, detail=f"Unsupported action: {action!r}")

        if req.repo not in {"click", "zod", "jsoncpp"}:
            raise HTTPException(status_code=400, detail=f"Unknown repository: {req.repo!r}")

        if not req.tag:
            from taskforge.repository_intelligence.repo_adapters import get_repository_adapter
            tag_val = get_repository_adapter(req.repo).metadata.default_tag
        else:
            tag_val = req.tag

        if not _SAFE_TAG_RE.match(tag_val):
            raise HTTPException(status_code=400, detail=f"Invalid git tag format: {tag_val!r}")

        default_out = (self.project_root / "outputs").resolve()
        if req.repo in {"zod", "jsoncpp"} and self.output_dir.resolve() == default_out:
            job_ws = (self.project_root / "workspace_demos" / req.repo).resolve()
            job_out = (self.output_dir / "demos" / req.repo).resolve()
            job_ws.mkdir(parents=True, exist_ok=True)
            job_out.mkdir(parents=True, exist_ok=True)
        else:
            job_ws = self.workspace
            job_out = self.output_dir

        py = sys.executable
        cmd: list[str] = [py, "-u", "-m", "taskforge.cli"]
        if action == "run":
            cmd.extend([
                "run",
                "--workspace", str(job_ws),
                "--output", str(job_out),
                "--repo", req.repo,
                "--tag", tag_val,
            ])
            if req.skip_harbor:
                cmd.append("--skip-harbor")
            if req.skip_mutation:
                cmd.append("--skip-mutation")
        elif action == "prepare":
            cmd.extend([
                "prepare",
                "--workspace", str(job_ws),
                "--repo", req.repo,
                "--tag", tag_val,
            ])
        elif action == "analyze":
            cmd.extend([
                "analyze",
                "--workspace", str(job_ws),
                "--output", str(job_out),
                "--repo", req.repo,
            ])
        else:  # validate
            cmd.extend([
                "validate",
                "--packages-dir", str(job_out / "packages"),
                "--output", str(job_out / "validation_reports" / "harbor_runs"),
            ])

        with self._lock:
            if self._active_job_id:
                cur = self._jobs.get(self._active_job_id)
                if cur and cur.status == "running":
                    raise HTTPException(
                        status_code=409,
                        detail=f"Job {cur.job_id} ({cur.action}) is already running.",
                    )

            job_id = uuid.uuid4().hex[:10]
            env = os.environ.copy()
            env["PYTHONUNBUFFERED"] = "1"
            src_dir = self.project_root / "src"
            if src_dir.is_dir():
                prev = env.get("PYTHONPATH", "")
                env["PYTHONPATH"] = f"{src_dir}{os.pathsep}{prev}" if prev else str(src_dir)

            proc = subprocess.Popen(
                cmd,
                cwd=str(self.project_root),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
            job = PipelineJob(
                job_id=job_id,
                action=action,
                command=cmd,
                phase=5 if action == "validate" else 1,
                process=proc,
            )
            self._jobs[job_id] = job
            self._active_job_id = job_id

        thread = threading.Thread(target=self._reader_loop, args=(job,), daemon=True)
        thread.start()
        return job

    def cancel(self, job_id: str) -> PipelineJob:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                raise HTTPException(status_code=404, detail=f"Job {job_id!r} not found")
            if job.status == "running" and job.process is not None:
                job.process.terminate()
                job.status = "cancelled"
                job.logs.append("[system] Job cancelled by operator.")
            return job

    def _reader_loop(self, job: PipelineJob) -> None:
        proc = job.process
        if proc is None or proc.stdout is None:
            return
        try:
            for raw_line in proc.stdout:
                line = raw_line.rstrip("\r\n")
                with self._lock:
                    job.logs.append(line)
                    if "[Phase 1]" in line:
                        job.phase = 1
                    elif "[Phase 2]" in line:
                        job.phase = 2
                    elif "[Phase 3]" in line:
                        job.phase = 3
                    elif "[Phase 4]" in line:
                        job.phase = 4
                    elif "[Phase 5]" in line:
                        job.phase = 5
                    elif "Pipeline Complete" in line:
                        job.phase = 6
        finally:
            rc = proc.wait()
            with self._lock:
                job.returncode = rc
                job.finished_at = time.time()
                if job.status != "cancelled":
                    job.status = "completed" if rc == 0 else "failed"
                if self._active_job_id == job.job_id:
                    self._active_job_id = None


def create_app(
    project_root: Path | None = None,
    workspace: Path | None = None,
    output_dir: Path | None = None,
) -> FastAPI:
    """Build configured FastAPI application bound to TaskForge directories."""
    root = Path(project_root).resolve() if project_root else Path(__file__).resolve().parents[3]
    ws = Path(workspace).resolve() if workspace else (root / "workspace").resolve()
    out = Path(output_dir).resolve() if output_dir else (root / "outputs").resolve()
    static_dir = (Path(__file__).resolve().parent / "static").resolve()

    app = FastAPI(
        title="NIRAN TASKFORGE AI — Architecture Intelligence API",
        version=__version__,
        description="Backend API for TaskForge Architecture Explorer, Task Factory, Patch Workbench & Harbor Gate",
    )
    job_manager = PipelineJobManager(project_root=root, workspace=ws, output_dir=out)

    @app.middleware("http")
    async def _security_headers_middleware(request: Any, call_next: Any) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        req_path = request.url.path if hasattr(request, "url") else ""
        if req_path == "/" or req_path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    if static_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    if not os.environ.get("PYTEST_CURRENT_TEST") and not os.environ.get("VERCEL"):
        threading.Thread(target=_detect_docker_running, daemon=True).start()

    def _repo_dirs(repo: Optional[str]) -> tuple[Path, Path, str]:
        name = (repo or "click").strip().lower() or "click"
        if name not in {"click", "zod", "jsoncpp"}:
            raise HTTPException(status_code=400, detail=f"Unsupported repository: {repo!r}")
        if name != "click":
            default_out = (root / "outputs").resolve()
            demo_ws = (root / "workspace_demos" / name).resolve()
            demo_out = (out / "demos" / name).resolve()
            if out == default_out and (demo_out.is_dir() or demo_ws.is_dir()):
                return (
                    demo_ws if demo_ws.is_dir() else ws,
                    demo_out if demo_out.is_dir() else out,
                    name,
                )
            iso_demo_out = (out / "demos" / name).resolve()
            if iso_demo_out.is_dir():
                return (ws, iso_demo_out, name)
        return (ws, out, name)

    def _repo_dirs_for_task(task_id: str, repo: Optional[str]) -> tuple[Path, Path, str]:
        if repo:
            return _repo_dirs(repo)
        upper = task_id.upper()
        for prefix, inferred in (("ZOD-", "zod"), ("JSONCPP-", "jsoncpp")):
            if upper.startswith(prefix):
                d_ws, d_out, d_name = _repo_dirs(inferred)
                if (d_out / "packages" / task_id).is_dir() or any(
                    (d_ws / sub).exists() for sub in ("patches", "feature_tests")
                ):
                    return d_ws, d_out, d_name
        return _repo_dirs("click")

    def _repo_banner_label(repo_name: str, intel: dict[str, Any] | None = None) -> str:
        labels = {
            "click": "Python Click",
            "zod": "TypeScript Zod",
            "jsoncpp": "C++ JsonCpp",
        }
        base = labels.get(repo_name, repo_name)
        tag = (intel or {}).get("tag")
        if not tag:
            cfg = _read_toml(root / "config" / "factory.toml")
            tag = (cfg.get("repositories", {}).get(repo_name, {}) or {}).get("default_tag", "")
        return f"{base} {tag}".strip()

    def _find_report(target_out: Path | None = None) -> dict[str, Any] | None:
        base = target_out or out
        return (
            _read_json(base / "validation_reports" / "taskforge_report.json")
            or _read_json(base / "taskforge_report.json")
        )

    def _resolve_package_dir(task_id: str, target_out: Path | None = None) -> Path:
        if not _SAFE_ID_RE.match(task_id):
            raise HTTPException(status_code=400, detail=f"Invalid task_id: {task_id!r}")
        base = target_out or out
        pkg = (base / "packages" / task_id).resolve()
        pkgs_root = (base / "packages").resolve()
        if not pkg.is_relative_to(pkgs_root) or not pkg.is_dir():
            raise HTTPException(status_code=404, detail=f"Harbor package not found: {task_id}")
        return pkg

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        index_html = static_dir / "index.html"
        if not index_html.is_file():
            raise HTTPException(status_code=404, detail="Frontend index.html not found")
        return FileResponse(str(index_html), media_type="text/html")

    @app.get("/health", include_in_schema=False)
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        report = _find_report()
        arch_ir = _read_json(out / "architecture" / "architecture_ir.json")
        return {
            "status": "ok",
            "version": __version__,
            "project_root": str(root),
            "workspace": str(ws),
            "output_dir": str(out),
            "has_report": report is not None,
            "has_architecture": arch_ir is not None,
            "harbor_installed": _detect_harbor_installed(),
            "docker_running": _detect_docker_running(),
            "active_job": job_manager.active_job().to_dict() if job_manager.active_job() else None,
        }

    @app.get("/api/config")
    def get_config() -> dict[str, Any]:
        cfg = _read_toml(root / "config" / "factory.toml")
        return {
            "factory": cfg.get("factory", {}),
            "repositories": cfg.get("repositories", {}),
            "validation": cfg.get("validation", {}),
            "harbor": cfg.get("harbor", {}),
        }

    @app.get("/api/architecture")
    def get_architecture(repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        r_ws, r_out, _ = _repo_dirs(repo)
        arch_dir = r_out / "architecture"
        ir = _read_json(arch_dir / "architecture_ir.json") or _read_json(r_ws / "architecture_ir.json")
        manifest = _read_json(arch_dir / "archify_manifest.json")
        diagnosis = _read_json(arch_dir / "04_architecture_diagnosis.json")
        cycles = _read_json(arch_dir / "05_dependency_cycles.json")
        coupling = _read_json(arch_dir / "06_coupling_complexity.json")

        if ir and isinstance(ir.get("nodes"), list):
            for node in ir["nodes"]:
                seen: set[str] = set()
                deduped: list[str] = []
                for sym in node.get("public_api", []):
                    if sym not in seen:
                        seen.add(sym)
                        deduped.append(sym)
                node["deduplicated_public_api"] = deduped
        if ir and isinstance(ir.get("extension_point_details"), list):
            for ep in ir["extension_point_details"]:
                seen_h: set[str] = set()
                deduped_h: list[str] = []
                for h in ep.get("hook_methods", []):
                    if h not in seen_h:
                        seen_h.add(h)
                        deduped_h.append(h)
                ep["deduplicated_hook_methods"] = deduped_h

        return {
            "architecture_ir": ir,
            "archify_manifest": manifest,
            "diagnosis": diagnosis,
            "cycles": cycles,
            "coupling": coupling,
        }

    @app.get("/api/architecture/mermaid")
    def get_mermaid_diagrams(repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        _, r_out, _ = _repo_dirs(repo)
        arch_dir = r_out / "architecture"
        specs = [
            ("01", "High-Level Architecture", "01_high_level_architecture.md"),
            ("02", "Module Dependency Diagram", "02_module_dependency_diagram.md"),
            ("03", "Data-Flow Diagram", "03_data_flow_diagram.md"),
            ("04", "Architecture Diagnosis Report", "04_architecture_diagnosis.md"),
            ("05", "Dependency Cycles Report", "05_dependency_cycles.md"),
            ("06", "Coupling & Complexity Report", "06_coupling_complexity.md"),
        ]
        docs: dict[str, Any] = {}
        for key, title, filename in specs:
            fp = arch_dir / filename
            if fp.is_file():
                raw_md = fp.read_text(encoding="utf-8", errors="replace")
                docs[key] = {
                    "id": key,
                    "filename": filename,
                    "title": title,
                    "markdown": raw_md,
                    "mermaid": _extract_mermaid_code(raw_md) if key in {"01", "02", "03"} else "",
                }
        return {"documents": docs}

    @app.get("/api/tasks")
    def get_tasks(repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        r_ws, r_out, _ = _repo_dirs(repo)
        report = _find_report(r_out) or {}
        tasks = report.get("tasks") or _read_json(r_out / "generated_tasks" / "tasks.json") or _read_json(r_ws / "generated_tasks.json") or []
        novelty_list = _read_json(r_ws / "novelty_verification.json") or []
        novelty_map = {item["task_id"]: item for item in novelty_list if "task_id" in item}

        patch_val = report.get("patch_validation", {})
        nop_oracle = report.get("local_worktree_nop_oracle") or _read_json(r_ws / "nop_oracle_verification.json") or {}
        mutation = report.get("mutation_testing") or _read_json(r_ws / "mutation_results.json") or {}
        lint = report.get("harbor_schema_lint") or {}
        if not lint:
            raw_lint = _read_json(r_out / "validation_reports" / "harbor_runs" / "harbor_schema_lint.json") or {}
            lint = raw_lint

        enriched: list[dict[str, Any]] = []
        for task in tasks:
            tid = task.get("task_id", "")
            ep_detail = dict(task.get("archify_grounding", {}))
            if isinstance(ep_detail.get("hook_methods"), list):
                ep_detail["deduplicated_hook_methods"] = list(dict.fromkeys(ep_detail["hook_methods"]))
            item = dict(task)
            item["archify_grounding"] = ep_detail
            item["novelty"] = novelty_map.get(tid)
            item["patch_validation"] = patch_val.get(tid)
            item["nop_oracle"] = nop_oracle.get(tid)
            item["mutation"] = mutation.get(tid)
            item["harbor_lint"] = lint.get(tid)
            enriched.append(item)

        return {"tasks": enriched, "count": len(enriched)}

    @app.get("/api/tasks/{task_id}/patch")
    def get_task_patch(task_id: str, repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        if not _SAFE_ID_RE.match(task_id):
            raise HTTPException(status_code=400, detail=f"Invalid task_id: {task_id!r}")
        r_ws, r_out, _ = _repo_dirs_for_task(task_id, repo)
        patch_path = (r_ws / "patches" / f"{task_id}.patch").resolve()
        if not patch_path.is_file():
            # Fallback inside Harbor package solution/reference.patch
            alt = (r_out / "packages" / task_id / "solution" / "reference.patch").resolve()
            if alt.is_file():
                patch_path = alt
            else:
                raise HTTPException(status_code=404, detail=f"Patch file not found for {task_id}")
        raw_diff = patch_path.read_text(encoding="utf-8", errors="replace")
        return {
            "task_id": task_id,
            "path": str(patch_path),
            "size_bytes": patch_path.stat().st_size,
            "raw_diff": raw_diff,
            "files": _parse_unified_diff(raw_diff),
        }

    @app.get("/api/tasks/{task_id}/tests")
    def get_task_tests(task_id: str, repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        if not _SAFE_ID_RE.match(task_id):
            raise HTTPException(status_code=400, detail=f"Invalid task_id: {task_id!r}")
        r_ws, r_out, _ = _repo_dirs_for_task(task_id, repo)
        slug = task_id.lower().replace("-", "_")
        search_roots = [
            r_ws / "feature_tests",
            r_out / "packages" / task_id / "tests" / "feature_tests",
            r_out / "packages" / task_id / "tests",
        ]
        candidate_names = [
            f"test_{slug}_feature.py",
            f"test_{slug}_feature.test.ts",
            f"test_{slug}_feature.ts",
            f"test_{slug}_feature.cpp",
        ]
        feat_path: Path | None = None
        for root_dir in search_roots:
            if not root_dir.is_dir():
                continue
            for name in candidate_names:
                cand = (root_dir / name).resolve()
                if cand.is_file():
                    feat_path = cand
                    break
            if feat_path is not None:
                break
            matched = sorted(p for p in root_dir.glob(f"*{slug}*") if p.is_file())
            if matched:
                feat_path = matched[0].resolve()
                break

        code = feat_path.read_text(encoding="utf-8", errors="replace") if feat_path else ""
        pkg = r_out / "packages" / task_id / "tests"
        f2p = _read_json(pkg / "fail_to_pass.json") or []
        p2p = _read_json(pkg / "pass_to_pass.json") or []
        return {
            "task_id": task_id,
            "feature_test_path": str(feat_path) if feat_path else None,
            "feature_test_name": feat_path.name if feat_path else None,
            "feature_test_code": code,
            "fail_to_pass": f2p,
            "pass_to_pass": p2p,
        }

    @app.get("/api/report")
    def get_report(repo: Optional[str] = Query(default=None)) -> JSONResponse:
        _, r_out, _ = _repo_dirs(repo)
        report = _find_report(r_out)
        if report is None:
            return JSONResponse(status_code=404, content={"detail": "Validation report not yet generated."})
        return JSONResponse(content=report)

    @app.get("/api/report/html")
    def get_report_html(repo: Optional[str] = Query(default=None)) -> HTMLResponse:
        _, r_out, _ = _repo_dirs(repo)
        for candidate in [
            r_out / "validation_reports" / "taskforge_report.html",
            r_out / "taskforge_report.html",
        ]:
            if candidate.is_file():
                return HTMLResponse(candidate.read_text(encoding="utf-8", errors="replace"))
        raise HTTPException(status_code=404, detail="HTML report not generated yet.")

    @app.get("/api/harbor/packages")
    def list_harbor_packages(repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        _, r_out, _ = _repo_dirs(repo)
        pkgs_root = r_out / "packages"
        if not pkgs_root.is_dir():
            return {"packages": []}
        report = _find_report(r_out) or {}
        lint_map = report.get("harbor_schema_lint") or {}
        packages: list[dict[str, Any]] = []
        for p in sorted(pkgs_root.iterdir()):
            if p.is_dir() and _SAFE_ID_RE.match(p.name):
                packages.append({
                    "task_id": p.name,
                    "path": str(p),
                    "harbor_lint": lint_map.get(p.name),
                })
        return {"packages": packages}

    @app.get("/api/harbor/packages/{task_id}/files")
    def list_package_files(task_id: str, repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        _, r_out, _ = _repo_dirs_for_task(task_id, repo)
        pkg = _resolve_package_dir(task_id, r_out)
        entries: list[dict[str, Any]] = []
        for f in sorted(pkg.rglob("*")):
            if f.is_file():
                rel = f.relative_to(pkg).as_posix()
                entries.append({
                    "path": rel,
                    "size_bytes": f.stat().st_size,
                    "ext": f.suffix.lstrip(".") or "txt",
                })
        return {"task_id": task_id, "package_dir": str(pkg), "files": entries}

    @app.get("/api/harbor/packages/{task_id}/file")
    def read_package_file(
        task_id: str,
        path: str = Query(..., min_length=1),
        repo: Optional[str] = Query(default=None),
    ) -> dict[str, Any]:
        _, r_out, _ = _repo_dirs_for_task(task_id, repo)
        pkg = _resolve_package_dir(task_id, r_out)
        rel = Path(path)
        if rel.is_absolute() or ".." in rel.parts:
            raise HTTPException(status_code=400, detail="Unsafe relative file path.")
        target = (pkg / rel).resolve()
        if not target.is_relative_to(pkg) or not target.is_file():
            raise HTTPException(status_code=404, detail=f"File not found inside package: {path}")
        content = target.read_text(encoding="utf-8", errors="replace")
        return {
            "task_id": task_id,
            "path": target.relative_to(pkg).as_posix(),
            "size_bytes": target.stat().st_size,
            "content": content,
        }

    @app.get("/api/dashboard")
    def get_dashboard(repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        r_ws, r_out, r_name = _repo_dirs(repo)
        cfg = get_config()
        arch = get_architecture(repo=r_name)
        tasks_data = get_tasks(repo=r_name)
        report = _find_report(r_out)
        intel = _read_json(r_ws / "intelligence_report.json")
        return {
            "version": __version__,
            "selected_repo": r_name,
            "config": cfg,
            "report": report,
            "intelligence_summary": {
                "repo_name": intel.get("repo_name"),
                "tag": intel.get("tag"),
                "base_commit": intel.get("base_commit"),
                "is_clean": intel.get("is_clean"),
                "test_summary": intel.get("test_summary"),
                "ast_summary": intel.get("ast_summary"),
            } if intel else None,
            "architecture": arch,
            "tasks": tasks_data["tasks"],
            "harbor_installed": _detect_harbor_installed(),
            "docker_running": _detect_docker_running(),
            "active_job": job_manager.active_job().to_dict() if job_manager.active_job() else None,
        }

    @app.post("/api/jobs/run", status_code=202)
    def trigger_job(req: JobTriggerRequest) -> dict[str, Any]:
        job = job_manager.start(req)
        return job.to_dict()

    @app.get("/api/jobs")
    def list_jobs() -> dict[str, Any]:
        return {"jobs": job_manager.list_jobs()}

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        job = job_manager.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id!r} not found")
        return job.to_dict()

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: str) -> dict[str, Any]:
        return job_manager.cancel(job_id).to_dict()

    @app.get("/api/jobs/{job_id}/stream")
    async def stream_job(job_id: str) -> StreamingResponse:
        job = job_manager.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id!r} not found")

        async def _events() -> AsyncIterator[str]:
            sent_idx = 0
            while True:
                snap = job.to_dict()
                lines = snap["logs"]
                if sent_idx < len(lines):
                    new_lines = lines[sent_idx:]
                    sent_idx = len(lines)
                    payload = json.dumps({
                        "job_id": snap["job_id"],
                        "status": snap["status"],
                        "phase": snap["phase"],
                        "returncode": snap["returncode"],
                        "lines": new_lines,
                    })
                    yield f"data: {payload}\n\n"
                if snap["status"] != "running" and sent_idx >= len(lines):
                    done_payload = json.dumps({
                        "job_id": snap["job_id"],
                        "status": snap["status"],
                        "phase": snap["phase"],
                        "returncode": snap["returncode"],
                        "lines": [],
                        "done": True,
                    })
                    yield f"data: {done_payload}\n\n"
                    break
                await asyncio.sleep(0.35)

        return StreamingResponse(_events(), media_type="text/event-stream")

    # ------------------------------------------------------------------ #
    # RUNTIME STORAGE — falls back cleanly to tempdir on read-only FS    #
    # ------------------------------------------------------------------ #
    _runtime_dir = ws
    if os.environ.get("VERCEL"):
        _runtime_dir = (Path(tempfile.gettempdir()) / "taskforge_runtime").resolve()
        _runtime_dir.mkdir(parents=True, exist_ok=True)
    else:
        try:
            (_runtime_dir / "uploads").mkdir(parents=True, exist_ok=True)
        except OSError:
            _runtime_dir = (Path(tempfile.gettempdir()) / "taskforge_runtime").resolve()
            _runtime_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ #
    # KEY STORE — in-memory + persisted to api_keys.json                 #
    # ------------------------------------------------------------------ #
    _keys_file = _runtime_dir / "api_keys.json"
    _keys_lock = threading.Lock()

    def _load_keys() -> dict[str, Any]:
        if _keys_file.is_file():
            try:
                return json.loads(_keys_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def _save_keys(data: dict[str, Any]) -> None:
        _keys_file.parent.mkdir(parents=True, exist_ok=True)
        _keys_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _mask(key: str) -> str:
        if len(key) <= 8:
            return "****"
        return key[:4] + "****" + key[-4:]

    # ------------------------------------------------------------------ #
    # HISTORY STORE                                                        #
    # ------------------------------------------------------------------ #
    _history_file = _runtime_dir / "analysis_history.json"
    _history_lock = threading.Lock()

    def _load_history() -> list[dict[str, Any]]:
        if _history_file.is_file():
            try:
                return json.loads(_history_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return []

    def _append_history(entry: dict[str, Any]) -> None:
        with _history_lock:
            hist = _load_history()
            hist.insert(0, entry)
            hist = hist[:100]  # Keep last 100
            _history_file.parent.mkdir(parents=True, exist_ok=True)
            _history_file.write_text(json.dumps(hist, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------ #
    # UPLOAD DIR                                                           #
    # ------------------------------------------------------------------ #
    _upload_dir = _runtime_dir / "uploads"
    _upload_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ #
    # SECURITY endpoints                                                   #
    # ------------------------------------------------------------------ #

    @app.get("/api/security/threat-model")
    def get_threat_model(repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        """STRIDE threat model derived from architecture IR."""
        r_ws, r_out, r_name = _repo_dirs(repo)
        arch_dir = r_out / "architecture"
        ir = _read_json(arch_dir / "architecture_ir.json") or _read_json(r_ws / "architecture_ir.json")
        if not ir:
            raise HTTPException(status_code=404, detail="Architecture IR not found. Run 'analyze' first.")
        model = build_threat_model(ir)
        _append_history({
            "ts": time.time(),
            "action": "threat-model",
            "summary": f"[{r_name}] {model['total_threats']} threats · risk {model['risk_score']}/100 ({model['risk_level']})",
        })
        return model

    @app.get("/api/security/attack-tree")
    def get_attack_tree(repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        """Hierarchical attack tree rooted at 'Compromise CLI Application'."""
        r_ws, r_out, r_name = _repo_dirs(repo)
        arch_dir = r_out / "architecture"
        ir = _read_json(arch_dir / "architecture_ir.json") or _read_json(r_ws / "architecture_ir.json")
        if not ir:
            raise HTTPException(status_code=404, detail="Architecture IR not found. Run 'analyze' first.")
        tree = build_attack_tree(ir)
        _append_history({
            "ts": time.time(),
            "action": "attack-tree",
            "summary": f"[{r_name}] {tree['node_count']} nodes · depth {tree['max_depth']}",
        })
        return tree

    @app.get("/api/security/improvements")
    def get_improvements(repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        """Improvement recommendations based on architecture + threat analysis."""
        r_ws, r_out, _ = _repo_dirs(repo)
        arch_dir = r_out / "architecture"
        ir = _read_json(arch_dir / "architecture_ir.json") or _read_json(r_ws / "architecture_ir.json")
        if not ir:
            raise HTTPException(status_code=404, detail="Architecture IR not found.")
        model = build_threat_model(ir)
        return {
            "recommendations": model["recommendations"],
            "risk_score": model["risk_score"],
            "risk_level": model["risk_level"],
            "stride_summary": model["stride_summary"],
            "generated_at": model["generated_at"],
        }

    # ------------------------------------------------------------------ #
    # HISTORY endpoints                                                    #
    # ------------------------------------------------------------------ #

    @app.get("/api/history")
    def get_history() -> dict[str, Any]:
        hist = _load_history()
        # Also add pipeline jobs to history
        jobs = job_manager.list_jobs()
        for j in jobs:
            hist.append({
                "ts": j["started_at"],
                "action": f"pipeline:{j['action']}",
                "summary": f"status={j['status']} · rc={j['returncode']}",
                "job_id": j["job_id"],
            })
        hist.sort(key=lambda x: x["ts"], reverse=True)
        return {"history": hist[:100]}

    @app.delete("/api/history")
    def clear_history() -> dict[str, Any]:
        with _history_lock:
            _history_file.write_text("[]", encoding="utf-8")
        return {"cleared": True}

    # ------------------------------------------------------------------ #
    # AGENT EVALUATION HARNESS endpoints                                   #
    # ------------------------------------------------------------------ #

    @app.get("/api/eval/leaderboard")
    def get_eval_leaderboard(repo: Optional[str] = Query(default=None)) -> dict[str, Any]:
        """Return latest isolated-worktree agent evaluation leaderboard."""
        eval_dir = out / "eval_reports"
        candidates: list[Path] = []
        if repo:
            if repo not in {"click", "zod", "jsoncpp"}:
                raise HTTPException(status_code=400, detail=f"Unsupported repository: {repo!r}")
            candidates.append(eval_dir / f"{repo}_leaderboard.json")
        candidates.append(eval_dir / "leaderboard.json")
        for cand in candidates:
            data = _read_json(cand)
            if isinstance(data, dict):
                return {"available": True, "source": str(cand), **data}
        return {"available": False, "leaderboard": [], "runs": [], "tasks_count": 0}

    @app.post("/api/eval/run")
    async def run_agent_eval(req: EvalRunRequest) -> dict[str, Any]:
        """Run isolated agent evaluation (NOP / ORACLE) and persist leaderboard metrics."""
        from taskforge.eval_engine.evaluator import (
            AgentBenchmarkEvaluator,
            BaseCodingAgent,
            NopBaselineAgent,
            OracleReferenceAgent,
        )

        repo_path = (ws / req.repo).resolve()
        if not (repo_path / ".git").exists():
            demo_repo = (root / "workspace_demos" / req.repo / req.repo).resolve()
            if (demo_repo / ".git").exists():
                repo_path = demo_repo
        if not repo_path.is_dir():
            raise HTTPException(status_code=404, detail=f"Repository checkout not found for {req.repo!r}")

        prefix = f"{req.repo.upper()}-"
        pkg_dir = (out / "packages").resolve()
        if not (pkg_dir.is_dir() and any(p.is_dir() and p.name.startswith(prefix) for p in pkg_dir.iterdir())):
            demo_pkg = (out / "demos" / req.repo / "packages").resolve()
            if demo_pkg.is_dir():
                pkg_dir = demo_pkg
        if not pkg_dir.is_dir():
            raise HTTPException(status_code=404, detail=f"Harbor packages not found for {req.repo!r}")

        selected: list[BaseCodingAgent] = []
        for token in req.agents:
            tok = token.strip().lower()
            if tok == "nop":
                selected.append(NopBaselineAgent())
            elif tok == "oracle":
                selected.append(OracleReferenceAgent())
            else:
                raise HTTPException(status_code=400, detail=f"Unsupported agent token for API run: {token!r}")
        if not selected:
            raise HTTPException(status_code=400, detail="At least one agent must be specified.")

        eval_out = (out / "eval_reports").resolve()
        evaluator = AgentBenchmarkEvaluator(
            repo_path=repo_path,
            packages_dir=pkg_dir,
            workspace=ws,
            output_dir=eval_out,
        )
        summary = await asyncio.to_thread(
            evaluator.evaluate_agents,
            selected,
            req.task_ids,
            req.include_regression,
        )
        (eval_out / f"{req.repo}_leaderboard.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        _append_history({
            "ts": time.time(),
            "action": f"eval:{req.repo}",
            "summary": f"Evaluated {len(selected)} agents over {summary.get('tasks_count', 0)} tasks",
        })
        return {"available": True, "repo": req.repo, **summary}

    # ------------------------------------------------------------------ #
    # PDF EXPORT endpoint (returns browser-printable HTML for PDF)         #
    # ------------------------------------------------------------------ #

    @app.get("/api/export/pdf-html")
    def export_pdf_html(
        view: str = Query(default="full"),
        repo: Optional[str] = Query(default=None),
    ) -> HTMLResponse:
        """Returns a print-optimized HTML page the browser can Save As PDF."""
        r_ws, r_out, r_name = _repo_dirs(repo)
        arch_dir = r_out / "architecture"
        ir = _read_json(arch_dir / "architecture_ir.json") or _read_json(r_ws / "architecture_ir.json")
        intel = _read_json(r_ws / "intelligence_report.json")
        report = _find_report(r_out) or {}
        tasks_data = get_tasks(repo=r_name)
        repo_label = html_lib.escape(_repo_banner_label(r_name, intel))

        threat_model: dict[str, Any] = {}
        if ir:
            threat_model = build_threat_model(ir)

        now = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
        node_count = len((ir or {}).get("nodes", []))
        ep_count = len((ir or {}).get("extension_points", []))
        edge_count = len((ir or {}).get("edges", []))
        risk_score = threat_model.get("risk_score", "N/A")
        risk_num = float(risk_score) if isinstance(risk_score, (int, float)) else 0.0
        risk_level = html_lib.escape(str(threat_model.get("risk_level", "N/A")))
        total_threats = threat_model.get("total_threats", 0)
        recs = threat_model.get("recommendations", [])

        tasks_html = ""
        for t in tasks_data["tasks"][:5]:
            tasks_html += f"""
            <tr>
              <td>{html_lib.escape(str(t.get('task_id','')))}</td>
              <td>{html_lib.escape(str(t.get('title','')))}</td>
              <td>{html_lib.escape(str(t.get('difficulty','')))}</td>
              <td>{html_lib.escape(str(t.get('archify_grounding',{}).get('extension_point','')))}</td>
            </tr>"""

        recs_html = ""
        for r in recs:
            recs_html += f"""
            <tr>
              <td>#{html_lib.escape(str(r['priority']))}</td>
              <td><strong>{html_lib.escape(str(r['title']))}</strong><br/><small>{html_lib.escape(str(r['detail']))}</small></td>
              <td>{html_lib.escape(str(r['category']))}</td>
              <td>{html_lib.escape(str(r['effort']))}</td>
              <td>{html_lib.escape(str(r['impact']))}</td>
            </tr>"""

        threats_html = ""
        for th in threat_model.get("all_threats", [])[:20]:
            s_code = html_lib.escape(str(th['stride']))
            sev_code = html_lib.escape(str(th['severity']))
            threats_html += f"""
            <tr>
              <td><span class="badge badge-{s_code.lower()}">{s_code}</span></td>
              <td>{html_lib.escape(str(th.get('component','')))}</td>
              <td>{html_lib.escape(str(th['title']))}</td>
              <td><span class="sev-{sev_code.lower()}">{sev_code}</span></td>
              <td><small>{html_lib.escape(str(th.get('mitigation','')))}</small></td>
            </tr>"""

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<title>NIRAN TASKFORGE AI — Full Analysis Report</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Commissioner:wght@400;600&family=Crimson+Pro:wght@600;700&family=Source+Code+Pro:wght@400&display=swap');
  :root {{ --crimson:#95002A; --teal:#006A61; }}
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:'Commissioner',sans-serif;font-size:13px;color:#1a1a1a;background:#fff;padding:24px}}
  h1{{font-family:'Crimson Pro',serif;font-size:28px;color:var(--crimson);margin-bottom:4px}}
  h2{{font-family:'Crimson Pro',serif;font-size:20px;color:var(--teal);margin:20px 0 8px}}
  h3{{font-size:14px;font-weight:600;margin:12px 0 6px}}
  .meta{{color:#666;font-size:12px;margin-bottom:20px}}
  .kpi-row{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0}}
  .kpi{{border:1px solid #e5e7eb;border-radius:4px;padding:12px;text-align:center}}
  .kpi .val{{font-size:28px;font-weight:700;color:var(--crimson)}}
  .kpi .lbl{{font-size:11px;color:#666;margin-top:2px}}
  table{{width:100%;border-collapse:collapse;margin:12px 0;font-size:12px}}
  th{{background:var(--crimson);color:#fff;padding:6px 8px;text-align:left;font-weight:600}}
  td{{padding:5px 8px;border-bottom:1px solid #f0f0f0;vertical-align:top}}
  tr:nth-child(even) td{{background:#fafafa}}
  .badge{{display:inline-block;padding:1px 6px;border-radius:3px;font-weight:700;font-size:11px;color:#fff}}
  .badge-s{{background:#95002A}}.badge-t{{background:#B45309}}.badge-r{{background:#7C3AED}}
  .badge-i{{background:#0369A1}}.badge-d{{background:#B91C1C}}.badge-e{{background:#065F46}}
  .sev-critical{{color:#95002A;font-weight:700}}.sev-high{{color:#B45309;font-weight:600}}
  .sev-medium{{color:#7C3AED}}.sev-low{{color:#065F46}}
  .risk-bar{{height:16px;background:#e5e7eb;border-radius:4px;margin:8px 0;overflow:hidden}}
  .risk-fill{{height:100%;background:var(--crimson);border-radius:4px;width:{risk_num}%}}
  .footer{{margin-top:32px;padding-top:12px;border-top:1px solid #e5e7eb;font-size:11px;color:#999}}
  @media print{{body{{padding:0}}.no-print{{display:none}}}}
</style>
</head>
<body>
<h1>NIRAN TASKFORGE AI</h1>
<div class="meta">Architecture Intelligence Edition &nbsp;·&nbsp; Generated {now} &nbsp;·&nbsp; {repo_label} baseline</div>
<div class="no-print" style="margin-bottom:16px;display:flex;gap:10px;flex-wrap:wrap;align-items:center">
  <a href="/" style="background:#fff;color:#95002A;border:1px solid #95002A;padding:7px 16px;border-radius:4px;text-decoration:none;font-size:13px;font-weight:600">← Back to Home</a>
  <button onclick="window.print()" style="background:#95002A;color:#fff;border:none;padding:8px 20px;border-radius:4px;cursor:pointer;font-size:13px;font-weight:600">⬇ Save / Print as PDF</button>
  <button onclick="if(window.opener){{window.close()}}else{{window.location.href='/'}}" style="background:#fff;color:#333;border:1px solid #ccc;padding:7px 14px;border-radius:4px;cursor:pointer;font-size:13px">✕ Close</button>
</div>

<h2>Executive Summary</h2>
<div class="kpi-row">
  <div class="kpi"><div class="val">{node_count}</div><div class="lbl">Modules Analysed</div></div>
  <div class="kpi"><div class="val">{ep_count}</div><div class="lbl">Extension Points</div></div>
  <div class="kpi"><div class="val">{total_threats}</div><div class="lbl">STRIDE Threats</div></div>
  <div class="kpi"><div class="val" style="color:{'#B91C1C' if risk_num > 50 else '#065F46'}">{risk_score}/100</div><div class="lbl">Risk Score ({risk_level})</div></div>
</div>
<div class="risk-bar"><div class="risk-fill"></div></div>

<h2>Architecture Overview</h2>
<table>
  <tr><th>Metric</th><th>Value</th></tr>
  <tr><td>Total Modules</td><td>{node_count}</td></tr>
  <tr><td>Runtime Import Edges</td><td>{edge_count}</td></tr>
  <tr><td>Extension Points</td><td>{ep_count}</td></tr>
  <tr><td>SCC Cycles</td><td>{len((ir or {}).get('cycles',[]))}</td></tr>
</table>

<h2>Generated Coding Tasks</h2>
<table>
  <tr><th>ID</th><th>Title</th><th>Difficulty</th><th>Extension Point</th></tr>
  {tasks_html}
</table>

<h2>STRIDE Threat Catalogue (Top 20)</h2>
<table>
  <tr><th>STRIDE</th><th>Component</th><th>Threat</th><th>Severity</th><th>Mitigation</th></tr>
  {threats_html}
</table>

<h2>Improvement Recommendations</h2>
<table>
  <tr><th>#</th><th>Recommendation</th><th>Category</th><th>Effort</th><th>Impact</th></tr>
  {recs_html}
</table>

<div class="footer">NIRAN TASKFORGE AI · Architecture Intelligence Edition · {now} · Confidential</div>
</body></html>"""
        return HTMLResponse(html)

    # ------------------------------------------------------------------ #
    # FILE UPLOAD endpoints                                                #
    # ------------------------------------------------------------------ #

    @app.post("/api/upload/file")
    async def upload_file(file: UploadFile = File(...)) -> dict[str, Any]:
        """Upload a source file or archive for analysis."""
        allowed_exts = {".py", ".js", ".ts", ".go", ".rs", ".java", ".c", ".cpp",
                        ".h", ".toml", ".json", ".yaml", ".yml", ".txt", ".md",
                        ".patch", ".diff", ".zip", ".tar", ".gz"}
        suffix = Path(file.filename or "upload").suffix.lower()
        if suffix not in allowed_exts:
            raise HTTPException(status_code=400, detail=f"File type {suffix!r} not allowed.")

        max_size = 10 * 1024 * 1024  # 10 MB
        chunks: list[bytes] = []
        total_read = 0
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            total_read += len(chunk)
            if total_read > max_size:
                raise HTTPException(status_code=413, detail="File exceeds 10 MB limit.")
            chunks.append(chunk)
        content = b"".join(chunks)

        file_id = uuid.uuid4().hex[:10]
        raw_base = (file.filename or "upload").replace("\\", "/").split("/")[-1]
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", raw_base)
        safe_name = re.sub(r"\.{2,}", "_", safe_name).lstrip(".") or "upload"
        dest = (_upload_dir / f"{file_id}_{safe_name}").resolve()
        if not dest.is_relative_to(_upload_dir):
            raise HTTPException(status_code=400, detail="Unsafe upload destination.")
        dest.write_bytes(content)

        entry = {
            "file_id": file_id,
            "original_name": file.filename,
            "saved_as": dest.name,
            "size_bytes": len(content),
            "content_type": file.content_type,
            "uploaded_at": time.time(),
            "path": str(dest),
        }
        _append_history({
            "ts": time.time(),
            "action": "upload",
            "summary": f"Uploaded {file.filename} ({len(content):,} bytes)",
            "file_id": file_id,
        })
        return entry

    @app.get("/api/upload/files")
    def list_uploads() -> dict[str, Any]:
        files = []
        for f in sorted(_upload_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if f.is_file():
                files.append({
                    "name": f.name,
                    "size_bytes": f.stat().st_size,
                    "modified_at": f.stat().st_mtime,
                    "path": str(f),
                })
        return {"files": files, "count": len(files), "upload_dir": str(_upload_dir)}

    @app.get("/api/upload/files/{filename}")
    def read_upload(filename: str) -> dict[str, Any]:
        safe = re.sub(r"[^a-zA-Z0-9._-]", "", filename)
        target = (_upload_dir / safe).resolve()
        if not target.is_relative_to(_upload_dir) or not target.is_file():
            raise HTTPException(status_code=404, detail="Upload not found.")
        content = target.read_text(encoding="utf-8", errors="replace")
        return {"filename": safe, "content": content, "size_bytes": target.stat().st_size}

    @app.delete("/api/upload/files/{filename}")
    def delete_upload(filename: str) -> dict[str, Any]:
        safe = re.sub(r"[^a-zA-Z0-9._-]", "", filename)
        target = (_upload_dir / safe).resolve()
        if not target.is_relative_to(_upload_dir) or not target.is_file():
            raise HTTPException(status_code=404, detail="Upload not found.")
        target.unlink()
        return {"deleted": safe}

    @app.post("/api/upload/analyze/{filename}")
    def analyze_upload(filename: str) -> dict[str, Any]:
        """Run real AST + STRIDE + Attack Tree analysis on an uploaded file or .zip."""
        safe = re.sub(r"[^a-zA-Z0-9._-]", "", filename)
        target = (_upload_dir / safe).resolve()
        if not target.is_relative_to(_upload_dir) or not target.is_file():
            raise HTTPException(status_code=404, detail="Upload not found.")
        try:
            result = analyze_uploaded_source(safe, target.read_bytes())
        except zipfile.BadZipFile:
            raise HTTPException(status_code=400, detail="Invalid or corrupted ZIP archive.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        _append_history({
            "ts": time.time(),
            "action": "upload-analyze",
            "summary": (
                f"Analyzed {safe}: {result['modules_analyzed']} module(s), "
                f"{len(result['code_findings'])} code finding(s), "
                f"risk {result['threat_model']['risk_score']}/100"
            ),
        })
        return result

    @app.post("/api/analyze/manual")
    def analyze_manual_input(req: ManualCodeAnalyzeRequest) -> dict[str, Any]:
        """Run instant AST + STRIDE + Attack Tree analysis on pasted manual code input."""
        allowed_text_exts = {
            ".py", ".js", ".ts", ".go", ".rs", ".java", ".c", ".cpp",
            ".h", ".toml", ".json", ".yaml", ".yml", ".txt", ".md",
            ".patch", ".diff",
        }
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", Path(req.filename).name) or "manual_input.py"
        suffix = Path(safe_name).suffix.lower()
        if suffix not in allowed_text_exts:
            raise HTTPException(status_code=400, detail=f"File extension {suffix!r} not allowed for manual input.")
        raw_bytes = req.code.encode("utf-8")
        if len(raw_bytes) > 2 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Manual input exceeds 2 MB limit.")

        result = analyze_uploaded_source(safe_name, raw_bytes)
        _append_history({
            "ts": time.time(),
            "action": "manual-analyze",
            "summary": (
                f"Instant manual {safe_name}: {result['modules_analyzed']} module(s), "
                f"{len(result['code_findings'])} code finding(s), "
                f"risk {result['threat_model']['risk_score']}/100"
            ),
        })
        return result

    # ------------------------------------------------------------------ #
    # API KEY MANAGEMENT                                                   #
    # ------------------------------------------------------------------ #

    @app.get("/api/keys")
    def list_keys() -> dict[str, Any]:
        with _keys_lock:
            data = _load_keys()
        masked = {}
        for provider, info in data.items():
            masked[provider] = {
                **info,
                "api_key": _mask(info.get("api_key", "")),
                "configured": bool(info.get("api_key")),
            }
        return {"providers": masked}

    @app.post("/api/keys", status_code=201)
    def save_api_key(req: ApiKeyRequest) -> dict[str, Any]:
        allowed = {"openai", "anthropic", "gemini", "custom"}
        if req.provider not in allowed:
            raise HTTPException(status_code=400, detail=f"Provider must be one of {allowed}")
        with _keys_lock:
            data = _load_keys()
            data[req.provider] = {
                "provider": req.provider,
                "api_key": req.api_key,
                "model": req.model,
                "base_url": req.base_url,
                "label": req.label,
                "saved_at": time.time(),
            }
            _save_keys(data)
        _append_history({"ts": time.time(), "action": "key-saved", "summary": f"API key saved for {req.provider}"})
        return {"provider": req.provider, "configured": True, "masked_key": _mask(req.api_key)}

    @app.delete("/api/keys/{provider}")
    def delete_api_key(provider: str) -> dict[str, Any]:
        with _keys_lock:
            data = _load_keys()
            if provider not in data:
                raise HTTPException(status_code=404, detail=f"No key found for {provider!r}")
            del data[provider]
            _save_keys(data)
        return {"deleted": provider}

    # ------------------------------------------------------------------ #
    # AUTONOMOUS AI ANALYSIS                                               #
    # ------------------------------------------------------------------ #

    @app.post("/api/autonomous/analyze")
    async def autonomous_analyze(req: AutonomousAnalysisRequest) -> dict[str, Any]:
        """
        Run an AI-assisted deep analysis using the user's configured API key.
        Falls back to deterministic analysis when no key is configured.
        """
        with _keys_lock:
            keys_data = _load_keys()
        key_info = keys_data.get(req.provider, {})
        api_key = key_info.get("api_key", "")

        # Build context from real artifacts
        r_ws, r_out, r_name = _repo_dirs(req.repo)
        arch_dir = r_out / "architecture"
        ir = _read_json(arch_dir / "architecture_ir.json") or _read_json(r_ws / "architecture_ir.json") or {}
        intel = _read_json(r_ws / "intelligence_report.json") or {}
        threat_model = build_threat_model(ir) if ir else {}
        attack_tree_data = build_attack_tree(ir) if ir else {}

        node_count = len(ir.get("nodes", []))
        ep_count = len(ir.get("extension_points", []))
        risk_score = threat_model.get("risk_score", 0)
        recs = threat_model.get("recommendations", [])
        repo_label = _repo_banner_label(r_name, intel)

        context_summary = f"""
Repository: {repo_label}
Architecture: {node_count} modules, {ep_count} extension points, {len(ir.get('edges',[]))} edges
SCC Cycles: {len(ir.get('cycles', []))}
Risk Score: {risk_score}/100 ({threat_model.get('risk_level', 'N/A')})
Total STRIDE Threats: {threat_model.get('total_threats', 0)}
Key threats: {', '.join(t['title'] for t in threat_model.get('all_threats',[])[:5])}
User context: {req.context or 'General security analysis'}
"""

        ai_response: dict[str, Any] = {}

        if api_key:
            try:
                ai_response = await _call_ai_api(
                    provider=req.provider,
                    api_key=api_key,
                    model=key_info.get("model"),
                    base_url=key_info.get("base_url"),
                    task=req.task,
                    context=context_summary,
                )
            except Exception as e:
                err_msg = str(e)
                if api_key:
                    err_msg = err_msg.replace(api_key, "***")
                ai_response = {
                    "error": err_msg,
                    "fallback": True,
                    "message": "AI API call failed; returning deterministic analysis.",
                }
        else:
            ai_response = {
                "fallback": True,
                "message": f"No API key configured for '{req.provider}'. Showing deterministic analysis. Add your key in Settings.",
            }

        result = {
            "provider": req.provider,
            "task": req.task,
            "ai_response": ai_response,
            "deterministic_threat_model": threat_model,
            "deterministic_attack_tree": attack_tree_data,
            "recommendations": recs,
            "generated_at": time.time(),
        }
        _append_history({
            "ts": time.time(),
            "action": f"autonomous:{req.task}",
            "summary": f"Provider={req.provider} · AI={'yes' if api_key else 'no (deterministic)'}",
        })
        return result

    async def _call_ai_api(
        provider: str,
        api_key: str,
        model: str | None,
        base_url: str | None,
        task: str,
        context: str,
    ) -> dict[str, Any]:
        """Call the appropriate AI provider API."""
        prompt = f"""You are a senior software security architect analysing a Python CLI framework (Click 8.5.1).

Task: {task}
Context:
{context}

Provide a structured analysis with:
1. Key security findings (3-5 bullet points)
2. Architecture improvement priorities (numbered list)
3. Risk assessment (1 paragraph)
4. Next actionable steps (3 items)

Be specific, technical, and actionable.
"""
        # Use httpx for async HTTP
        try:
            import httpx
        except ImportError:
            return {"error": "httpx not installed. Run: pip install httpx", "fallback": True}

        from urllib.parse import urlparse

        def _safe_base(raw_url: str | None, default_url: str) -> str:
            candidate = (raw_url or default_url).strip().rstrip("/")
            parsed = urlparse(candidate)
            host = (parsed.hostname or "").lower()
            if parsed.scheme not in {"https", "http"} or not host:
                raise ValueError("Invalid provider base_url scheme or host.")
            if host in {"169.254.169.254", "metadata.google.internal"}:
                raise ValueError("Blocked metadata host in provider base_url.")
            if parsed.scheme == "http" and host not in {"localhost", "127.0.0.1", "::1"}:
                raise ValueError("HTTP provider base_url is only allowed for localhost.")
            return candidate

        if provider == "openai":
            m = model or "gpt-4o-mini"
            url = _safe_base(base_url, "https://api.openai.com") + "/v1/chat/completions"
            payload = {
                "model": m,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 1000,
                "temperature": 0.3,
            }
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(url, json=payload, headers=headers)
                r.raise_for_status()
                data = r.json()
                text = data["choices"][0]["message"]["content"]
                return {"model": m, "text": text, "provider": "openai", "tokens": data.get("usage", {})}

        elif provider == "anthropic":
            m = model or "claude-3-haiku-20240307"
            url = _safe_base(base_url, "https://api.anthropic.com") + "/v1/messages"
            payload = {
                "model": m,
                "max_tokens": 1000,
                "messages": [{"role": "user", "content": prompt}],
            }
            headers = {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            }
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(url, json=payload, headers=headers)
                r.raise_for_status()
                data = r.json()
                text = data["content"][0]["text"]
                return {"model": m, "text": text, "provider": "anthropic"}

        elif provider == "gemini":
            import re as _re
            m = model or "gemini-1.5-flash"
            if not _re.fullmatch(r"[A-Za-z0-9._:-]+", m):
                raise ValueError("Invalid Gemini model name.")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
            headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": 1000, "temperature": 0.3},
            }
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(url, headers=headers, json=payload)
                r.raise_for_status()
                data = r.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return {"model": m, "text": text, "provider": "gemini"}

        elif provider == "custom":
            m = model or "gpt-3.5-turbo"
            url = (base_url or "https://api.openai.com") + "/v1/chat/completions"
            payload = {
                "model": m,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 1000,
            }
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(url, json=payload, headers=headers)
                r.raise_for_status()
                data = r.json()
                text = data["choices"][0]["message"]["content"]
                return {"model": m, "text": text, "provider": "custom"}

        return {"error": f"Unknown provider: {provider}"}

    return app
