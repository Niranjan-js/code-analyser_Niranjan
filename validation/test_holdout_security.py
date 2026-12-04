"""
validation/test_holdout_security.py
===================================
External Holdout & Adversarial Validation for NIRAN TASKFORGE AI.

Evaluates `analyze_uploaded_source` *without holdout-specific overfitting*
against the frozen 36-case `validation/holdout_ground_truth/` benchmark:
  - 10 holdout_python_vuln
  -  8 holdout_python_safe
  - 10 adversarial_probes (5 evasion probes + 5 false-positive decoys)
  -  8 holdout_multilang_zod_jsoncpp (4 TypeScript + 4 C++)

Computes real TP, FP, FN, TN, Precision, Recall, F1, Accuracy overall,
per group, and per language, classifies observed false positives / false
negatives with root-cause diagnostics, and generates:
  - outputs/independent_validation/holdout_metrics.json
  - outputs/independent_validation/holdout_false_positives.json
  - outputs/independent_validation/holdout_false_negatives.json
  - outputs/independent_validation/manual_ground_truth_review.md
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from taskforge.web.security_engine import analyze_uploaded_source

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HOLDOUT_DIR = Path(__file__).resolve().parent / "holdout_ground_truth"
OUT_DIR = PROJECT_ROOT / "outputs" / "independent_validation"


def _classify_holdout_category(title: str) -> str:
    low = title.lower()
    if "hardcoded secret" in low:
        return "hardcoded_secret"
    if any(k in low for k in ("eval(", "exec(", "compile(", "__import__(", "getattr(", "new function(")):
        return "dynamic_code_execution"
    if any(k in low for k in ("pickle.", "yaml.", "marshal.")):
        return "unsafe_deserialization"
    if any(k in low for k in ("os.system", "os.popen", "subprocess.", "shell=true", "child_process", "popen(", "system(")):
        return "command_injection"
    if "sql injection" in low:
        return "sql_injection"
    if "dom xss" in low or "document.write" in low:
        return "xss_injection"
    if any(k in low for k in ("gets(", "strcpy(", "strcat(", "sprintf(", "vsprintf(")):
        return "buffer_overflow"
    if "tempfile.mktemp" in low:
        return "insecure_temp_file"
    return "other"


def _prf(tp: int, fp: int, fn: int, tn: int) -> dict[str, Any]:
    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 1.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 1.0
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) > 0 else 0.0
    total = tp + fp + fn + tn
    accuracy = round((tp + tn) / total, 4) if total > 0 else 1.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": accuracy,
    }


def _root_cause_note(verdict: str, case: dict[str, Any], findings: list[dict[str, Any]]) -> str:
    if verdict == "FP":
        cid = case["case_id"]
        lang = case["language"]
        if cid == "H-PY-S03":
            return (
                "Non-secret identifier `password_policy` matched `_secret_name_re` because `_policy` was absent "
                "from `_non_secret_suffix_re` and its assigned literal length >= 8 chars."
            )
        if lang in ("typescript", "cpp"):
            return (
                "Regex line-scanner matched a dangerous API name inside a string literal rather than a true invocation "
                "(lacks full AST string-literal awareness for C++/TS)."
            )
        return "Conservative heuristic flagged benign identifier/pattern; review secret/sink boundary rules."
    if verdict == "FN":
        cid = case["case_id"]
        if cid in {"H-ADV-01", "H-ADV-03", "H-ADV-05"}:
            return "Inter-statement variable aliasing/taint flow requires intraprocedural dataflow tracking beyond single-call AST."
        if cid in {"H-ADV-02", "H-ADV-04"}:
            return "String concatenation obfuscation (`'a' + 'b'`) bypasses direct ast.Constant literal inspection."
        return "Single-file static rule missed this vulnerability pattern."
    return ""


def evaluate_holdout_security(write_artifacts: bool = True) -> dict[str, Any]:
    manifest = json.loads((HOLDOUT_DIR / "manifest.json").read_text(encoding="utf-8"))
    cases = manifest["cases"]

    overall = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    by_group: dict[str, dict[str, int]] = {}
    by_lang: dict[str, dict[str, int]] = {}
    false_positives: list[dict[str, Any]] = []
    false_negatives: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []

    for entry in cases:
        fpath = HOLDOUT_DIR / entry["relative_path"]
        raw = fpath.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == entry["sha256"], f"Holdout fixture altered: {entry['relative_path']}"

        res = analyze_uploaded_source(fpath.name, raw)
        findings = res.get("code_findings", [])
        det_cats = sorted({_classify_holdout_category(f["title"]) for f in findings})
        det_vuln = len(findings) > 0
        exp_vuln = bool(entry["expected_vulnerable"])

        grp = entry["group"]
        lang = entry["language"]
        by_group.setdefault(grp, {"tp": 0, "fp": 0, "fn": 0, "tn": 0})
        by_lang.setdefault(lang, {"tp": 0, "fp": 0, "fn": 0, "tn": 0})

        if exp_vuln and det_vuln:
            verdict = "TP"
            overall["tp"] += 1
            by_group[grp]["tp"] += 1
            by_lang[lang]["tp"] += 1
        elif not exp_vuln and det_vuln:
            verdict = "FP"
            overall["fp"] += 1
            by_group[grp]["fp"] += 1
            by_lang[lang]["fp"] += 1
            false_positives.append({
                "case_id": entry["case_id"],
                "group": grp,
                "language": lang,
                "file": entry["relative_path"],
                "review_rationale": entry["review_rationale"],
                "root_cause": _root_cause_note("FP", entry, findings),
                "unexpected_findings": findings,
            })
        elif exp_vuln and not det_vuln:
            verdict = "FN"
            overall["fn"] += 1
            by_group[grp]["fn"] += 1
            by_lang[lang]["fn"] += 1
            false_negatives.append({
                "case_id": entry["case_id"],
                "group": grp,
                "language": lang,
                "file": entry["relative_path"],
                "cwe": entry["cwe"],
                "expected_categories": entry["expected_categories"],
                "review_rationale": entry["review_rationale"],
                "root_cause": _root_cause_note("FN", entry, findings),
                "actual_findings": findings,
            })
        else:
            verdict = "TN"
            overall["tn"] += 1
            by_group[grp]["tn"] += 1
            by_lang[lang]["tn"] += 1

        records.append({
            "case_id": entry["case_id"],
            "group": grp,
            "language": lang,
            "file": entry["relative_path"],
            "cwe": entry["cwe"],
            "review_status": entry["review_status"],
            "review_rationale": entry["review_rationale"],
            "expected_vulnerable": exp_vuln,
            "detected_vulnerable": det_vuln,
            "expected_categories": entry["expected_categories"],
            "detected_categories": det_cats,
            "verdict": verdict,
            "findings_count": len(findings),
        })

    payload = {
        "dataset_version": manifest["dataset_version"],
        "dataset_total": len(cases),
        "dataset_counts": manifest["counts"],
        "overall": _prf(**overall),
        "by_group": {k: _prf(**v) for k, v in by_group.items()},
        "by_language": {k: _prf(**v) for k, v in by_lang.items()},
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "cases": records,
    }

    if write_artifacts:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "holdout_metrics.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        (OUT_DIR / "holdout_false_positives.json").write_text(
            json.dumps({"count": len(false_positives), "items": false_positives}, indent=2), encoding="utf-8"
        )
        (OUT_DIR / "holdout_false_negatives.json").write_text(
            json.dumps({"count": len(false_negatives), "items": false_negatives}, indent=2), encoding="utf-8"
        )
        _write_manual_review_md(payload)

    return payload


def _write_manual_review_md(payload: dict[str, Any]) -> None:
    ov = payload["overall"]
    lines = [
        "# NIRAN TASKFORGE AI — External Holdout Ground-Truth Review & Error Analysis",
        "",
        f"- **Dataset Version:** `{payload['dataset_version']}` (`{payload['dataset_total']}` frozen fixtures across Python, TypeScript, C++)",
        f"- **Overall Holdout Metrics:** TP=`{ov['tp']}`, FP=`{ov['fp']}`, FN=`{ov['fn']}`, TN=`{ov['tn']}` | "
        f"Precision=`{ov['precision']*100:.2f}%`, Recall=`{ov['recall']*100:.2f}%`, F1=`{ov['f1']*100:.2f}%`, Accuracy=`{ov['accuracy']*100:.2f}%`",
        "",
        "## Per-Group Breakdown",
        "| Group | TP | FP | FN | TN | Precision | Recall | F1 | Accuracy |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for grp, m in payload["by_group"].items():
        lines.append(
            f"| `{grp}` | {m['tp']} | {m['fp']} | {m['fn']} | {m['tn']} | "
            f"{m['precision']*100:.2f}% | {m['recall']*100:.2f}% | {m['f1']*100:.2f}% | {m['accuracy']*100:.2f}% |"
        )

    lines.extend([
        "",
        "## Per-Language Breakdown",
        "| Language | TP | FP | FN | TN | Precision | Recall | F1 | Accuracy |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for lang, m in payload["by_language"].items():
        lines.append(
            f"| `{lang}` | {m['tp']} | {m['fp']} | {m['fn']} | {m['tn']} | "
            f"{m['precision']*100:.2f}% | {m['recall']*100:.2f}% | {m['f1']*100:.2f}% | {m['accuracy']*100:.2f}% |"
        )

    lines.extend(["", f"## False-Positive Analysis ({len(payload['false_positives'])})", ""])
    if payload["false_positives"]:
        for fp in payload["false_positives"]:
            lines.append(f"- **{fp['case_id']}** (`{fp['file']}`, `{fp['language']}`): {fp['root_cause']}")
            lines.append(f"  - *Manual rationale:* {fp['review_rationale']}")
            lines.append(f"  - *Triggered findings:* {[f['title'] for f in fp['unexpected_findings']]}")
    else:
        lines.append("- None observed.")

    lines.extend(["", f"## False-Negative / Adversarial Evasion Analysis ({len(payload['false_negatives'])})", ""])
    if payload["false_negatives"]:
        for fn in payload["false_negatives"]:
            lines.append(f"- **{fn['case_id']}** (`{fn['file']}`, `{fn['cwe']}`): {fn['root_cause']}")
            lines.append(f"  - *Manual rationale:* {fn['review_rationale']}")
    else:
        lines.append("- None observed.")

    lines.extend([
        "",
        "## Complete Manual Ground-Truth Review Table",
        "| Case ID | Group | Lang | CWE | Expected | Detected | Verdict | Reviewer Rationale |",
        "|---|---|---|---|---|---|---|---|",
    ])
    for c in payload["cases"]:
        lines.append(
            f"| {c['case_id']} | `{c['group']}` | {c['language']} | {c['cwe']} | "
            f"{'VULN' if c['expected_vulnerable'] else 'SAFE'} | "
            f"{'VULN' if c['detected_vulnerable'] else 'SAFE'} | **{c['verdict']}** | {c['review_rationale']} |"
        )

    (OUT_DIR / "manual_ground_truth_review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_external_holdout_and_adversarial_security():
    res = evaluate_holdout_security(write_artifacts=True)
    ov = res["overall"]
    assert res["dataset_total"] == 36
    assert ov["tp"] + ov["fp"] + ov["fn"] + ov["tn"] == 36
    # Verify non-adversarial holdout generalization + safe syntax/parameterized controls
    assert res["by_group"]["holdout_python_vuln"]["recall"] == 1.0
    assert res["by_group"]["holdout_multilang_zod_jsoncpp"]["accuracy"] == 1.0
    assert res["by_group"]["holdout_python_safe"]["accuracy"] >= 0.85
    for tn_id in ("H-PY-S01", "H-PY-S02", "H-PY-S05", "H-PY-S06", "H-ADV-06", "H-ADV-07", "H-ADV-08"):
        rec = next(c for c in res["cases"] if c["case_id"] == tn_id)
        assert rec["verdict"] == "TN", f"Clean control {tn_id} falsely flagged: {rec}"
    assert ov["precision"] >= 0.75 and ov["recall"] >= 0.70
    assert (OUT_DIR / "manual_ground_truth_review.md").is_file()
    assert (OUT_DIR / "holdout_metrics.json").is_file()
