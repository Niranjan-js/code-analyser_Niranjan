"""
validation/test_security_accuracy.py
====================================
Evaluates `analyze_uploaded_source` against the 60 independently labelled
ground-truth Python fixtures (20 vulnerable, 20 safe, 10 edge cases, 10 multi-vuln).

Computes REAL, UNDOCTORED:
  - Overall TP, FP, FN, TN, Precision, Recall, F1, Accuracy
  - Per-category TP, FP, FN, TN, Precision, Recall, F1:
      * hardcoded_secret
      * dynamic_code_execution
      * unsafe_deserialization
      * command_injection
  - Explicit False Positive & False Negative diagnostic lists
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from taskforge.web.security_engine import analyze_uploaded_source

GT_DIR = Path(__file__).resolve().parent / "ground_truth"
CATEGORIES = [
    "hardcoded_secret",
    "dynamic_code_execution",
    "unsafe_deserialization",
    "command_injection",
]


def _classify_finding_category(title: str) -> str:
    low = title.lower()
    if low.startswith("potential hardcoded secret"):
        return "hardcoded_secret"
    if "eval(" in low or "exec(" in low or "compile(" in low:
        return "dynamic_code_execution"
    if "pickle." in low or "yaml." in low or "loads(" in low:
        return "unsafe_deserialization"
    if "os.system" in low or "subprocess." in low or "shell=true" in low or "command injection" in low:
        return "command_injection"
    return "other"


def _compute_prf(tp: int, fp: int, fn: int, tn: int) -> dict[str, Any]:
    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 1.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 1.0
    f1 = (
        round(2 * precision * recall / (precision + recall), 4)
        if (precision + recall) > 0
        else 0.0
    )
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


def evaluate_security_accuracy() -> dict[str, Any]:
    manifest = json.loads((GT_DIR / "manifest.json").read_text(encoding="utf-8"))
    cases = manifest["cases"]

    overall = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    per_cat = {cat: {"tp": 0, "fp": 0, "fn": 0, "tn": 0} for cat in CATEGORIES}

    false_positives: list[dict[str, Any]] = []
    false_negatives: list[dict[str, Any]] = []
    case_records: list[dict[str, Any]] = []

    for entry in cases:
        fpath = GT_DIR / entry["relative_path"]
        raw = fpath.read_bytes()
        actual_sha = hashlib.sha256(raw).hexdigest()
        assert actual_sha == entry["sha256"], f"Fixture tampered: {entry['relative_path']}"

        res = analyze_uploaded_source(fpath.name, raw)
        findings = res.get("code_findings", [])
        detected_cats = sorted({_classify_finding_category(f["title"]) for f in findings})
        detected_vuln = len(findings) > 0
        expected_vuln = bool(entry["expected_vulnerable"])
        expected_cats = sorted(entry["expected_categories"])

        # Overall binary classification
        if expected_vuln and detected_vuln:
            overall["tp"] += 1
            verdict = "TP"
        elif not expected_vuln and detected_vuln:
            overall["fp"] += 1
            verdict = "FP"
            false_positives.append({
                "case_id": entry["case_id"],
                "file": entry["relative_path"],
                "notes": entry["notes"],
                "unexpected_findings": findings,
            })
        elif expected_vuln and not detected_vuln:
            overall["fn"] += 1
            verdict = "FN"
            false_negatives.append({
                "case_id": entry["case_id"],
                "file": entry["relative_path"],
                "notes": entry["notes"],
                "expected_categories": expected_cats,
                "actual_findings": findings,
            })
        else:
            overall["tn"] += 1
            verdict = "TN"

        # Per-category multi-label classification
        exp_set = set(expected_cats)
        det_set = set(detected_cats)
        for cat in CATEGORIES:
            in_exp = cat in exp_set
            in_det = cat in det_set
            if in_exp and in_det:
                per_cat[cat]["tp"] += 1
            elif not in_exp and in_det:
                per_cat[cat]["fp"] += 1
                if verdict != "FP":  # record partial category FP on multi-vuln or edge case
                    false_positives.append({
                        "case_id": entry["case_id"],
                        "file": entry["relative_path"],
                        "category": cat,
                        "notes": entry["notes"],
                        "unexpected_findings": [f for f in findings if _classify_finding_category(f["title"]) == cat],
                    })
            elif in_exp and not in_det:
                per_cat[cat]["fn"] += 1
                if verdict != "FN":  # record missed category on multi-vuln case
                    false_negatives.append({
                        "case_id": entry["case_id"],
                        "file": entry["relative_path"],
                        "category": cat,
                        "notes": entry["notes"],
                        "expected_categories": expected_cats,
                        "actual_categories": detected_cats,
                    })
            else:
                per_cat[cat]["tn"] += 1

        case_records.append({
            "case_id": entry["case_id"],
            "group": entry["group"],
            "file": entry["relative_path"],
            "expected_vulnerable": expected_vuln,
            "detected_vulnerable": detected_vuln,
            "expected_categories": expected_cats,
            "detected_categories": detected_cats,
            "verdict": verdict,
            "findings_count": len(findings),
            "syntax_error": res["nodes"][0].get("syntax_error"),
        })

    return {
        "dataset_total": len(cases),
        "dataset_counts": manifest["counts"],
        "overall": _compute_prf(**overall),
        "per_category": {cat: _compute_prf(**counts) for cat, counts in per_cat.items()},
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "cases": case_records,
    }


def test_security_detection_metrics_and_edge_safety():
    metrics = evaluate_security_accuracy()
    ov = metrics["overall"]
    # Ground-truth suite must measure finite precision/recall without crashing
    assert metrics["dataset_total"] == 60
    assert ov["tp"] + ov["fp"] + ov["fn"] + ov["tn"] == 60
    assert ov["precision"] > 0.75, f"Precision too low: {ov}, FPs={metrics['false_positives']}"
    assert ov["recall"] > 0.75, f"Recall too low: {ov}, FNs={metrics['false_negatives']}"

    # Syntax-error edge case (EDGE-06) must be handled gracefully with line number
    edge06 = next(c for c in metrics["cases"] if c["case_id"] == "EDGE-06")
    assert edge06["syntax_error"] is not None and "Line 1" in edge06["syntax_error"]

    # Clean safe environment/ast/subprocess baselines must never fail
    for cid in ("SAFE-01", "SAFE-03", "SAFE-04", "SAFE-06", "EDGE-01", "EDGE-03", "EDGE-05"):
        rec = next(c for c in metrics["cases"] if c["case_id"] == cid)
        assert rec["verdict"] == "TN", f"Clean baseline {cid} falsely flagged: {rec}"
