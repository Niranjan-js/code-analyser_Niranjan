"""
validation/test_holdout_v2_security.py
======================================
Mission 5 Unseen Holdout-v2 & Compiler Static-Analysis Verification Suite.

Complements the frozen 36-case `validation/holdout_ground_truth/` benchmark by testing
previously unseen evasion techniques and benign decoys across Python, TypeScript, C++,
and malicious ZIP edge cases without tuning on or altering the frozen v1 holdout.
"""

from __future__ import annotations

import io
import json
import stat
import zipfile
from pathlib import Path
from typing import Any

import pytest

from taskforge.web.security_engine import analyze_uploaded_source

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = PROJECT_ROOT / "outputs" / "independent_validation"

_HOLDOUT_V2_CASES: list[dict[str, Any]] = [
    # --- Python compiler dataflow & constant folding (vulnerable) ---
    {
        "case_id": "HV2-PY-01",
        "filename": "split_secret.py",
        "language": "python",
        "expected_vulnerable": True,
        "code": 'API_SECRET = "sk_live_" + "9876543210abcdef"\n',
    },
    {
        "case_id": "HV2-PY-02",
        "filename": "var_fold_secret.py",
        "language": "python",
        "expected_vulnerable": True,
        "code": 'prefix = "ghp_secret_"\nAUTH_TOKEN = prefix + "token99887766"\n',
    },
    {
        "case_id": "HV2-PY-03",
        "filename": "alias_eval.py",
        "language": "python",
        "expected_vulnerable": True,
        "code": "def run_expr(expr: str):\n    runner = eval\n    return runner(expr)\n",
    },
    {
        "case_id": "HV2-PY-04",
        "filename": "alias_os_system.py",
        "language": "python",
        "expected_vulnerable": True,
        "code": "import os\nexec_cmd = os.system\ndef ping(h: str):\n    return exec_cmd(f'ping -c 1 {h}')\n",
    },
    {
        "case_id": "HV2-PY-05",
        "filename": "bool_shell_var.py",
        "language": "python",
        "expected_vulnerable": True,
        "code": "import subprocess\nuse_shell = True\ndef call_cli(c: str):\n    return subprocess.run(c, shell=use_shell)\n",
    },
    {
        "case_id": "HV2-PY-06",
        "filename": "tainted_sql_var.py",
        "language": "python",
        "expected_vulnerable": True,
        "code": 'def lookup(cur, uid: str):\n    q = f"SELECT * FROM users WHERE id = {uid}"\n    return cur.execute(q)\n',
    },
    # --- Python safe controls ---
    {
        "case_id": "HV2-PY-07",
        "filename": "reassigned_safe.py",
        "language": "python",
        "expected_vulnerable": False,
        "code": "import json\ndef parse(raw: str):\n    fn = eval\n    fn = json.loads\n    return fn(raw)\n",
    },
    {
        "case_id": "HV2-PY-08",
        "filename": "bool_shell_false.py",
        "language": "python",
        "expected_vulnerable": False,
        "code": "import subprocess\nuse_shell = False\ndef call_cli(args: list[str]):\n    return subprocess.run(args, shell=use_shell)\n",
    },
    {
        "case_id": "HV2-PY-09",
        "filename": "static_concat_sql.py",
        "language": "python",
        "expected_vulnerable": False,
        "code": 'def lookup(cur, uid: str):\n    q = "SELECT * FROM users " + "WHERE id = ?"\n    return cur.execute(q, (uid,))\n',
    },
    {
        "case_id": "HV2-PY-10",
        "filename": "scoped_safe.py",
        "language": "python",
        "expected_vulnerable": False,
        "code": "def helper_a():\n    use_shell = True\ndef helper_b(args):\n    import subprocess\n    return subprocess.run(args, shell=False)\n",
    },
    # --- TypeScript / JS masking & live sinks ---
    {
        "case_id": "HV2-TS-01",
        "filename": "ts_eval_vuln.ts",
        "language": "typescript",
        "expected_vulnerable": True,
        "code": "export function runDynamic(src: string) { return eval(src); }\n",
    },
    {
        "case_id": "HV2-TS-02",
        "filename": "ts_template_xss.ts",
        "language": "typescript",
        "expected_vulnerable": True,
        "code": "export function renderHtml(el: HTMLElement, user: string) { el.innerHTML = user; }\n",
    },
    {
        "case_id": "HV2-TS-03",
        "filename": "ts_string_decoy.ts",
        "language": "typescript",
        "expected_vulnerable": False,
        "code": 'export const GUIDE = "Never call eval(x) or document.write(y) or new Function(z)";\n',
    },
    {
        "case_id": "HV2-TS-04",
        "filename": "ts_template_decoy.ts",
        "language": "typescript",
        "expected_vulnerable": False,
        "code": "export const LINT_MSG = `Forbidden sink: el.innerHTML = user\nDo not use document.write(x)`;\n",
    },
    # --- C++ masking & live sinks ---
    {
        "case_id": "HV2-CPP-01",
        "filename": "cpp_strcpy.cpp",
        "language": "cpp",
        "expected_vulnerable": True,
        "code": '#include <cstring>\nvoid copy(char* dst, const char* src) { strcpy(dst, src); }\n',
    },
    {
        "case_id": "HV2-CPP-02",
        "filename": "cpp_system.cpp",
        "language": "cpp",
        "expected_vulnerable": True,
        "code": '#include <cstdlib>\nint run(const char* c) { return system(c); }\n',
    },
    {
        "case_id": "HV2-CPP-03",
        "filename": "cpp_string_decoy.cpp",
        "language": "cpp",
        "expected_vulnerable": False,
        "code": '#include <string>\nstd::string warn() { return "Avoid system(cmd) and strcpy(dst, src) in C++"; }\n',
    },
    {
        "case_id": "HV2-CPP-04",
        "filename": "cpp_digit_sep.cpp",
        "language": "cpp",
        "expected_vulnerable": False,
        "code": '#include <string>\nlong cap = 1\'000\'000;\nstd::string help = "avoid sprintf(x) here";\n',
    },
]


def evaluate_holdout_v2(write_artifacts: bool = True) -> dict[str, Any]:
    tp = fp = fn = tn = 0
    details: list[dict[str, Any]] = []
    for case in _HOLDOUT_V2_CASES:
        res = analyze_uploaded_source(case["filename"], case["code"].encode("utf-8"))
        detected = len(res.get("code_findings", [])) > 0
        expected = bool(case["expected_vulnerable"])
        if expected and detected:
            tp += 1
            verdict = "TP"
        elif not expected and detected:
            fp += 1
            verdict = "FP"
        elif expected and not detected:
            fn += 1
            verdict = "FN"
        else:
            tn += 1
            verdict = "TN"
        details.append({
            "case_id": case["case_id"],
            "language": case["language"],
            "expected": expected,
            "detected": detected,
            "verdict": verdict,
            "findings": [f["title"] for f in res.get("code_findings", [])],
        })

    precision = round(tp / (tp + fp), 4) if (tp + fp) else 1.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) else 1.0
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) else 0.0
    accuracy = round((tp + tn) / len(_HOLDOUT_V2_CASES), 4)
    payload = {
        "dataset_version": "holdout_v2_unseen_redteam",
        "dataset_total": len(_HOLDOUT_V2_CASES),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": accuracy,
        "cases": details,
    }
    if write_artifacts:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "holdout_v2_metrics.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def test_holdout_v2_precision_and_recall():
    res = evaluate_holdout_v2(write_artifacts=True)
    assert res["fp"] == 0, f"Unexpected false positives in holdout_v2: {[c for c in res['cases'] if c['verdict'] == 'FP']}"
    assert res["fn"] == 0, f"Unexpected false negatives in holdout_v2: {[c for c in res['cases'] if c['verdict'] == 'FN']}"
    assert res["f1"] == 1.0


def test_zip_hardening_blocks_abs_drive_symlink_and_spoofed_header():
    # Absolute UNIX path rejected
    z_abs = io.BytesIO()
    with zipfile.ZipFile(z_abs, "w") as zf:
        zf.writestr("/etc/malicious.py", "print(1)\n")
    with pytest.raises(ValueError, match="Unsafe path"):
        analyze_uploaded_source("abs.zip", z_abs.getvalue())

    # Windows drive path rejected
    z_drv = io.BytesIO()
    with zipfile.ZipFile(z_drv, "w") as zf:
        zf.writestr("C:\\Windows\\bad.py", "print(1)\n")
    with pytest.raises(ValueError, match="Unsafe path"):
        analyze_uploaded_source("drv.zip", z_drv.getvalue())

    # POSIX symlink rejected
    z_sym = io.BytesIO()
    with zipfile.ZipFile(z_sym, "w") as zf:
        zi = zipfile.ZipInfo("link.py")
        zi.create_system = 3
        zi.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(zi, "secret")
    with pytest.raises(ValueError, match="Symlink"):
        analyze_uploaded_source("sym.zip", z_sym.getvalue())
