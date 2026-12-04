"""
cli.py
======
Command-line interface for NIRAN TASKFORGE AI (Click-powered).
Defaults to Click 8.5.1 baseline and cleanly reports real results.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import click

from taskforge import __version__

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)


@click.group()
@click.version_option(__version__, prog_name="taskforge")
@click.option("--debug", is_flag=True, default=False, help="Enable debug logging.")
def main(debug: bool) -> None:
    """
    NIRAN TASKFORGE AI — Architecture-Aware Autonomous Coding Benchmark Factory.
    """
    if debug:
        logging.getLogger().setLevel(logging.DEBUG)


@main.command()
@click.option("--workspace", "-w", default="workspace", show_default=True)
@click.option(
    "--repo", "-r", default="click", show_default=True,
    type=click.Choice(["click", "zod", "jsoncpp"]),
)
@click.option("--tag", "-t", default=None, help="Git tag/branch (defaults to adapter default).")
def prepare(workspace: str, repo: str, tag: str | None) -> None:
    """Clone repository, verify baseline commit, and run upstream tests."""
    from taskforge.repository_intelligence.git_analyzer import GitAnalyzer
    from taskforge.repository_intelligence.repo_adapters import get_repository_adapter

    resolved_tag = tag or get_repository_adapter(repo).metadata.default_tag
    click.echo(click.style(f"\n[taskforge prepare] {repo} @ {resolved_tag}", fg="cyan", bold=True))
    analyzer = GitAnalyzer(Path(workspace))
    try:
        baseline = analyzer.prepare(repo, resolved_tag)
    except Exception as exc:
        click.echo(click.style(f"ERROR: {exc}", fg="red"))
        sys.exit(1)

    click.echo(click.style(f"SHA:            {baseline.full_sha}", fg="green"))
    click.echo(click.style(f"Tree clean:     {baseline.is_clean}", fg="green"))
    click.echo(click.style(
        f"Baseline tests: {'PASS' if baseline.baseline_tests_passed else 'FAIL'} "
        f"({baseline.test_summary.get('passed', 0)} passed)",
        fg="green" if baseline.baseline_tests_passed else "red",
    ))


@main.command()
@click.option("--workspace", "-w", default="workspace", show_default=True)
@click.option("--output", "-o", default="outputs", show_default=True)
@click.option("--repo", "-r", default="click", show_default=True)
def analyze(workspace: str, output: str, repo: str) -> None:
    """Run AST, dependency, Architecture IR, and Archify diagnosis."""
    from taskforge.archify_engine.engine import ArchifyEngine
    from taskforge.repository_intelligence.architecture_adapter import ArchitectureAdapter
    from taskforge.repository_intelligence.ast_analyzer import ASTAnalyzer
    from taskforge.repository_intelligence.dependency_analyzer import DependencyAnalyzer
    from taskforge.repository_intelligence.git_analyzer import GitBaseline
    from taskforge.repository_intelligence.intelligence_report import IntelligenceReport
    from taskforge.repository_intelligence.repo_adapters import get_repository_adapter
    from taskforge.utils.tooling import run_git

    ws = Path(workspace).resolve()
    repo_path = ws / repo
    if not repo_path.exists():
        click.echo(click.style(f"Repository not found at {repo_path}. Run 'taskforge prepare' first.", fg="red"))
        sys.exit(1)

    adapter = get_repository_adapter(repo)
    sha = run_git(["rev-parse", "HEAD"], cwd=repo_path, check=True).stdout.strip()
    ast_rep = ASTAnalyzer(repo_path, ws, language=adapter.metadata.language).analyze()
    dep_rep = DependencyAnalyzer(ws).analyze(ast_rep)
    arch_ir = ArchitectureAdapter(ws, repo, sha).build_ir(ast_rep, dep_rep)
    baseline = GitBaseline(
        repo_name=repo,
        repo_url=adapter.metadata.url,
        tag=adapter.metadata.default_tag,
        full_sha=sha,
        repo_path=repo_path,
        python_exe=Path(sys.executable),
        is_clean=True,
        baseline_tests_passed=True,
    )
    intel = IntelligenceReport(baseline, ast_rep, dep_rep, arch_ir)
    intel.save(ws)
    art = ArchifyEngine(Path(output).resolve().parent, Path(output).resolve()).generate(intel)

    click.echo(f"Modules:          {len(ast_rep.modules)}")
    click.echo(f"Public classes:   {len(ast_rep.all_public_classes)}")
    click.echo(f"Extension points: {ast_rep.extension_points}")
    click.echo(f"Dependency edges: {len(dep_rep.edges)} | Cycles: {len(dep_rep.cycles)}")
    click.echo(f"Archify outputs:  {art.output_dir}")


@main.command("run")
@click.option("--workspace", "-w", default="workspace", show_default=True)
@click.option("--output", "-o", default="outputs", show_default=True)
@click.option(
    "--repo", "-r", default="click", show_default=True,
    type=click.Choice(["click", "zod", "jsoncpp"]),
)
@click.option("--tag", "-t", default="8.5.1", show_default=True)
@click.option("--skip-harbor", is_flag=True, default=False)
@click.option("--skip-mutation", is_flag=True, default=False)
def run_pipeline(
    workspace: str,
    output: str,
    repo: str,
    tag: str,
    skip_harbor: bool,
    skip_mutation: bool,
) -> None:
    """Run the full 6-phase NIRAN TASKFORGE AI pipeline."""
    from taskforge.pipeline import TaskForgePipeline

    click.echo(click.style("\nNIRAN TASKFORGE AI — Architecture Intelligence Edition\n", fg="cyan", bold=True))
    pipeline = TaskForgePipeline(
        workspace=Path(workspace),
        repo_name=repo,
        tag=tag,
        output_dir=Path(output),
        skip_harbor=skip_harbor,
        skip_mutation=skip_mutation,
    )
    result = pipeline.run()

    click.echo("\n" + "=" * 60)
    click.echo(click.style("SUCCESS" if result.success else "COMPLETED WITH ERRORS", fg="green" if result.success else "red", bold=True))
    click.echo(f"Base commit:         {result.base_commit}")
    click.echo(f"Tasks generated:     {result.tasks_generated} (validated: {result.tasks_validated})")
    click.echo(f"Patches safe:        {result.patches_regression_safe} / {result.patches_generated}")
    click.echo(f"Local NOP verified:  {result.local_nop_verified} / {result.tasks_generated}")
    click.echo(f"Local ORACLE passed: {result.local_oracle_verified} / {result.tasks_generated}")
    click.echo(f"Harbor schema valid: {result.harbor_schema_valid} / {result.tasks_generated}")
    click.echo(f"Docker Harbor run:   {'EXECUTED' if result.harbor_docker_executed else 'NOT EXECUTED (Docker unavailable)'}")
    click.echo(f"Duration:            {result.duration_seconds:.1f}s")
    if result.report_path:
        click.echo(f"Report:              {result.report_path}")
    if result.warnings:
        click.echo(click.style(f"\nWarnings ({len(result.warnings)}):", fg="yellow"))
        for w in result.warnings:
            click.echo(f"  - {w}")
    if result.errors:
        click.echo(click.style(f"\nErrors ({len(result.errors)}):", fg="red"))
        for e in result.errors:
            click.echo(f"  - {e}")
        sys.exit(1)


@main.command()
@click.option("--packages-dir", "-p", default="outputs/packages", show_default=True)
@click.option("--output", "-o", default="outputs/validation_reports/harbor_runs", show_default=True)
def validate(packages_dir: str, output: str) -> None:
    """Validate Harbor schema/lint and execute NOP + ORACLE if Docker is available."""
    from taskforge.harbor_engine.harbor_runner import HarborRunner

    pkg_dir = Path(packages_dir)
    if not pkg_dir.exists():
        click.echo(click.style(f"Packages directory not found: {pkg_dir}", fg="red"))
        sys.exit(1)

    packages = {p.name: p for p in sorted(pkg_dir.iterdir()) if p.is_dir()}
    runner = HarborRunner(Path(output))
    lint_res = runner.lint_and_validate_schemas(packages)
    for tid, chk in lint_res.items():
        click.echo(f"  [schema/lint] {tid}: schema_valid={chk.schema_valid}, findings={len(chk.lint_findings)}")

    if runner.harbor_exe and runner.docker_running:
        runs = runner.run_all(packages)
        for tid, pair in runs.items():
            click.echo(f"  [docker] {tid}: NOP={pair['nop'].reward} ({pair['nop'].passed}) | ORACLE={pair['oracle'].reward} ({pair['oracle'].passed})")
    else:
        click.echo(click.style("Docker daemon unavailable — skipped container execution.", fg="yellow"))


@main.command()
@click.option("--output", "-o", default="outputs", show_default=True)
def report(output: str) -> None:
    """Print summary of the latest pipeline report."""
    report_path = Path(output) / "validation_reports" / "taskforge_report.json"
    if not report_path.exists():
        report_path = Path(output) / "taskforge_report.json"
    if not report_path.exists():
        click.echo(click.style("No report found. Run 'taskforge run' first.", fg="red"))
        sys.exit(1)

    data = json.loads(report_path.read_text(encoding="utf-8"))
    click.echo(click.style("\nNIRAN TASKFORGE AI — Pipeline Report\n", bold=True))
    click.echo(f"Repo: {data.get('repo_url')} @ {data.get('tag')} ({data.get('base_commit', '')[:12]})")
    for t in data.get("tasks", []):
        tid = t["task_id"]
        n_ok = data.get("local_worktree_nop_oracle", {}).get(tid, {}).get("nop_verified")
        o_ok = data.get("local_worktree_nop_oracle", {}).get(tid, {}).get("oracle_verified")
        click.echo(f"  {tid}: {t['title']} | ext={t['extension_point']} | NOP={n_ok} | ORACLE={o_ok}")


@main.command("eval")
@click.option(
    "--repo", "-r", default="click", show_default=True,
    type=click.Choice(["click", "zod", "jsoncpp"]),
)
@click.option("--workspace", "-w", default="workspace", show_default=True)
@click.option("--packages-dir", "-p", default="outputs/packages", show_default=True)
@click.option("--output", "-o", default="outputs/eval_reports", show_default=True)
@click.option("--task-id", "-t", "task_ids", multiple=True, help="Optional task IDs to evaluate.")
@click.option(
    "--agents", default="nop,oracle", show_default=True,
    help="Comma-separated agent list from: nop, oracle, llm",
)
@click.option("--candidate-dir", default=None, help="Directory of <TASK_ID>.patch files for BlindCandidateAgent.")
@click.option("--candidate-name", default="blind-candidate", show_default=True)
@click.option("--provider", default="openai", show_default=True)
@click.option("--model", default=None)
@click.option("--base-url", default=None)
@click.option("--api-key-env", default=None, help="Env var holding LLM API key (never pass secret on argv).")
@click.option("--no-regression", is_flag=True, default=False, help="Skip pass_to_pass regression verification.")
def eval_agents(
    repo: str,
    workspace: str,
    packages_dir: str,
    output: str,
    task_ids: tuple[str, ...],
    agents: str,
    candidate_dir: str | None,
    candidate_name: str,
    provider: str,
    model: str | None,
    base_url: str | None,
    api_key_env: str | None,
    no_regression: bool,
) -> None:
    """Run isolated worktree agent evaluation and emit leaderboard JSON + Markdown."""
    import os
    from taskforge.eval_engine.evaluator import (
        AgentBenchmarkEvaluator,
        BaseCodingAgent,
        BlindCandidateAgent,
        BlindLLMAgent,
        NopBaselineAgent,
        OracleReferenceAgent,
    )

    ws = Path(workspace).resolve()
    repo_path = (ws / repo).resolve()
    if not (repo_path / ".git").exists() and (repo_path / repo / ".git").exists():
        repo_path = (repo_path / repo).resolve()
        ws = repo_path.parent
    pkg_dir = Path(packages_dir).resolve()
    out_dir = Path(output).resolve()
    if not (repo_path / ".git").exists():
        click.echo(click.style(f"Git repository not found at {repo_path}.", fg="red"))
        sys.exit(1)
    if not pkg_dir.is_dir():
        click.echo(click.style(f"Packages directory not found at {pkg_dir}.", fg="red"))
        sys.exit(1)

    selected: list[BaseCodingAgent] = []
    tokens = [tok.strip().lower() for tok in agents.split(",") if tok.strip()]
    for tok in tokens:
        if tok == "nop":
            selected.append(NopBaselineAgent())
        elif tok == "oracle":
            selected.append(OracleReferenceAgent())
        elif tok == "llm":
            env_name = api_key_env or {
                "openai": "OPENAI_API_KEY",
                "anthropic": "ANTHROPIC_API_KEY",
                "gemini": "GEMINI_API_KEY",
            }.get(provider, "LLM_API_KEY")
            api_key = os.environ.get(env_name, "").strip()
            if not api_key:
                click.echo(click.style(f"Missing API key in env var {env_name}; skipping LLM agent.", fg="yellow"))
                continue
            selected.append(BlindLLMAgent(provider=provider, api_key=api_key, model=model, base_url=base_url))
        else:
            click.echo(click.style(f"Unknown agent token: {tok!r}", fg="red"))
            sys.exit(1)

    if candidate_dir:
        cdir = Path(candidate_dir).resolve()
        patches: dict[str, str | Path] = {}
        if cdir.is_dir():
            for pfile in sorted(cdir.glob("*.patch")):
                patches[pfile.stem] = pfile
        selected.append(BlindCandidateAgent(candidate_name, patches))

    if not selected:
        click.echo(click.style("No agents selected to evaluate.", fg="red"))
        sys.exit(1)

    evaluator = AgentBenchmarkEvaluator(
        repo_path=repo_path,
        packages_dir=pkg_dir,
        workspace=ws,
        output_dir=out_dir,
    )
    summary = evaluator.evaluate_agents(
        selected,
        task_ids=list(task_ids) if task_ids else None,
        include_regression=not no_regression,
    )
    click.echo(click.style("\nNIRAN TASKFORGE AI — Agent Evaluation Leaderboard\n", bold=True))
    for row in summary["leaderboard"]:
        click.echo(
            f"  {row['agent']:24s} | solved={row['solved']}/{row['tasks_evaluated']} "
            f"| pass@1={row['pass_at_1']*100:5.1f}% | feat={row['fail_to_pass_rate']*100:5.1f}% "
            f"| reg={row['regression_preservation_rate']*100:5.1f}% | avg={row['avg_elapsed_seconds']:.2f}s"
        )
    click.echo(f"\nSaved: {out_dir / 'leaderboard.json'}")
    click.echo(f"Saved: {out_dir / 'leaderboard.md'}")


@main.command()
@click.option("--workspace", "-w", default="workspace", show_default=True)
@click.option("--output", "-o", default="outputs", show_default=True)
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--port", "-p", default=8000, type=int, show_default=True)
def serve(workspace: str, output: str, host: str, port: int) -> None:
    """Launch the NIRAN TASKFORGE AI web dashboard & FastAPI backend."""
    try:
        import uvicorn
        from taskforge.web.server import create_app
    except ImportError as exc:
        click.echo(
            click.style(
                f"Web UI dependencies unavailable ({exc}). Install fastapi and uvicorn.",
                fg="red",
            )
        )
        sys.exit(1)

    out_path = Path(output).resolve()
    ws_path = Path(workspace).resolve()
    project_root = out_path.parent
    click.echo(click.style(f"\nNIRAN TASKFORGE AI — Web Workbench at http://{host}:{port}\n", fg="cyan", bold=True))
    app = create_app(project_root=project_root, workspace=ws_path, output_dir=out_path)
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
