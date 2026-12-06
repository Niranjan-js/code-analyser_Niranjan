# NIRAN TASKFORGE AI — Architecture Intelligence Edition

**Innodata AI Hackathon | Track 1 — Coding Task Factory (`v1.0.0`)** · **Live Web Workbench:** [nirancodeanalyser.vercel.app](https://nirancodeanalyser.vercel.app)

An automated, multi-language coding benchmark factory, architecture explorer, and security intelligence platform combining **Repository Intelligence**, **Archify Architecture Analysis**, **6-Layer Novelty Verification**, **Isolated Git Worktree Reference Patching**, **AST/Code Mutation Testing**, **Harbor v0.25.x Packaging**, **Blind Agent Evaluation**, and **Hardened Static Security Scanning**.

---

## Deliverables & Media (`outputs/deliverables/`)

| Deliverable | Format | Highlights | Location |
|---|---|---|---|
| **Localhost Full Walkthrough Video (English Audio)** | MP4 (`1440x900`, H.264 + AAC) | `01:55.96` guided voiceover across `P1`–`P7`, Click/Zod/JsonCpp switching, manual code scanner, console & theme toggle | [NIRAN_TASKFORGE_AI_Localhost_Demo.mp4](outputs/deliverables/NIRAN_TASKFORGE_AI_Localhost_Demo.mp4) |
| **Presentation Deck** | PPTX / PDF (`12` slides) | Executive Sharp Blueprint slides with charts, UI captures, `15`-task matrix, security & deployment | [PPTX](outputs/deliverables/NIRAN_TASKFORGE_AI_Presentation.pptx) · [PDF](outputs/deliverables/NIRAN_TASKFORGE_AI_Presentation.pdf) |
| **Technical Engineering Specification** | DOCX / PDF (`11` pages) | Full module inventory, repository intelligence, Harbor `v1.4` spec, holdout audits & CLI runbook | [DOCX](outputs/deliverables/NIRAN_TASKFORGE_AI_Technical_Documentation.docx) · [PDF](outputs/deliverables/NIRAN_TASKFORGE_AI_Technical_Documentation.pdf) |
| **IEEE Conference Research Paper** | DOCX / PDF (`4` pages) | Two-column IEEEtran paper (`Abstract`, `I.`–`VII.`, `TABLE I`–`III`, `Fig. 1`–`4`, `References`) | [DOCX](outputs/deliverables/NIRAN_TASKFORGE_AI_IEEE_Paper.docx) · [PDF](outputs/deliverables/NIRAN_TASKFORGE_AI_IEEE_Paper.pdf) |

---

## Problem & Solution

### Why This Project Exists
Evaluating AI coding assistants on toy snippets fails to measure real software engineering capability, while hand-authoring repository tasks often fails due to ungrounded prompts, already-implemented duplicates, tests that pass without changes (broken NOP) or break upstream regressions, weak tests that miss broken mutations, solution leakage in agent prompts, and unhardened web/archive upload workflows.

### How NIRAN TASKFORGE AI Solves It
1. **Repository Intelligence & Archify (`P1`):** Clones exact tags, verifies 40-char commit SHAs, installs/configures toolchains, verifies baseline test suites (`pytest`, `vitest`, `ctest`), extracts Python/TypeScript/C++ AST & `#include`/import graphs, runs Tarjan SCC cycle detection, computes coupling hotspots, and generates 6 Archify deliverables (`docs/architecture.md`, `outputs/architecture/`).
2. **Task Factory & 6-Layer Novelty Gate (`P2`):** Grounds every task in real `ArchitectureIR` extension points across Python, TypeScript, and C++, checking 5 AST/lexical layers plus Layer-6 TF-IDF cosine conceptual similarity (`threshold=0.78`) to prevent duplicate benchmarks.
3. **Reference Engine (`P3`):** Applies LF-normalized unified diffs inside isolated git worktrees, checks syntax/builds, and runs full upstream suites (`2,350` pytest, `545` Vitest, `3` CTest suites) with zero regressions.
4. **Testing & Mutation Gate (`P4`):** Generates executable `fail_to_pass` tests (`pytest` `CliRunner`, Vitest `*.test.ts`, standalone C++11 `TF_CHECK`), proves **NOP (`0.0`)** before patching and **ORACLE (`1.0`)** after patching, verifies the unmutated patch passes `100%`, and kills injected AST/C++ mutants (`100.0%` kill rate across Click, Zod, and JsonCpp).
5. **Harbor v0.25.x Packaging & Blind Agent Eval (`P5` / `P6`):** Builds Harbor `schema_version = "1.4"` packages validated with `harbor.models.task.task.Task()` and `harbor.lint.lint_task()`, exports a portable 15-package bundle (`outputs/harbor_submission_bundle/` with `SHA256SUMS.txt` and `verify_in_docker.sh`), and grades `NopBaselineAgent`, `OracleReferenceAgent`, `BlindCandidateAgent`, and `BlindLLMAgent` with `pkg_dir=None` blind isolation (`taskforge eval`).
6. **Hardened Security Intelligence & Standalone Web UI (`P7`):** Derives STRIDE threat models and hierarchical attack trees from `ArchitectureIR`, scans uploaded source files and ZIP archives (intra-procedural Python AST constant folding, call-alias tracking, SQL/`shell=bool_var` taint analysis, C++/TS string-literal masking, plus symlink/zip-bomb/path-traversal guards), and exposes an interactive zero-CDN-layout FastAPI + Blueprint SPA workbench (`src/taskforge/web/`).

---

## Verified Repository Matrix & Pipeline Results

| Repository | Language | Test Framework | Verified Tag / SHA | Baseline Tests | IR Nodes / Edges / Cycles | Tasks | NOP / ORACLE | Pipeline Mutants Killed | Harbor Lint (`v1.4`) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| [`pallets/click`](https://github.com/pallets/click) | Python | `pytest` | `8.5.1` (`cf19179e8e2f`) | `2,350` passed | `17 / 59 / 3` | `5/5` | `5/5` | `23/23` (`25/25` clean audit) | `5/5` clean |
| [`colinhacks/zod`](https://github.com/colinhacks/zod) | TypeScript | `vitest` | `v3.24.2` (`e30870369d5b`) | `545` passed | `13 / 20 / 0` | `5/5` | `5/5` | `23/23` (`100.0%`) | `5/5` clean |
| [`open-source-parsers/jsoncpp`](https://github.com/open-source-parsers/jsoncpp) | C++ | `ctest` | `1.9.6` (`89e2973c754a`) | `3` suites passed | `14 / 24 / 0` | `5/5` | `5/5` | `26/26` (`100.0%`) | `5/5` clean |

---

## Fifteen Generated Coding Benchmark Tasks

| ID | Repository | Feature | Extension Point | Difficulty |
|---|---|---|---|---|
| `CLICK-001` | Click | Environment Variable Precedence Profiles | `click.core.Option` | Medium |
| `CLICK-002` | Click | Reusable Command Configuration Presets | `click.decorators` | Medium |
| `CLICK-003` | Click | Structured Command Invocation Metadata | `click.core.Context` | Medium |
| `CLICK-004` | Click | Configurable Argument Normalization Hooks | `click.core.Parameter` | Easy |
| `CLICK-005` | Click | Command Execution Lifecycle Hooks | `click.core.Command` | Hard |
| `ZOD-001` | Zod | Deterministic Schema Structural Fingerprinting | `types.ZodType` | Medium |
| `ZOD-002` | Zod | Structured ZodError Path Summary Formatter | `types.ZodObject` | Easy |
| `ZOD-003` | Zod | Resilient Partial Object Extraction and Fallback Parsing | `types.ZodString` | Medium |
| `ZOD-004` | Zod | Recursive Schema Nesting Depth and Leaf Path Inspector | `types.ZodArray` | Medium |
| `ZOD-005` | Zod | Schema-Guided Sensitive Field Redaction | `types.ZodUnion` | Easy |
| `JSONCPP-001` | JsonCpp | RFC 6901 JSON Pointer Lookup and Mutation | `include.json.value.Exception` | Medium |
| `JSONCPP-002` | JsonCpp | Deterministic Canonical JSON Serializer | `include.json.writer.StreamWriterBuilder` | Medium |
| `JSONCPP-003` | JsonCpp | RFC 7396 JSON Merge Patch Diff and Apply | `include.json.reader.CharReaderBuilder` | Medium |
| `JSONCPP-004` | JsonCpp | Hierarchical Json::Value Key Flattening | `include.json.value.ValueIteratorBase` | Easy |
| `JSONCPP-005` | JsonCpp | Declarative Object Shape Validation | `include.json.writer.StreamWriter` | Medium |

---

## Agent Evaluation Leaderboard & Security Benchmarks

### Blind Worktree Agent Evaluation (`15` tasks — `outputs/eval_reports/leaderboard.md`)
| Agent | Solved | `pass@1` | Apply Rate | Feature Pass | Regression Pass | Avg Time |
|---|---:|---:|---:|---:|---:|---:|
| `oracle-reference` | `15/15` | `100.0%` | `100.0%` | `100.0%` | `100.0%` | `61.65s` |
| `blind-partial-stub` | `0/5` | `0.0%` | `20.0%` | `0.0%` | `100.0%` | `9.66s` |
| `nop-baseline` | `0/15` | `0.0%` | `100.0%` | `0.0%` | `100.0%` | `93.65s` |

### Static Security Scanner (`outputs/final_benchmark/BENCHMARK_REPORT.md`)
| Suite | Cases | Precision | Recall | F1 Score | Accuracy |
|---|---:|---:|---:|---:|---:|
| Development Ground Truth | `60` | `100.00%` | `100.00%` | `100.00%` | `100.00%` |
| Frozen External Holdout-v1 + Adversarial | `36` | `95.00%` | `100.00%` | `97.44%` | `97.22%` |
| Unseen Holdout-v2 (Compiler Dataflow & Masking) | `18` | `100.00%` | `100.00%` | `100.00%` | `100.00%` |

---

## Web Workbench Screenshots

| Architecture Graph (`P1`) | Harbor Package Explorer & Linter (`P5`) |
|---|---|
| ![Architecture Intelligence Graph](docs/screenshots/01_architecture_graph.png) | ![Harbor Package Explorer](docs/screenshots/02_harbor_package_explorer.png) |

| STRIDE Threat Model (`P7`) | Security Improvement Roadmap (`P7`) |
|---|---|
| ![STRIDE Threat Model](docs/screenshots/03_security_stride_threat_model.png) | ![Security Improvement Roadmap](docs/screenshots/04_security_improvement_roadmap.png) |

| Live SSE Pipeline Runner | Hardened Upload & Manual Scanner |
|---|---|
| ![Pipeline Execution Drawer](docs/screenshots/05_pipeline_execution_drawer.png) | ![Upload and Manual Code Scanner](docs/screenshots/06_upload_and_manual_code_scanner.png) |

---

## Project Layout

- `src/taskforge/` — Core modules (`repository_intelligence/`, `archify_engine/`, `task_generation/`, `reference_engine/`, `testing_engine/`, `harbor_engine/`, `eval_engine/`, `web/`, `utils/`, `cli.py`)
- `archify/` — Archify diagram & diagnostic templates/helpers
- `config/factory.toml` — Repository definitions, validation thresholds, and Harbor timeouts
- `docs/` — [Architecture documentation](docs/architecture.md), high-resolution benchmark figures ([`docs/figures/`](docs/figures/)), and captured [UI screenshots](docs/screenshots/)
- `outputs/deliverables/` — Full walkthrough MP4 video with English audio, 12-slide presentation (`.pptx`/`.pdf`), 11-page technical documentation (`.docx`/`.pdf`), and 4-page IEEE two-column paper (`.docx`/`.pdf`)
- `outputs/` — Verified architecture deliverables, 15 Harbor packages, portable submission bundle, independent clean audits, eval leaderboards, security holdout reports, and `outputs/final_benchmark/BENCHMARK_REPORT.md`
- `workspace/` & `workspace_demos/` — Generated diffs, feature tests, and JSON inspection artifacts (upstream git clones excluded via `.gitignore` and recreated automatically by `taskforge prepare`/`run`)
- `tests/` & `validation/` — Automated unit, web API, eval harness, red-team, cross-repo, holdout, and reproducibility tests
- `scripts/` — Automation scripts (`run_clean_audit.py`, `export_harbor_bundle.py`, `publish_final_benchmark.py`, etc.)

---

## Quick Start (Windows PowerShell)

```powershell
# Create & activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,web,harbor]"

# Run unit, web API, eval harness, security holdout & cross-repo test suites
python -m pytest tests/ validation/ -v

# Run full 6-phase pipelines across Python (Click), TypeScript (Zod), and C++ (JsonCpp)
python -m taskforge.cli run --repo click --tag 8.5.1
python -m taskforge.cli run --repo zod --tag v3.24.2 --workspace workspace_demos/zod --output outputs/demos/zod
python -m taskforge.cli run --repo jsoncpp --tag 1.9.6 --workspace workspace_demos/jsoncpp --output outputs/demos/jsoncpp

# Run isolated blind agent evaluation & export 15-package Harbor bundle
python -m taskforge.cli eval --repo click --agents nop,oracle
python -m taskforge.cli eval --repo zod --workspace workspace_demos/zod --packages-dir outputs/demos/zod/packages --agents nop,oracle
python -m taskforge.cli eval --repo jsoncpp --workspace workspace_demos/jsoncpp --packages-dir outputs/demos/jsoncpp/packages --agents nop,oracle
python scripts/export_harbor_bundle.py

# Launch standalone FastAPI + Sharp Blueprint Web Workbench
python -m taskforge.cli serve --workspace workspace --output outputs --port 8055
```

### Harbor Container Validation (Docker Host)

```powershell
# Validate schema + lint + container run when Docker Desktop is running
python -m taskforge.cli validate --packages-dir outputs\harbor_submission_bundle\packages --output outputs\validation_reports\harbor_runs_docker
```

```bash
# Or via the portable verification script inside outputs/harbor_submission_bundle/
harbor lint outputs/harbor_submission_bundle/packages/CLICK-001
bash outputs/harbor_submission_bundle/verify_in_docker.sh outputs/harbor_submission_bundle/packages outputs/validation_reports/harbor_runs_docker
```

> **Honest Scope Note:** All 15 Harbor `schema_version = "1.4"` packages pass `Task()` / `harbor.lint.lint_task()` (`lint_findings=0`) and isolated git-worktree NOP/ORACLE & mutation gates. Live container execution (`harbor run`) requires an active Docker daemon (`PENDING_HOST_DOCKER` on hosts where Docker Desktop / WSL2 is stopped). See [BENCHMARK_REPORT.md](outputs/final_benchmark/BENCHMARK_REPORT.md) for full details.

---

## Architecture & Benchmark Figures

| System Architecture Pipeline | Verification & Blind Leaderboard | Security Detection Benchmarks |
|---|---|---|
| ![Architecture Pipeline](docs/figures/fig1_architecture_pipeline.png) | ![Multi-Repo & Leaderboard](docs/figures/fig2_multirepo_eval_mutation.png) | ![Security Benchmarks](docs/figures/fig3_security_benchmarks.png) |
