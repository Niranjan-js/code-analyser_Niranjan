"""
validation/test_redteam_and_cross_repo.py
=========================================
Advanced Security Red-Team Testing & Cross-Repository Generalization Testing
for NIRAN TASKFORGE AI across the three designated Innodata repositories:
  1. Click   (https://github.com/pallets/click)        — Python, live clone & pipeline
  2. Zod     (https://github.com/colinhacks/zod)       — TypeScript, static IR & code security
  3. JsonCpp (https://github.com/open-source-parsers/jsoncpp) — C++, static IR & code security

All checks verify real behavior on independent inputs, adversarial red-team
payloads, safe negative controls (zero false positives), and honest adapter
boundaries when optional language/container runtimes are absent.
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any
from unittest import mock

from fastapi.testclient import TestClient

from taskforge.repository_intelligence.repo_adapters import get_repository_adapter
from taskforge.web.security_engine import (
    analyze_uploaded_source,
    build_attack_tree,
    build_threat_model,
)
from taskforge.web.server import create_app

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _make_zip_bytes(entries: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


def _create_isolated_client(tmp_path: Path, copy_click_ir: bool = False) -> tuple[TestClient, Path, Path]:
    ws = tmp_path / "ws"
    out = tmp_path / "out"
    ws.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    if copy_click_ir:
        (out / "architecture").mkdir(exist_ok=True)
        real_ir = PROJECT_ROOT / "outputs" / "architecture" / "architecture_ir.json"
        if real_ir.is_file():
            (out / "architecture" / "architecture_ir.json").write_bytes(real_ir.read_bytes())
    app = create_app(project_root=PROJECT_ROOT, workspace=ws, output_dir=out)
    return TestClient(app), ws, out


# --------------------------------------------------------------------------- #
# Part 1: Advanced Security Red-Team Tests                                    #
# --------------------------------------------------------------------------- #

def test_python_redteam_obfuscated_sinks_and_sqli_vs_safe_controls():
    """Verify advanced Python sinks & SQLi triggers while parameterized/safe alternatives stay clean."""
    vuln_code = "\n".join([
        "import marshal, os, sqlite3, tempfile",
        "def run_unsafe(conn, uid, src, mod_name, cmd):",
        "    tmp = tempfile.mktemp()",
        "    data = marshal.loads(b'raw')",
        "    pipe = os.popen(cmd)",
        "    code_obj = compile(src, '<user>', 'exec')",
        "    dyn = __import__(mod_name)",
        "    fn = getattr(__builtins__, 'eval')",
        "    cur1 = conn.execute(f'SELECT * FROM users WHERE id = {uid}')",
        "    cur2 = conn.executemany('DELETE FROM logs WHERE actor = ' + uid, [])",
        "    cur3 = conn.execute('SELECT * FROM items WHERE k = {}'.format(uid))",
        "    cur4 = conn.execute('SELECT * FROM items WHERE k = %s' % uid)",
        "    return tmp, data, pipe, code_obj, dyn, fn, cur1, cur2, cur3, cur4",
    ])
    res_vuln = analyze_uploaded_source("redteam_vuln.py", vuln_code.encode("utf-8"))
    titles = [f["title"] for f in res_vuln["code_findings"]]

    expected_fragments = [
        "tempfile.mktemp",
        "marshal.loads",
        "os.popen",
        "compile",
        "__import__",
        "getattr",
        "conn.execute",
        "conn.executemany",
    ]
    for frag in expected_fragments:
        assert any(frag in t for t in titles), f"Missing red-team detection for {frag!r}; got {titles}"

    # Verify SQLi findings carry Tampering STRIDE classification and HIGH severity
    sqli_findings = [f for f in res_vuln["code_findings"] if "SQL injection" in f["title"]]
    assert len(sqli_findings) == 4
    assert all(f["stride"] == "T" and f["severity"] == "HIGH" for f in sqli_findings)

    # Safe negative controls: parameterized SQL, re.compile, constant __import__, ordinary getattr
    safe_code = "\n".join([
        "import math, re, sqlite3, tempfile",
        "def run_safe(conn, uid, obj):",
        "    fd, path = tempfile.mkstemp()",
        "    rx = re.compile(r'^\\d+$')",
        "    mod = __import__('math')",
        "    val = getattr(obj, 'eval', None)",
        "    static_code = compile('x = 1', '<const>', 'exec')",
        "    cur = conn.execute('SELECT id, name FROM users WHERE id = ?', (uid,))",
        "    cur2 = conn.executemany('INSERT INTO audit(name) VALUES (?)', [('ok',)])",
        "    return fd, path, rx, mod, val, static_code, cur, cur2",
    ])
    res_safe = analyze_uploaded_source("redteam_safe.py", safe_code.encode("utf-8"))
    assert res_safe["code_findings"] == [], f"Unexpected false positives on safe code: {res_safe['code_findings']}"


def test_web_redteam_corrupt_zip_zipbomb_xss_and_job_conflict(tmp_path: Path):
    """Test malformed archives, uncompressed zip bombs (>25 MB), XSS escaping in HTML/PDF export, and 409 lock."""
    client, _ws, out = _create_isolated_client(tmp_path)

    # 1. Corrupt ZIP upload -> HTTP 400 (not 500)
    r_up = client.post("/api/upload/file", files={"file": ("corrupt.zip", b"not-a-valid-zip-payload", "application/zip")})
    assert r_up.status_code == 200
    saved_corrupt = r_up.json()["saved_as"]
    r_corrupt = client.post(f"/api/upload/analyze/{saved_corrupt}")
    assert r_corrupt.status_code == 400

    # 2. Highly compressible ZIP bomb (>25 MB uncompressed inside tiny upload) -> HTTP 400
    huge_text = "x = 1\n" * (5 * 1024 * 1024)  # ~30 MB uncompressed, compresses to ~100 KB
    bomb_bytes = _make_zip_bytes({"bomb.py": huge_text})
    assert len(bomb_bytes) < 5 * 1024 * 1024
    r_up_bomb = client.post("/api/upload/file", files={"file": ("bomb.zip", bomb_bytes, "application/zip")})
    assert r_up_bomb.status_code == 200
    r_bomb = client.post(f"/api/upload/analyze/{r_up_bomb.json()['saved_as']}")
    assert r_bomb.status_code == 400
    assert "25 MB" in r_bomb.text

    # 3. Stored/reflected XSS payloads inside IR + generated tasks must be HTML-escaped in /api/export/pdf-html
    (out / "architecture").mkdir(parents=True, exist_ok=True)
    xss_ir = {
        "repo_name": "xss-probe",
        "nodes": [
            {
                "id": "auth_<script>alert(1)</script>",
                "loc": 1200,
                "cyclomatic_complexity": 120,
                "extension_point": True,
                "has_tests": False,
                "public_api": [],
            }
        ],
        "edges": [],
        "cycles": [],
        "extension_points": ["auth_<script>alert(1)</script>"],
    }
    (out / "architecture" / "architecture_ir.json").write_text(json.dumps(xss_ir), encoding="utf-8")
    (out / "architecture" / "generated_tasks.json").write_text(
        json.dumps([
            {
                "task_id": "XSS-001",
                "title": '<img src=x onerror="alert(2)">',
                "category": "feature",
                "difficulty": "high",
                "target_module": "pkg.<svg/onload=alert(3)>",
            }
        ]),
        encoding="utf-8",
    )
    r_pdf = client.get("/api/export/pdf-html")
    assert r_pdf.status_code == 200
    html_body = r_pdf.text
    assert "<script>alert(1)</script>" not in html_body
    assert '<img src=x onerror="alert(2)">' not in html_body
    assert "<svg/onload=alert(3)>" not in html_body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_body

    # 4. Concurrent pipeline trigger while job is running -> 409 Conflict
    real_popen = subprocess.Popen

    def _sleep_popen(_cmd, **kwargs):
        return real_popen([sys.executable, "-c", "import time; time.sleep(5)"], **kwargs)

    with mock.patch("taskforge.web.server.subprocess.Popen", _sleep_popen):
        r_job1 = client.post("/api/jobs/run", json={"action": "validate"})
        assert r_job1.status_code == 202
        job_id = r_job1.json()["job_id"]
        try:
            r_job2 = client.post("/api/jobs/run", json={"action": "validate"})
            assert r_job2.status_code == 409
        finally:
            client.post(f"/api/jobs/{job_id}/cancel")


# --------------------------------------------------------------------------- #
# Part 2: Cross-Repository Generalization (Click, Zod, JsonCpp)               #
# --------------------------------------------------------------------------- #

def test_cross_repo_click_real_workspace_and_ir():
    """Verify real pallets/click repository workspace sources and IR security analysis."""
    adapter = get_repository_adapter("click")
    assert adapter.metadata.supported is True
    assert "pallets/click" in adapter.metadata.url

    click_src = PROJECT_ROOT / "workspace" / "click" / "src" / "click"
    assert (click_src / "core.py").is_file(), "Click baseline clone must exist under workspace/click"

    # Analyze real Click production modules packaged into a ZIP
    zip_bytes = _make_zip_bytes({
        f"click/{name}": (click_src / name).read_bytes()
        for name in ("core.py", "parser.py", "types.py")
    })
    res = analyze_uploaded_source("click_subset.zip", zip_bytes)
    node_ids = {n["id"] for n in res["nodes"]}
    assert {"click.core", "click.parser", "click.types"} <= node_ids
    assert all(n["language"] == "python" for n in res["nodes"])
    assert res["threat_model"]["risk_score"] > 0
    assert res["attack_tree"]["node_count"] >= 1

    # Also verify full saved Click architecture_ir.json produces grounded non-empty model
    full_ir = json.loads((PROJECT_ROOT / "outputs" / "architecture" / "architecture_ir.json").read_text(encoding="utf-8"))
    tm = build_threat_model(full_ir)
    at = build_attack_tree(full_ir)
    assert tm["components_count"] == len(full_ir["nodes"])
    assert at["leaf_count"] > 0


def test_cross_repo_zod_typescript_generalization(tmp_path: Path):
    """Verify colinhacks/zod adapter contract, TS architecture IR isolation, and TS static/security scanner."""
    adapter = get_repository_adapter("zod")
    assert adapter.metadata.supported is True
    assert "colinhacks/zod" in adapter.metadata.url
    assert adapter.metadata.language == "typescript"
    assert adapter.metadata.test_framework == "vitest"
    assert adapter.metadata.default_tag == "v3.24.2"

    # Cross-repo IR isolation: no Click leakage, cycle + high fan-in detected properly
    zod_ir = {
        "repo_name": "zod",
        "extension_points": ["src/types.ts"],
        "cycles": [["src/types.ts", "src/external.ts"]],
        "nodes": [
            {"id": "src/types.ts", "loc": 3200, "cyclomatic_complexity": 210, "extension_point": True, "public_api": ["ZodType", "ZodString", "ZodObject"]},
            {"id": "src/external.ts", "loc": 140, "cyclomatic_complexity": 12, "public_api": ["ZodString"]},
            {"id": "src/ZodError.ts", "loc": 350, "cyclomatic_complexity": 28, "public_api": ["ZodError"]},
            {"id": "src/helpers/parseUtil.ts", "loc": 220, "cyclomatic_complexity": 20, "public_api": ["ParseStatus"]},
        ],
        "edges": [
            {"source": "src/external.ts", "target": "src/types.ts"},
            {"source": "src/types.ts", "target": "src/external.ts"},
            {"source": "src/ZodError.ts", "target": "src/types.ts"},
            {"source": "src/helpers/parseUtil.ts", "target": "src/types.ts"},
            {"source": "src/a.ts", "target": "src/types.ts"},
            {"source": "src/b.ts", "target": "src/types.ts"},
        ],
    }
    tm = build_threat_model(zod_ir)
    at = build_attack_tree(zod_ir)
    serialized = json.dumps({"tm": tm, "at": at})
    assert "click." not in serialized
    assert at["tree"]["name"] == "Compromise zod"
    comp_map = {c["name"]: c for c in tm["components"]}
    assert comp_map["src/types.ts"]["in_cycle"] is True
    assert comp_map["src/types.ts"]["inbound_edges"] == 5

    # TypeScript vulnerable vs safe Zod-style code
    vuln_ts = "\n".join([
        'import { execSync } from "child_process";',
        'const API_SECRET: string = "sk-zod-real-secret-9988";',
        "export function unsafeParse(expr: string, el: HTMLElement, cmd: string) {",
        "  el.innerHTML = expr;",
        "  const fn = new Function('x', expr);",
        "  eval(expr);",
        "  return execSync(cmd) + String(fn(1));",
        "}",
    ])
    safe_zod_ts = "\n".join([
        'import { ZodError } from "./ZodError";',
        "// const API_SECRET = 'commented-out-not-real-1234';",
        'const DOCS_URL = "https://zod.dev/?id=strings";',
        "const apiKey = process.env.API_KEY;",
        "export class ZodStringMatcher {",
        "  parse(input: string, pattern: RegExp): string | null {",
        "    const match = pattern.exec(input);",
        "    return match ? match[0] : null;",
        "  }",
        "}",
    ])
    ts_vuln_res = analyze_uploaded_source("zod_unsafe.ts", vuln_ts.encode("utf-8"))
    ts_vuln_titles = [f["title"] for f in ts_vuln_res["code_findings"]]
    for expected in ("API_SECRET", "DOM XSS sink", "new Function()", "eval()", "child_process"):
        assert any(expected in t for t in ts_vuln_titles), f"Missed TS finding {expected!r}: {ts_vuln_titles}"

    ts_safe_res = analyze_uploaded_source("zod_safe.ts", safe_zod_ts.encode("utf-8"))
    assert ts_safe_res["nodes"][0]["language"] == "typescript"
    assert "ZodStringMatcher" in ts_safe_res["nodes"][0]["classes"]
    # Critically verifies RegExp.exec() and URLs containing '//' produce zero false positives
    assert ts_safe_res["code_findings"] == [], f"False positives on safe Zod TS: {ts_safe_res['code_findings']}"

    # Multi-file TypeScript ZIP resolves relative imports via manual endpoint + upload analyzer
    zod_zip = _make_zip_bytes({
        "src/types.ts": "export class ZodType { _parse(v: unknown) { return v; } }\n",
        "src/helpers/parseUtil.ts": 'import { ZodType } from "../types";\nexport const makeStatus = () => ({ status: "valid" });\n',
    })
    zip_res = analyze_uploaded_source("zod_src.zip", zod_zip)
    assert {"source": "src.helpers.parseUtil", "target": "src.types"} in zip_res["edges"]

    client, _, _ = _create_isolated_client(tmp_path)
    r_man = client.post("/api/analyze/manual", json={"filename": "types.ts", "code": safe_zod_ts})
    assert r_man.status_code == 200
    assert r_man.json()["code_findings"] == []

    # Live clone Vitest execution verification (targeted test file for fast deterministic verification)
    live_zod = PROJECT_ROOT / "workspace_demos" / "zod" / "zod"
    if (live_zod / "node_modules" / "vitest").is_dir():
        ok, vit_summary = adapter.run_test_suite(live_zod, test_targets=["src/__tests__/primitive.test.ts"])
        assert ok is True, f"Live Zod Vitest failed: {vit_summary}"
        assert vit_summary["framework"] == "vitest"
        assert vit_summary["passed"] >= 70 and vit_summary["failed"] == 0


def test_cross_repo_jsoncpp_cpp_generalization(tmp_path: Path):
    """Verify open-source-parsers/jsoncpp adapter contract, C++ IR isolation, and C/C++ scanner."""
    adapter = get_repository_adapter("jsoncpp")
    assert adapter.metadata.supported is True
    assert "open-source-parsers/jsoncpp" in adapter.metadata.url
    assert adapter.metadata.language == "cpp"
    assert adapter.metadata.test_framework == "ctest"
    assert adapter.metadata.default_tag == "1.9.6"

    jsoncpp_ir = {
        "repo_name": "jsoncpp",
        "extension_points": ["src/lib_json/json_reader.cpp"],
        "cycles": [],
        "nodes": [
            {"id": "src/lib_json/json_reader.cpp", "loc": 2100, "cyclomatic_complexity": 165, "extension_point": True, "public_api": ["CharReader", "Reader"]},
            {"id": "src/lib_json/json_value.cpp", "loc": 1600, "cyclomatic_complexity": 110, "public_api": ["Value"]},
            {"id": "src/lib_json/json_writer.cpp", "loc": 950, "cyclomatic_complexity": 75, "public_api": ["StreamWriter"]},
        ],
        "edges": [
            {"source": "src/lib_json/json_reader.cpp", "target": "src/lib_json/json_value.cpp"},
            {"source": "src/lib_json/json_writer.cpp", "target": "src/lib_json/json_value.cpp"},
        ],
    }
    tm = build_threat_model(jsoncpp_ir)
    at = build_attack_tree(jsoncpp_ir)
    serialized = json.dumps({"tm": tm, "at": at})
    assert "click." not in serialized
    assert "zod" not in serialized.lower()
    assert at["tree"]["name"] == "Compromise jsoncpp"

    vuln_cpp = "\n".join([
        '#include <cstdio>',
        '#include <cstring>',
        '#include <cstdlib>',
        'static const char* ADMIN_TOKEN = "jsoncpp-hardcoded-token-5544";',
        "void parseUnsafe(const char* src, char* dst) {",
        "  char buf[64];",
        "  gets(buf);",
        "  strcpy(dst, src);",
        '  sprintf(buf, "%s", src);',
        "  system(src);",
        "}",
    ])
    safe_cpp = "\n".join([
        '#include "json/value.h"',
        '#include <cstdio>',
        '#include <cstdlib>',
        '/* strcpy(buf, src); system("rm -rf"); const char* API_KEY = "commented-secret"; */',
        'static const char* SPEC_URL = "http://jsoncpp.org";',
        "class SafeJsonReader {",
        "public:",
        "  void formatSafe(const char* val) {",
        "    const char* key = std::getenv(\"JSONCPP_KEY\");",
        "    char out[128];",
        '    if (key && val) { snprintf(out, sizeof(out), "%s", val); }',
        "  }",
        "};",
    ])
    cpp_vuln_res = analyze_uploaded_source("json_bad.cpp", vuln_cpp.encode("utf-8"))
    cpp_vuln_titles = [f["title"] for f in cpp_vuln_res["code_findings"]]
    for expected in ("ADMIN_TOKEN", "gets(", "strcpy(", "sprintf(", "system("):
        assert any(expected in t for t in cpp_vuln_titles), f"Missed C++ finding {expected!r}: {cpp_vuln_titles}"

    cpp_safe_res = analyze_uploaded_source("json_safe.cpp", safe_cpp.encode("utf-8"))
    assert cpp_safe_res["nodes"][0]["language"] == "cpp"
    assert "SafeJsonReader" in cpp_safe_res["nodes"][0]["classes"]
    assert cpp_safe_res["code_findings"] == [], f"False positives on safe C++: {cpp_safe_res['code_findings']}"

    # Multi-file JsonCpp ZIP extracts #include edge between reader.cpp and include/json/value.h
    cpp_zip = _make_zip_bytes({
        "include/json/value.h": "class Value { public: bool isObject() const; };\n",
        "src/lib_json/json_reader.cpp": '#include "json/value.h"\nbool parseValue(Value& root) { return root.isObject(); }\n',
    })
    cpp_zip_res = analyze_uploaded_source("jsoncpp_subset.zip", cpp_zip)
    assert {"source": "src.lib_json.json_reader", "target": "include.json.value"} in cpp_zip_res["edges"]

    client, _, _ = _create_isolated_client(tmp_path)
    r_man = client.post("/api/analyze/manual", json={"filename": "json_safe.cpp", "code": safe_cpp})
    assert r_man.status_code == 200
    assert r_man.json()["code_findings"] == []

    # Live clone CTest execution verification (targeted fast suite)
    live_cpp = PROJECT_ROOT / "workspace_demos" / "jsoncpp" / "jsoncpp"
    if live_cpp.is_dir():
        ok, ctest_summary = adapter.run_test_suite(live_cpp, test_targets=["jsoncpp_test"])
        assert ok is True, f"Live JsonCpp CTest failed: {ctest_summary}"
        assert ctest_summary["framework"] == "ctest"
        assert ctest_summary["passed"] == 1 and ctest_summary["failed"] == 0


def evaluate_redteam_and_cross_repo(tmp_path: Path) -> dict[str, Any]:
    """Programmatic runner returning structured summary for reporting."""
    results: list[dict[str, Any]] = []
    test_python_redteam_obfuscated_sinks_and_sqli_vs_safe_controls()
    results.append({"suite": "python_redteam_and_sqli", "passed": True})
    test_web_redteam_corrupt_zip_zipbomb_xss_and_job_conflict(tmp_path / "web")
    results.append({"suite": "web_redteam_zip_xss_conflict", "passed": True})
    test_cross_repo_click_real_workspace_and_ir()
    results.append({"suite": "cross_repo_click_real", "passed": True})
    test_cross_repo_zod_typescript_generalization(tmp_path / "zod")
    results.append({"suite": "cross_repo_zod_typescript", "passed": True})
    test_cross_repo_jsoncpp_cpp_generalization(tmp_path / "jsoncpp")
    results.append({"suite": "cross_repo_jsoncpp_cpp", "passed": True})
    return {
        "component": "RedTeam_and_CrossRepo_Generalization",
        "all_passed": all(r["passed"] for r in results),
        "suites": results,
    }
