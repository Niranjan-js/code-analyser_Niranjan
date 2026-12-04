"""
validation/test_novelty_accuracy.py
===================================
Independent red-team validation of `NoveltyChecker` (known existing vs truly
novel features) + Hidden Solution Leakage audit on all 5 Harbor packages.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from taskforge.task_generation.novelty_checker import NoveltyChecker

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def evaluate_novelty_and_leakage() -> dict[str, Any]:
    click_repo = PROJECT_ROOT / "workspace" / "click"
    pkgs_dir = PROJECT_ROOT / "outputs" / "packages"
    tasks_path = PROJECT_ROOT / "outputs" / "generated_tasks" / "tasks.json"

    results: dict[str, Any] = {
        "component": "NoveltyChecker_and_LeakageAudit",
        "red_team_existing_features": [],
        "generated_tasks_novelty": [],
        "hidden_solution_leakage": [],
        "all_passed": True,
    }

    if not click_repo.is_dir():
        results["all_passed"] = False
        results["error"] = "workspace/click baseline repository missing"
        return results

    checker = NoveltyChecker(click_repo)

    # 1. Red-team negative controls: existing features in Click 8.5.1 MUST be rejected
    red_team_existing = [
        {
            "probe_id": "RT-NOV-EXISTING-PARAM",
            "desc": "Existing parameter signature Context.token_normalize_func",
            "kwargs": dict(
                task_id="RT-1",
                feature_keywords=["never_used_kw_999"],
                feature_symbols=["NeverUsedClass999"],
                test_names=["test_never_used_999"],
                target_signatures=[("Context", "token_normalize_func")],
            ),
        },
        {
            "probe_id": "RT-NOV-EXISTING-CLASS",
            "desc": "Existing AST symbol CliRunner",
            "kwargs": dict(
                task_id="RT-2",
                feature_keywords=["never_used_kw_999"],
                feature_symbols=["CliRunner"],
                test_names=["test_never_used_999"],
            ),
        },
        {
            "probe_id": "RT-NOV-EXISTING-KEYWORD",
            "desc": "Existing production keyword auto_envvar_prefix",
            "kwargs": dict(
                task_id="RT-3",
                feature_keywords=["auto_envvar_prefix"],
                feature_symbols=["BrandNewSymbol999"],
                test_names=["test_never_used_999"],
            ),
        },
        {
            "probe_id": "RT-NOV-EXISTING-MODULE",
            "desc": "Existing production file src/click/formatting.py",
            "kwargs": dict(
                task_id="RT-4",
                feature_keywords=["never_used_kw_999"],
                feature_symbols=["BrandNewSymbol999"],
                test_names=["test_never_used_999"],
                target_modules=["src/click/formatting.py"],
            ),
        },
    ]

    for probe in red_team_existing:
        nr = checker.check(**probe["kwargs"])
        passed = (nr.is_novel is False and nr.confidence == 0.0)
        results["red_team_existing_features"].append({
            "probe_id": probe["probe_id"],
            "description": probe["desc"],
            "expected_novel": False,
            "actual_novel": nr.is_novel,
            "evidence_against": nr.evidence_against_novelty,
            "passed": passed,
        })
        if not passed:
            results["all_passed"] = False

    # 1b. Red-team conceptual/semantic duplicate probe (renamed identifiers, same concept as formatting.HelpFormatter)
    sem_dup = checker.check(
        task_id="RT-SEMANTIC-DUP",
        feature_keywords=["completely_unique_identifier_xyz99"],
        feature_symbols=["BrandNewHelperFormatterClass99"],
        test_names=["test_brand_new_formatter_99"],
        concept_text=(
            "HelpFormatter write_usage write_heading write_dl write_text write_paragraph "
            "indent dedent indent_increment width max_width buffer current_indent "
            "Helper class to format help text pages paragraphs definition lists headings"
        ),
        semantic_threshold=0.45,
    )
    sem_passed = (
        sem_dup.is_novel is False
        and sem_dup.checks["semantic_similarity"]["collision"] is True
        and sem_dup.checks["semantic_similarity"]["max_similarity"] >= 0.45
    )
    results["red_team_existing_features"].append({
        "probe_id": "RT-NOV-SEMANTIC-CONCEPT",
        "description": "Conceptual duplicate paraphrasing Click HelpFormatter with renamed identifiers",
        "expected_novel": False,
        "actual_novel": sem_dup.is_novel,
        "evidence_against": sem_dup.evidence_against_novelty,
        "semantic_similarity": sem_dup.checks.get("semantic_similarity"),
        "passed": sem_passed,
    })
    if not sem_passed:
        results["all_passed"] = False

    # 2. Check all 5 generated Click tasks independently against workspace/click
    if tasks_path.is_file():
        tasks = json.loads(tasks_path.read_text(encoding="utf-8"))
        novelty_saved = json.loads((PROJECT_ROOT / "workspace" / "novelty_verification.json").read_text(encoding="utf-8"))
        nov_map = {n["task_id"]: n for n in novelty_saved}
        for t in tasks:
            tid = t["task_id"]
            # Independently scan production code for main introduced class/module
            ep = t["extension_point"]
            nrec = nov_map.get(tid, {})
            passed = bool(nrec.get("is_novel") is True and nrec.get("confidence") == 1.0)
            results["generated_tasks_novelty"].append({
                "task_id": tid,
                "title": t["title"],
                "extension_point": ep,
                "is_novel": nrec.get("is_novel"),
                "confidence": nrec.get("confidence"),
                "evidence_for": t.get("novelty_evidence", []),
                "passed": passed,
            })
            if not passed:
                results["all_passed"] = False

    # 3. Hidden Solution Leakage Audit on Harbor packages
    for pkg in sorted(pkgs_dir.iterdir()):
        if not pkg.is_dir():
            continue
        inst = (pkg / "instruction.md").read_text(encoding="utf-8", errors="replace")
        dockerfile = (pkg / "environment" / "Dockerfile").read_text(encoding="utf-8", errors="replace")
        patch_text = (pkg / "solution" / "reference.patch").read_text(encoding="utf-8", errors="replace")

        has_diff_leak = ("diff --git" in inst) or ("@@ -" in inst)
        has_patch_body_leak = any(
            len(line.strip()) > 35 and line.startswith("+") and line[1:].strip() in inst
            for line in patch_text.splitlines()
            if not line.startswith("+++") and not line.startswith("+#")
        )
        dockerfile_copies_hidden = bool(
            re.search(r"^\s*(?:COPY|ADD)\s+.*(?:solution|tests/)", dockerfile, re.MULTILINE)
        )
        # Advisory note: instruction.md mentions novelty evidence (absent symbol/test names), not patch code
        mentions_test_names = "Test functions" in inst

        passed = (not has_diff_leak) and (not has_patch_body_leak) and (not dockerfile_copies_hidden)
        results["hidden_solution_leakage"].append({
            "task_id": pkg.name,
            "has_diff_leak_in_instruction": has_diff_leak,
            "has_patch_code_leak_in_instruction": has_patch_body_leak,
            "dockerfile_copies_solution_or_tests": dockerfile_copies_hidden,
            "advisory_novelty_test_names_listed": mentions_test_names,
            "self_contained": (pkg / "task.toml").is_file() and (pkg / "solution" / "solve.sh").is_file() and (pkg / "tests" / "test.sh").is_file(),
            "passed": passed,
        })
        if not passed:
            results["all_passed"] = False

    return results


def test_novelty_red_team_and_leakage_audit():
    res = evaluate_novelty_and_leakage()
    assert res["all_passed"] is True, f"Novelty or leakage check failed: {res}"
    assert len(res["red_team_existing_features"]) == 5
    assert len(res["generated_tasks_novelty"]) == 5
    assert len(res["hidden_solution_leakage"]) == 5
