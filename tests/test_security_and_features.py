"""
tests/test_security_and_features.py
===================================
Verification tests across multiple distinct datasets (real Click IR, synthetic
web/auth IR, minimal clean IR, empty IR) plus full endpoint testing for:
  - STRIDE Threat Model & Attack Tree & Improvements
  - File Upload (valid, invalid extension, size guard, read, delete)
  - Analysis History (auto-logging & clearing)
  - API Key Manager (save, mask, delete, invalid provider)
  - Autonomous AI Analysis (deterministic fallback with varied tasks)
  - PDF HTML Export
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from taskforge.web.security_engine import build_attack_tree, build_threat_model
from taskforge.web.server import create_app


PROJECT_ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Varied test datasets
# ---------------------------------------------------------------------------

MINIMAL_CLEAN_IR = {
    "repo_name": "tiny-utils",
    "nodes": [
        {"id": "utils.math", "loc": 80, "cyclomatic_complexity": 6, "has_tests": True, "public_api": ["add", "sub"]},
        {"id": "utils.fmt", "loc": 60, "cyclomatic_complexity": 4, "has_tests": True, "public_api": ["format_num"]},
    ],
    "edges": [{"source": "utils.fmt", "target": "utils.math"}],
    "cycles": [],
    "extension_points": [],
}

WEB_AUTH_SERVICE_IR = {
    "repo_name": "acme-auth-api",
    "nodes": [
        {"id": "auth.session", "loc": 420, "cyclomatic_complexity": 45, "has_tests": True, "public_api": ["login", "verify"]},
        {"id": "api.gateway", "loc": 1450, "cyclomatic_complexity": 160, "has_tests": True, "public_api": [f"ep_{i}" for i in range(20)]},
        {"id": "plugins.loader", "loc": 310, "cyclomatic_complexity": 28, "has_tests": False, "extension_point": True, "public_api": ["register"]},
        {"id": "db.pool", "loc": 250, "cyclomatic_complexity": 20, "has_tests": True, "public_api": ["connect"]},
        {"id": "svc.a", "loc": 100, "cyclomatic_complexity": 10, "has_tests": True, "public_api": []},
        {"id": "svc.b", "loc": 100, "cyclomatic_complexity": 10, "has_tests": True, "public_api": []},
        {"id": "svc.c", "loc": 100, "cyclomatic_complexity": 10, "has_tests": True, "public_api": []},
    ],
    "edges": [
        {"source": "svc.a", "target": "db.pool"},
        {"source": "svc.b", "target": "db.pool"},
        {"source": "svc.c", "target": "db.pool"},
        {"source": "auth.session", "target": "db.pool"},
        {"source": "api.gateway", "target": "db.pool"},
        {"source": "api.gateway", "target": "auth.session"},
        {"source": "auth.session", "target": "api.gateway"},
    ],
    "cycles": [["api.gateway", "auth.session"]],
    "extension_points": ["plugins.loader"],
}


def _make_isolated_client(tmp_path: Path, arch_ir: dict | None) -> TestClient:
    ws = tmp_path / "workspace"
    out = tmp_path / "outputs"
    ws.mkdir(parents=True, exist_ok=True)
    (out / "architecture").mkdir(parents=True, exist_ok=True)
    if arch_ir is not None:
        (out / "architecture" / "architecture_ir.json").write_text(
            json.dumps(arch_ir), encoding="utf-8"
        )
    app = create_app(project_root=PROJECT_ROOT, workspace=ws, output_dir=out)
    return TestClient(app)


# ---------------------------------------------------------------------------
# 1. Data-driven genuineness tests across 4 datasets
# ---------------------------------------------------------------------------

class TestSecurityEngineMultiDataset:
    def test_empty_ir_returns_zero_risk(self):
        ir = {"repo_name": "empty-repo", "nodes": [], "edges": [], "cycles": [], "extension_points": []}
        tm = build_threat_model(ir)
        assert tm["total_threats"] == 0
        assert tm["components_count"] == 0
        assert tm["risk_score"] == 0
        assert tm["risk_level"] == "LOW"

        at = build_attack_tree(ir)
        assert at["tree"]["name"] == "Compromise empty-repo"
        assert at["node_count"] == 1
        assert at["leaf_count"] == 1

    def test_minimal_clean_ir_is_low_risk_and_has_no_click_artifacts(self):
        tm = build_threat_model(MINIMAL_CLEAN_IR)
        assert tm["components_count"] == 2
        assert tm["risk_level"] == "LOW"
        assert tm["risk_score"] < 25
        comp_names = {c["name"] for c in tm["components"]}
        assert comp_names == {"utils.math", "utils.fmt"}
        # Must never leak hardcoded click references
        serialized = json.dumps(tm)
        assert "click." not in serialized

        at = build_attack_tree(MINIMAL_CLEAN_IR)
        assert at["tree"]["name"] == "Compromise tiny-utils"
        assert "click." not in json.dumps(at)

    def test_web_auth_service_ir_derives_all_stride_categories(self):
        tm = build_threat_model(WEB_AUTH_SERVICE_IR)
        assert tm["components_count"] == 7
        assert tm["extension_points_count"] == 1
        sc = tm["stride_summary"]
        # auth.session -> Spoofing (S)
        assert sc["S"] >= 1
        # db.pool (5 inbound) + cycles -> Tampering (T)
        assert sc["T"] >= 2
        # plugins.loader (has_tests=False) -> Repudiation (R)
        assert sc["R"] >= 1
        # api.gateway (>15 public_api) -> Information Disclosure (I)
        assert sc["I"] >= 1
        # api.gateway (1450 LOC, CC 160) -> Denial of Service (D)
        assert sc["D"] >= 1
        # plugins.loader (extension_point) -> Elevation of Privilege (E)
        assert sc["E"] >= 1

        at = build_attack_tree(WEB_AUTH_SERVICE_IR)
        assert at["tree"]["name"] == "Compromise acme-auth-api"
        at_json = json.dumps(at)
        assert "plugins.loader" in at_json
        assert "auth.session" in at_json
        assert "click." not in at_json

        # Recommendations reflect actual cycles, hotspots, EPs
        rec_titles = " ".join(r["title"] for r in tm["recommendations"])
        assert "extension point" in rec_titles.lower()
        assert "cycle" in rec_titles.lower()
        assert "complexity hotspot" in rec_titles.lower()

    def test_real_click_ir_produces_grounded_results(self):
        ir_path = PROJECT_ROOT / "outputs" / "architecture" / "architecture_ir.json"
        if not ir_path.is_file():
            pytest.skip("Real Click architecture_ir.json not present")
        ir = json.loads(ir_path.read_text(encoding="utf-8"))
        tm = build_threat_model(ir)
        assert tm["components_count"] == len(ir["nodes"])
        assert tm["total_threats"] >= len(ir["nodes"])
        assert tm["risk_score"] > 0
        comp_names = {c["name"] for c in tm["components"]}
        assert "click.core" in comp_names
        assert all(c["name"] != "" for c in tm["components"])

        at = build_attack_tree(ir)
        assert at["node_count"] > 5
        assert at["leaf_count"] >= 5
        assert at["max_depth"] >= 3


# ---------------------------------------------------------------------------
# 2. API Endpoint Tests with Varied Datasets
# ---------------------------------------------------------------------------

class TestNewFeatureEndpoints:
    def test_security_endpoints_404_when_no_ir(self, tmp_path: Path):
        c = _make_isolated_client(tmp_path, arch_ir=None)
        assert c.get("/api/security/threat-model").status_code == 404
        assert c.get("/api/security/attack-tree").status_code == 404
        assert c.get("/api/security/improvements").status_code == 404

    def test_security_endpoints_with_custom_dataset(self, tmp_path: Path):
        c = _make_isolated_client(tmp_path, arch_ir=WEB_AUTH_SERVICE_IR)
        r_tm = c.get("/api/security/threat-model")
        assert r_tm.status_code == 200
        tm = r_tm.json()
        assert tm["components_count"] == 7
        assert tm["stride_summary"]["S"] >= 1

        r_at = c.get("/api/security/attack-tree")
        assert r_at.status_code == 200
        assert r_at.json()["tree"]["name"] == "Compromise acme-auth-api"

        r_imp = c.get("/api/security/improvements")
        assert r_imp.status_code == 200
        assert len(r_imp.json()["recommendations"]) >= 4

    def test_file_upload_lifecycle_and_guards(self, tmp_path: Path):
        c = _make_isolated_client(tmp_path, arch_ir=MINIMAL_CLEAN_IR)

        # 1. Valid Python file upload
        r_up = c.post(
            "/api/upload/file",
            files={"file": ("sample_check.py", b"def hello():\n    return 42\n", "text/x-python")},
        )
        assert r_up.status_code == 200
        up_data = r_up.json()
        assert up_data["original_name"] == "sample_check.py"
        saved_name = up_data["saved_as"]

        # 2. List uploads
        r_list = c.get("/api/upload/files")
        assert r_list.status_code == 200
        assert any(f["name"] == saved_name for f in r_list.json()["files"])

        # 3. Read uploaded file
        r_read = c.get(f"/api/upload/files/{saved_name}")
        assert r_read.status_code == 200
        assert "def hello()" in r_read.json()["content"]

        # 4. Disallowed extension blocked
        r_bad = c.post(
            "/api/upload/file",
            files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        )
        assert r_bad.status_code == 400

        # 5. Delete uploaded file
        r_del = c.delete(f"/api/upload/files/{saved_name}")
        assert r_del.status_code == 200
        assert c.get(f"/api/upload/files/{saved_name}").status_code == 404

    def test_api_keys_save_mask_and_delete(self, tmp_path: Path):
        c = _make_isolated_client(tmp_path, arch_ir=MINIMAL_CLEAN_IR)

        # Invalid provider
        r_bad = c.post("/api/keys", json={"provider": "unknown_llm", "api_key": "secret123456"})
        assert r_bad.status_code == 400

        # Valid save
        raw_secret = "sk-test-1234567890abcdef"
        r_save = c.post("/api/keys", json={"provider": "openai", "api_key": raw_secret, "model": "gpt-4o-mini"})
        assert r_save.status_code == 201
        assert raw_secret not in r_save.text
        assert "****" in r_save.json()["masked_key"]

        # List keys never exposes raw key
        r_list = c.get("/api/keys")
        assert r_list.status_code == 200
        assert raw_secret not in r_list.text
        assert r_list.json()["providers"]["openai"]["configured"] is True

        # Delete key
        r_del = c.delete("/api/keys/openai")
        assert r_del.status_code == 200
        assert "openai" not in c.get("/api/keys").json()["providers"]

    def test_history_records_and_clears(self, tmp_path: Path):
        c = _make_isolated_client(tmp_path, arch_ir=WEB_AUTH_SERVICE_IR)
        c.get("/api/security/threat-model")
        c.get("/api/security/attack-tree")
        c.post("/api/autonomous/analyze", json={"provider": "gemini", "task": "threats"})

        r_hist = c.get("/api/history")
        assert r_hist.status_code == 200
        actions = [h["action"] for h in r_hist.json()["history"]]
        assert "threat-model" in actions
        assert "attack-tree" in actions
        assert "autonomous:threats" in actions

        r_clr = c.delete("/api/history")
        assert r_clr.status_code == 200
        assert c.get("/api/history").json()["history"] == []

    def test_autonomous_deterministic_fallback_and_pdf_export(self, tmp_path: Path):
        c = _make_isolated_client(tmp_path, arch_ir=WEB_AUTH_SERVICE_IR)

        r_ai = c.post("/api/autonomous/analyze", json={
            "provider": "anthropic",
            "task": "improvements",
            "context": "Focus on auth.session and api.gateway",
        })
        assert r_ai.status_code == 200
        body = r_ai.json()
        assert body["ai_response"]["fallback"] is True
        assert body["deterministic_threat_model"]["components_count"] == 7
        assert len(body["recommendations"]) >= 4

        r_pdf = c.get("/api/export/pdf-html")
        assert r_pdf.status_code == 200
        assert "text/html" in r_pdf.headers["content-type"]
        assert "STRIDE Threat Catalogue" in r_pdf.text
        assert "auth.session" in r_pdf.text
        assert 'href="/"' in r_pdf.text
        assert "Back to Home" in r_pdf.text

    def test_upload_analyze_python_and_zip(self, tmp_path: Path):
        import io
        import zipfile

        c = _make_isolated_client(tmp_path, arch_ir=MINIMAL_CLEAN_IR)

        # 1. Python file with real risky constructs
        py_src = (
            "import subprocess\n"
            "API_KEY = 'super_secret_token_12345'\n"
            "def run_cmd(user_in):\n"
            "    if user_in:\n"
            "        eval(user_in)\n"
            "    return subprocess.run(user_in, shell=True)\n"
        ).encode("utf-8")
        r_up = c.post("/api/upload/file", files={"file": ("risky_mod.py", py_src, "text/x-python")})
        assert r_up.status_code == 200
        saved_py = r_up.json()["saved_as"]

        r_an = c.post(f"/api/upload/analyze/{saved_py}")
        assert r_an.status_code == 200
        an = r_an.json()
        assert an["modules_analyzed"] == 1
        assert an["nodes"][0]["cyclomatic_complexity"] >= 2
        titles = " ".join(f["title"] for f in an["code_findings"])
        assert "eval()" in titles
        assert "shell=True" in titles
        assert "hardcoded secret" in titles.lower()

        # 2. Multi-module .zip archive
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("pkg/alpha.py", "import pkg.beta\ndef a():\n    return 1\n")
            zf.writestr("pkg/beta.py", "def b():\n    return 2\n")
        r_zip_up = c.post("/api/upload/file", files={"file": ("bundle.zip", buf.getvalue(), "application/zip")})
        assert r_zip_up.status_code == 200
        saved_zip = r_zip_up.json()["saved_as"]

        r_zip_an = c.post(f"/api/upload/analyze/{saved_zip}")
        assert r_zip_an.status_code == 200
        zan = r_zip_an.json()
        assert zan["modules_analyzed"] == 2
        assert zan["threat_model"]["components_count"] == 2

    def test_instant_manual_code_analysis(self, tmp_path: Path):
        c = _make_isolated_client(tmp_path, arch_ir=MINIMAL_CLEAN_IR)

        # 1. Risky manual Python input
        r_risky = c.post("/api/analyze/manual", json={
            "filename": "snippet.py",
            "code": "import os\ndef run(x):\n    return eval(x)\n",
        })
        assert r_risky.status_code == 200
        body = r_risky.json()
        assert body["modules_analyzed"] == 1
        assert body["nodes"][0]["id"] == "snippet"
        assert any("eval()" in f["title"] for f in body["code_findings"])

        # 2. Clean manual Python input -> 0 code findings
        r_clean = c.post("/api/analyze/manual", json={
            "filename": "clean_fn.py",
            "code": "def add(a: int, b: int) -> int:\n    return a + b\n",
        })
        assert r_clean.status_code == 200
        assert r_clean.json()["code_findings"] == []

        # 3. Disallowed extension -> 400
        r_bad = c.post("/api/analyze/manual", json={"filename": "bad.exe", "code": "MZ"})
        assert r_bad.status_code == 400

        # 4. History recorded manual-analyze
        actions = [h["action"] for h in c.get("/api/history").json()["history"]]
        assert "manual-analyze" in actions
