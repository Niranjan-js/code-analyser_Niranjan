"""
tests/test_eval_harness.py
==========================
End-to-end verification of `taskforge.eval_engine` (Mission 4):
  - Isolated worktree execution for NopBaselineAgent, OracleReferenceAgent, BlindCandidateAgent, BlindLLMAgent
  - Strict zero-leakage prompt guarantees (`pkg_dir=None` for blind agents, no patch/test leakage)
  - Leaderboard JSON + Markdown generation
  - FastAPI `/api/eval/run` and `/api/eval/leaderboard` integration
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from taskforge.eval_engine.evaluator import (
    AgentBenchmarkEvaluator,
    BlindCandidateAgent,
    BlindLLMAgent,
    NopBaselineAgent,
    OracleReferenceAgent,
)
from taskforge.utils.tooling import run_git
from taskforge.web.server import create_app


def _init_mini_click_repo(repo_dir: Path) -> str:
    repo_dir.mkdir(parents=True)
    (repo_dir / "src").mkdir()
    (repo_dir / "tests").mkdir()
    (repo_dir / "src" / "mini.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n",
        encoding="utf-8",
    )
    (repo_dir / "tests" / "test_mini.py").write_text(
        "import sys\nsys.path.insert(0, 'src')\nfrom mini import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8",
    )
    run_git(["init"], cwd=repo_dir, check=True)
    run_git(["config", "user.email", "test@taskforge.local"], cwd=repo_dir, check=True)
    run_git(["config", "user.name", "TaskForge Test"], cwd=repo_dir, check=True)
    run_git(["add", "."], cwd=repo_dir, check=True)
    run_git(["commit", "-m", "init"], cwd=repo_dir, check=True)
    sha = run_git(["rev-parse", "HEAD"], cwd=repo_dir, check=True).stdout.strip()
    return sha


def _make_mini_package(pkg_root: Path, sha: str, task_id: str = "MINI-001") -> Path:
    pkg = pkg_root / task_id
    (pkg / "solution").mkdir(parents=True)
    (pkg / "tests" / "feature_tests").mkdir(parents=True)
    (pkg / "task.toml").write_text(
        f'schema_version = "1.4"\n[metadata]\ntask_id = "{task_id}"\ndifficulty = "medium"\nbase_commit = "{sha}"\n',
        encoding="utf-8",
    )
    (pkg / "instruction.md").write_text(
        "# Implement `mul(a, b)` in `src/mini.py`\n\nReturn `a * b`.\n",
        encoding="utf-8",
    )
    valid_patch = (
        "diff --git a/src/mini.py b/src/mini.py\n"
        "--- a/src/mini.py\n"
        "+++ b/src/mini.py\n"
        "@@ -1,2 +1,6 @@\n"
        " def add(a: int, b: int) -> int:\n"
        "     return a + b\n"
        "+\n"
        "+\n"
        "+def mul(a: int, b: int) -> int:\n"
        "+    return a * b\n"
    )
    (pkg / "solution" / "reference.patch").write_text(valid_patch, encoding="utf-8")
    (pkg / "tests" / "feature_tests" / "test_mini_feature.py").write_text(
        "from mini import mul\n\ndef test_mul():\n    assert mul(3, 4) == 12\n",
        encoding="utf-8",
    )
    (pkg / "tests" / "pass_to_pass.json").write_text('["tests/test_mini.py"]', encoding="utf-8")
    return pkg


def test_agent_evaluator_nop_oracle_and_blind_contract(tmp_path: Path):
    ws = tmp_path / "ws"
    repo_dir = ws / "click"
    sha = _init_mini_click_repo(repo_dir)
    pkgs = tmp_path / "outputs" / "packages"
    _make_mini_package(pkgs, sha, "MINI-001")

    leaked_pkg_refs: list[bool] = []

    class _SpyBlindAgent(BlindCandidateAgent):
        def solve(self, prompt, worktree_dir, pkg_dir=None):
            leaked_pkg_refs.append(pkg_dir is None)
            assert "diff --git" not in prompt.instruction_markdown
            assert "test_mul" not in prompt.instruction_markdown
            return super().solve(prompt, worktree_dir, pkg_dir=pkg_dir)

    valid_diff = (pkgs / "MINI-001" / "solution" / "reference.patch").read_text(encoding="utf-8")
    wrong_diff = (
        "diff --git a/src/mini.py b/src/mini.py\n"
        "--- a/src/mini.py\n"
        "+++ b/src/mini.py\n"
        "@@ -1,2 +1,6 @@\n"
        " def add(a: int, b: int) -> int:\n"
        "     return a + b\n"
        "+\n"
        "+\n"
        "+def mul(a: int, b: int) -> int:\n"
        "+    return a + b\n"
    )

    eval_out = tmp_path / "outputs" / "eval_reports"
    evaluator = AgentBenchmarkEvaluator(
        repo_path=repo_dir,
        packages_dir=pkgs,
        workspace=ws,
        output_dir=eval_out,
    )
    summary = evaluator.evaluate_agents([
        NopBaselineAgent(),
        OracleReferenceAgent(),
        _SpyBlindAgent("blind-valid", {"MINI-001": valid_diff}),
        _SpyBlindAgent("blind-wrong", {"MINI-001": wrong_diff}),
    ])

    assert leaked_pkg_refs == [True, True]
    assert summary["tasks_count"] == 1
    by_agent = {row["agent"]: row for row in summary["leaderboard"]}
    assert by_agent["nop-baseline"]["pass_at_1"] == 0.0
    assert by_agent["oracle-reference"]["pass_at_1"] == 1.0
    assert by_agent["blind-valid"]["pass_at_1"] == 1.0
    assert by_agent["blind-wrong"]["patch_apply_rate"] == 1.0
    assert by_agent["blind-wrong"]["pass_at_1"] == 0.0

    assert (eval_out / "leaderboard.json").is_file()
    assert (eval_out / "leaderboard.md").is_file()
    md = (eval_out / "leaderboard.md").read_text(encoding="utf-8")
    assert "`oracle-reference`" in md
    assert "`nop-baseline`" in md


def test_blind_llm_agent_extracts_diff_fence(monkeypatch, tmp_path: Path):
    import requests
    from taskforge.eval_engine.evaluator import TaskPromptContext

    class _FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "Here is the patch:\n```diff\ndiff --git a/x b/x\n```\n"}}]}

    monkeypatch.setattr(requests, "post", lambda *a, **kw: _FakeResp())
    agent = BlindLLMAgent(provider="openai", api_key="sk-dummy", model="gpt-4o-mini")
    prompt = TaskPromptContext(
        task_id="CLICK-001",
        repo_name="click",
        language="python",
        base_commit="abc",
        instruction_markdown="Do thing",
        repo_files_sample=["src/mini.py"],
    )
    diff = agent.solve(prompt, tmp_path, pkg_dir=tmp_path)
    assert diff.strip() == "diff --git a/x b/x"


def test_web_eval_endpoints(tmp_path: Path):
    ws = tmp_path / "ws"
    out = tmp_path / "outputs"
    repo_dir = ws / "click"
    sha = _init_mini_click_repo(repo_dir)
    _make_mini_package(out / "packages", sha, "CLICK-001")

    client = TestClient(create_app(project_root=tmp_path, workspace=ws, output_dir=out))
    r_run = client.post("/api/eval/run", json={"repo": "click", "agents": ["nop", "oracle"]})
    assert r_run.status_code == 200
    data = r_run.json()
    by_agent = {row["agent"]: row for row in data["leaderboard"]}
    assert by_agent["nop-baseline"]["pass_at_1"] == 0.0
    assert by_agent["oracle-reference"]["pass_at_1"] == 1.0

    r_get = client.get("/api/eval/leaderboard", params={"repo": "click"})
    assert r_get.status_code == 200
    assert r_get.json()["available"] is True
    assert len(r_get.json()["leaderboard"]) == 2
