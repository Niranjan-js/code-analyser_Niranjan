"""
tests/test_web_api.py
======================
End-to-end API, security, and static UI contract tests for NIRAN TASKFORGE AI web server.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from taskforge.web.server import create_app


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def client() -> TestClient:
    app = create_app(
        project_root=PROJECT_ROOT,
        workspace=PROJECT_ROOT / "workspace",
        output_dir=PROJECT_ROOT / "outputs",
    )
    return TestClient(app)


class TestStaticAndConfigRoutes:
    def test_root_and_static_assets_served(self, client: TestClient):
        r_idx = client.get("/")
        assert r_idx.status_code == 200
        assert "no-store" in r_idx.headers.get("cache-control", "")
        assert "NIRAN TASKFORGE AI" in r_idx.text
        assert "/static/app.js" in r_idx.text
        assert "/static/styles.css" in r_idx.text
        assert "cdn.tailwindcss.com" not in r_idx.text

        r_js = client.get("/static/app.js")
        assert r_js.status_code == 200
        assert "no-store" in r_js.headers.get("cache-control", "")
        assert "navigatePhase" in r_js.text
        assert 'typeof repoName === "string"' in r_js.text

        r_css = client.get("/static/styles.css")
        assert r_css.status_code == 200
        assert ".blueprint-grid" in r_css.text
        assert ".lg\\:grid-cols-12" in r_css.text

    def test_health_and_config(self, client: TestClient):
        h = client.get("/api/health").json()
        assert h["status"] == "ok"
        assert h["has_report"] is True
        assert h["has_architecture"] is True
        assert h["harbor_installed"] is True

        cfg = client.get("/api/config").json()
        assert cfg["repositories"]["click"]["supported"] is True
        assert cfg["repositories"]["zod"]["supported"] is True
        assert cfg["repositories"]["jsoncpp"]["supported"] is True
        assert cfg["repositories"]["zod"]["task_generation_supported"] is True
        assert cfg["repositories"]["jsoncpp"]["task_generation_supported"] is True


class TestArchitectureAndTaskAPIs:
    def test_architecture_ir_and_deduplication(self, client: TestClient):
        res = client.get("/api/architecture")
        assert res.status_code == 200
        data = res.json()

        ir = data["architecture_ir"]
        assert ir["summary"]["total_nodes"] == 17
        assert ir["summary"]["total_edges"] == 59
        assert data["cycles"]["cycle_count"] == 3

        for node in ir["nodes"]:
            dedup = node["deduplicated_public_api"]
            assert len(dedup) == len(set(dedup))

        for ep in ir["extension_point_details"]:
            dedup_h = ep["deduplicated_hook_methods"]
            assert len(dedup_h) == len(set(dedup_h))

    def test_mermaid_documents_returned(self, client: TestClient):
        res = client.get("/api/architecture/mermaid")
        assert res.status_code == 200
        docs = res.json()["documents"]
        assert {"01", "02", "03", "04", "05", "06"}.issubset(docs.keys())
        assert "flowchart" in docs["01"]["mermaid"]

    def test_tasks_patches_and_tests_endpoints(self, client: TestClient):
        tasks_res = client.get("/api/tasks")
        assert tasks_res.status_code == 200
        payload = tasks_res.json()
        assert payload["count"] == 5

        first = payload["tasks"][0]
        assert first["task_id"] == "CLICK-001"
        assert first["novelty"]["is_novel"] is True
        assert first["patch_validation"]["upstream_passed"] == 2350
        assert first["nop_oracle"]["nop_verified"] is True
        assert first["nop_oracle"]["oracle_verified"] is True
        assert first["mutation"]["score"] == 1.0

        patch_res = client.get("/api/tasks/CLICK-001/patch")
        assert patch_res.status_code == 200
        patch_data = patch_res.json()
        assert "diff --git" in patch_data["raw_diff"]
        assert len(patch_data["files"]) >= 2

        test_res = client.get("/api/tasks/CLICK-001/tests")
        assert test_res.status_code == 200
        test_data = test_res.json()
        assert "test_precedence_profile_cli_override_and_ctx_meta" in test_data["feature_test_code"]
        assert len(test_data["fail_to_pass"]) == 4
        assert len(test_data["pass_to_pass"]) == 40


class TestHarborSecurityAndJobs:
    def test_harbor_package_tree_and_traversal_guard(self, client: TestClient):
        pkgs = client.get("/api/harbor/packages").json()["packages"]
        assert len(pkgs) == 5

        files = client.get("/api/harbor/packages/CLICK-001/files").json()["files"]
        paths = {f["path"] for f in files}
        assert {"task.toml", "instruction.md", "solution/solve.sh", "tests/test.sh", "environment/Dockerfile"}.issubset(paths)

        toml_res = client.get("/api/harbor/packages/CLICK-001/file", params={"path": "task.toml"})
        assert toml_res.status_code == 200
        assert 'schema_version = "1.4"' in toml_res.json()["content"]

        bad_path = client.get("/api/harbor/packages/CLICK-001/file", params={"path": "../../config/factory.toml"})
        assert bad_path.status_code == 400

        bad_tid = client.get("/api/tasks/bad..id/patch")
        assert bad_tid.status_code == 400

    def test_report_html_and_json(self, client: TestClient):
        assert client.get("/api/report").status_code == 200
        html = client.get("/api/report/html")
        assert html.status_code == 200
        assert "NIRAN TASKFORGE AI" in html.text

    def test_job_runner_validation_and_404(self, client: TestClient):
        bad_repo = client.post("/api/jobs/run", json={"action": "run", "repo": "unknown_repo", "tag": "1.0.0"})
        assert bad_repo.status_code == 400
        assert "unknown repository" in bad_repo.json()["detail"].lower()

        bad_tag = client.post("/api/jobs/run", json={"action": "run", "repo": "click", "tag": "8.5.1;rm -rf"})
        assert bad_tag.status_code == 400

        assert client.get("/api/jobs/missing_job").status_code == 404
        assert client.get("/api/jobs/missing_job/stream").status_code == 404

    def test_index_html_has_no_duplicate_dom_ids(self, client: TestClient):
        import re
        from collections import Counter

        res = client.get("/")
        assert res.status_code == 200
        ids = re.findall(r'\bid="([^"]+)"', res.text)
        duplicates = {dom_id: cnt for dom_id, cnt in Counter(ids).items() if cnt > 1}
        assert not duplicates, f"Duplicate DOM IDs found in index.html: {duplicates}"
        for required in (
            "view-archify",
            "view-tasks",
            "view-workbench",
            "view-harbor",
            "view-security",
            "settings-modal",
            "history-modal",
            "upload-modal",
            "run-modal",
            "job-drawer",
        ):
            assert required in ids

    def test_app_js_no_inline_string_onclick_injection(self, client: TestClient):
        import re

        res = client.get("/static/app.js")
        assert res.status_code == 200
        # Ensure dynamic string parameters are passed via dataset attributes, not '${escHtml(...)}' inside JS strings.
        assert not re.search(r"""onclick="[^"]*'\$\{escHtml\(""", res.text)

    def test_gemini_uses_header_and_blocks_ssrf_and_scrubs_errors(self, monkeypatch, tmp_path):
        import httpx

        ws = tmp_path / "ws"
        ws.mkdir()
        isolated_client = TestClient(
            create_app(
                project_root=PROJECT_ROOT,
                workspace=ws,
                output_dir=PROJECT_ROOT / "outputs",
            )
        )
        captured: dict = {"calls": 0}

        class _FakeClient:
            def __init__(self, *a, **kw):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, url, **kwargs):
                captured["calls"] += 1
                captured["url"] = url
                captured["headers"] = kwargs.get("headers", {})
                req = httpx.Request("POST", url)
                resp = httpx.Response(401, request=req)
                raise httpx.HTTPStatusError(
                    f"401 Unauthorized for url {url} with secret={secret}",
                    request=req,
                    response=resp,
                )

        monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
        secret = "AIzaTestDummySecretValue987654"

        # 1) Gemini sends x-goog-api-key header (not ?key=) and error text is scrubbed
        assert (
            isolated_client.post("/api/keys", json={"provider": "gemini", "api_key": secret}).status_code
            == 201
        )
        auto = isolated_client.post(
            "/api/autonomous/analyze",
            json={"provider": "gemini", "task": "full", "context": "ctx"},
        )
        assert auto.status_code == 200
        assert captured["calls"] == 1
        assert "?key=" not in captured["url"]
        assert secret not in captured["url"]
        assert captured["headers"].get("x-goog-api-key") == secret
        err_text = auto.json().get("ai_response", {}).get("error", "")
        assert secret not in err_text
        assert "***" in err_text

        # 2) SSRF guard rejects cloud metadata base_url before making any HTTP call
        prev_calls = captured["calls"]
        assert (
            isolated_client.post(
                "/api/keys",
                json={
                    "provider": "openai",
                    "api_key": secret,
                    "base_url": "http://169.254.169.254/latest",
                },
            ).status_code
            == 201
        )
        ssrf = isolated_client.post(
            "/api/autonomous/analyze",
            json={"provider": "openai", "task": "full", "context": "ctx"},
        )
        assert ssrf.status_code == 200
        assert captured["calls"] == prev_calls
        assert "Blocked metadata host" in ssrf.json().get("ai_response", {}).get("error", "")


class TestSecurityHardeningAndEvalAPIs:
    def test_security_headers_and_na_pdf_export_and_eval_leaderboard(self, tmp_path: Path):
        import io
        import stat
        import zipfile
        from taskforge.web.security_engine import analyze_uploaded_source

        ws = tmp_path / "ws"
        out = tmp_path / "out"
        ws.mkdir()
        out.mkdir()
        iso_client = TestClient(
            create_app(project_root=PROJECT_ROOT, workspace=ws, output_dir=out)
        )

        # HTTP security headers on every response
        r_health = iso_client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.headers.get("x-content-type-options") == "nosniff"
        assert r_health.headers.get("x-frame-options") == "DENY"
        assert r_health.headers.get("referrer-policy") == "same-origin"

        # Empty workspace -> risk_score == "N/A" must still render valid 200 HTML
        r_pdf = iso_client.get("/api/export/pdf-html")
        assert r_pdf.status_code == 200
        assert "N/A/100" in r_pdf.text

        # Empty eval leaderboard returns clean JSON contract
        r_eval = iso_client.get("/api/eval/leaderboard")
        assert r_eval.status_code == 200
        assert r_eval.json()["available"] is False
        assert r_eval.json()["leaderboard"] == []

        # Rejection of malicious ZIP symlink entry
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w") as zf:
            zi = zipfile.ZipInfo("evil_link.py")
            zi.create_system = 3
            zi.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(zi, "/etc/passwd")
        with pytest.raises(ValueError, match="Symlink"):
            analyze_uploaded_source("sym.zip", zbuf.getvalue())

        # Rejection of high-compression ZIP bomb
        z_bomb = io.BytesIO()
        with zipfile.ZipFile(z_bomb, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("bomb.py", "a = 1\n" * 60000)  # >300 KB text compressed >100x
        with pytest.raises(ValueError, match="compression ratio"):
            analyze_uploaded_source("bomb.zip", z_bomb.getvalue())

    def test_harbor_runner_handles_docker_timeout(self, monkeypatch, tmp_path: Path):
        import subprocess
        from taskforge.harbor_engine.harbor_runner import HarborRunner

        monkeypatch.setattr("taskforge.harbor_engine.harbor_runner.find_tool", lambda name: "C:/fake/docker.exe" if name == "docker" else None)

        def _timeout(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd=args[0], timeout=5)

        monkeypatch.setattr(subprocess, "run", _timeout)
        runner = HarborRunner(tmp_path / "harbor_out")
        assert runner.docker_running is False


class TestMultiRepoWebAPIs:
    @pytest.mark.parametrize(
        ("repo", "expected_nodes", "first_task", "expected_ext", "pdf_banner"),
        [
            ("zod", 13, "ZOD-001", ".test.ts", "TypeScript Zod v3.24.2"),
            ("jsoncpp", 14, "JSONCPP-001", ".cpp", "C++ JsonCpp 1.9.6"),
        ],
    )
    def test_multirepo_endpoints_and_tests_discovery(
        self,
        client: TestClient,
        repo: str,
        expected_nodes: int,
        first_task: str,
        expected_ext: str,
        pdf_banner: str,
    ):
        dash = client.get("/api/dashboard", params={"repo": repo})
        assert dash.status_code == 200
        d = dash.json()
        assert d["selected_repo"] == repo
        assert d["architecture"]["architecture_ir"]["summary"]["total_nodes"] == expected_nodes
        assert len(d["tasks"]) == 5
        assert d["tasks"][0]["task_id"] == first_task

        mmd = client.get("/api/architecture/mermaid", params={"repo": repo})
        assert mmd.status_code == 200
        assert len(mmd.json()["documents"]) >= 1

        patch = client.get(f"/api/tasks/{first_task}/patch", params={"repo": repo})
        assert patch.status_code == 200
        assert "diff --git" in patch.json()["raw_diff"]

        # Verify both explicit ?repo= and task_id-prefix fallback
        for query in ({"repo": repo}, {}):
            t_res = client.get(f"/api/tasks/{first_task}/tests", params=query)
            assert t_res.status_code == 200
            t_data = t_res.json()
            assert t_data["feature_test_name"].endswith(expected_ext)
            assert len(t_data["feature_test_code"]) > 20

        pkgs = client.get("/api/harbor/packages", params={"repo": repo})
        assert pkgs.status_code == 200
        pkg_ids = [p["task_id"] for p in pkgs.json()["packages"]]
        assert len(pkg_ids) == 5
        assert first_task in pkg_ids

        sec = client.get("/api/security/threat-model", params={"repo": repo})
        assert sec.status_code == 200
        assert sec.json()["total_threats"] > 0

        pdf = client.get("/api/export/pdf-html", params={"repo": repo})
        assert pdf.status_code == 200
        assert pdf_banner in pdf.text

        ev = client.get("/api/eval/leaderboard", params={"repo": repo})
        assert ev.status_code == 200
        assert ev.json()["available"] is True
        assert ev.json()["tasks_count"] == 5

    def test_unsupported_repo_rejected_and_docker_check_cached(self, client: TestClient, monkeypatch):
        import subprocess
        from taskforge.web import server as web_server

        bad = client.get("/api/dashboard", params={"repo": "unknown"})
        assert bad.status_code == 400

        calls = {"n": 0}

        def _fake_run(*args, **kwargs):
            calls["n"] += 1
            raise subprocess.TimeoutExpired(cmd="docker info", timeout=1.2)

        monkeypatch.setattr(web_server, "find_tool", lambda name: "C:/fake/docker.exe" if name == "docker" else None)
        monkeypatch.setattr(web_server.subprocess, "run", _fake_run)
        monkeypatch.setattr(web_server, "_DOCKER_CHECK_CACHE", None)

        assert web_server._detect_docker_running() is False
        assert web_server._detect_docker_running() is False
        assert calls["n"] == 1


class TestVercelServerlessEntrypoint:
    def test_root_main_asgi_app_and_vercel_readonly_mode(self, monkeypatch, tmp_path: Path):
        import importlib
        import sys

        if str(PROJECT_ROOT) not in sys.path:
            sys.path.insert(0, str(PROJECT_ROOT))
        entry = importlib.import_module("main")
        main_client = TestClient(entry.app)

        assert main_client.get("/").status_code == 200
        assert main_client.get("/api/health").json()["status"] == "ok"
        assert main_client.get("/api/dashboard", params={"repo": "zod"}).json()["selected_repo"] == "zod"

        # Verify VERCEL=1 avoids writing to project_root/workspace and safely blocks CLI jobs
        monkeypatch.setenv("VERCEL", "1")
        monkeypatch.setattr("tempfile.gettempdir", lambda: str(tmp_path))
        ro_ws = tmp_path / "ro_ws"
        ro_ws.mkdir()
        vercel_app = create_app(
            project_root=PROJECT_ROOT,
            workspace=ro_ws,
            output_dir=PROJECT_ROOT / "outputs",
        )
        v_client = TestClient(vercel_app)
        h = v_client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["docker_running"] is False

        m = v_client.post(
            "/api/analyze/manual",
            json={"filename": "sample.py", "code": "import os\nos.system('id')\n"},
        )
        assert m.status_code == 200
        assert not (ro_ws / "analysis_history.json").exists()
        assert (tmp_path / "taskforge_runtime" / "analysis_history.json").is_file()

        j = v_client.post("/api/jobs/run", json={"action": "run", "repo": "click"})
        assert j.status_code == 400
        assert "serverless" in j.json()["detail"].lower()
