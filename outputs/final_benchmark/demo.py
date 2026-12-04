"""
outputs/final_benchmark/demo.py
===============================
Clean, self-contained demonstration of NIRAN TASKFORGE AI across Click, Zod,
JsonCpp, Agent Eval Harness, Harbor Bundle, and Security Benchmarks.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUMMARY = Path(__file__).resolve().parent / "benchmark_summary.json"


def main() -> None:
    data = json.loads(SUMMARY.read_text(encoding="utf-8"))
    print("=" * 72)
    print(f"NIRAN TASKFORGE AI v{data['taskforge_version']} — Benchmark Demonstration")
    print("=" * 72)
    print(f"Checklist Verified: {data.get('validation_checklist_verified')}")
    print("\n--- Repositories & 6-Phase Pipelines ---")
    for name, info in data["repositories"].items():
        bs = info.get("baseline_test_summary") or {}
        ir = info.get("architecture_ir_summary") or {}
        ps = info.get("pipeline_summary") or {}
        print(
            f"  [{name:7s}] lang={info['language']:10s} framework={info['test_framework']:6s} "
            f"sha={(info.get('baseline_commit_sha') or '-')[:10]} "
            f"base_passed={bs.get('passed', '-')} nodes={ir.get('total_nodes', '-')} "
            f"tasks={ps.get('tasks_generated', '-')} nop={ps.get('nop_verified', '-')} "
            f"oracle={ps.get('oracle_verified', '-')} mut={ps.get('mutants_killed', '-')}/{ps.get('mutants_generated', '-')}"
        )

    print("\n--- Security Benchmarks ---")
    dev = data["security_benchmarks"].get("development_60_cases") or {}
    hold = (data["security_benchmarks"].get("external_holdout_36_cases") or {}).get("overall") or {}
    h2 = data["security_benchmarks"].get("holdout_v2_18_cases") or {}
    print(f"  Dev (60 fixtures)        : P={dev.get('precision', 0)*100:.2f}% R={dev.get('recall', 0)*100:.2f}% F1={dev.get('f1', 0)*100:.2f}%")
    print(f"  Holdout-v1 (36 fixtures) : P={hold.get('precision', 0)*100:.2f}% R={hold.get('recall', 0)*100:.2f}% F1={hold.get('f1', 0)*100:.2f}%")
    print(f"  Holdout-v2 (18 fixtures) : P={h2.get('precision', 0)*100:.2f}% R={h2.get('recall', 0)*100:.2f}% F1={h2.get('f1', 0)*100:.2f}%")

    lb = (data.get("eval_leaderboard") or {}).get("leaderboard") or []
    if lb:
        print("\n--- Agent Evaluation Leaderboard ---")
        for row in lb:
            print(
                f"  {row['agent']:20s}: solved={row['solved']}/{row['tasks_evaluated']} "
                f"pass@1={row['pass_at_1']*100:.1f}% apply={row['patch_apply_rate']*100:.1f}%"
            )

    bundle = data.get("harbor_submission_bundle") or {}
    if bundle:
        print(
            f"\n--- Harbor Bundle ---: {bundle.get('package_count', 0)} packages | "
            f"schema_valid={bundle.get('schema_valid_count', 0)} | docker={bundle.get('docker_execution_status')}"
        )

    print("\n--- Live Multi-Language Security Probe Demonstration ---")
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from taskforge.web.security_engine import analyze_uploaded_source

    samples = {
        "click_probe.py": b"import subprocess\ndef run(c):\n    return subprocess.run(['echo', c], shell=False)\n",
        "zod_probe.ts": b"export function match(re: RegExp, s: string) { return re.exec(s); }\n",
        "jsoncpp_probe.cpp": b"#include <cstring>\nvoid bad(char* d, const char* s) { strcpy(d, s); }\n",
    }
    for fname, raw in samples.items():
        res = analyze_uploaded_source(fname, raw)
        lang = res["nodes"][0].get("language", "unknown")
        print(f"  {fname:18s} -> lang={lang:10s} findings={len(res['code_findings'])} risk={res['threat_model']['risk_level']}")

    print("\n--- Declared Limitations ---")
    for lim in data.get("limitations", []):
        print(f"  - [{lim['status']}] {lim['area']}")


if __name__ == "__main__":
    main()
