# NIRAN TASKFORGE AI — Architecture Documentation

## Combined Archify + TaskForge + Harbor Architecture

```mermaid
flowchart TD
    A["Click 8.5.1 • Zod v3.24.2 • JsonCpp 1.9.6\n(Verified 40-char SHAs)"] --> B["GitAnalyzer + RepoAdapters\nClone • Clean Tree • pytest / Vitest / CTest"]
    B --> C["ASTAnalyzer\nPython AST + TypeScript & C++ Parsers"]
    B --> D["DependencyAnalyzer\nTarjan SCC Cycles • Coupling • Hotspots"]
    C --> E["ArchitectureAdapter\nNormalized Architecture IR JSON"]
    D --> E
    E --> F["ArchifyEngine\n6 Deliverables per Repo"]
    E --> G["TaskGenerator + NoveltyChecker\n5-Layer AST/Keyword + Layer-6 TF-IDF Check"]
    G --> H["TaskValidator\nDistinct Feature Areas & Extension Points"]
    H --> I["PatchGenerator\nIsolated Git Worktree Unified Diffs"]
    H --> J["FeatureTestGenerator\npytest • Vitest • C++11 Standalone Tests"]
    I --> K["PatchValidator\ngit apply • Syntax/Build • Full Upstream Suite"]
    J --> L["RegressionRunner\nLocal Worktree NOP (0.0) & ORACLE (1.0)"]
    I --> L
    L --> M["MutationTester\nGate Unmutated Pass + Kill AST/ROR/Logic Mutants"]
    K --> N["HarborPackageBuilder\nHarbor v0.25.x Schema 1.4 Packages"]
    L --> N
    N --> O["HarborRunner + Bundle\nharbor.lint + Task() + Portable Docker Suite"]
    N --> Q["EvalHarness (taskforge eval)\nNOP • ORACLE • BlindCandidate • BlindLLM"]
    O --> P["Validation & Final Benchmark Reports\nJSON + HTML + Leaderboard + Holdouts"]
    Q --> P
```

## Module Responsibilities

### 1. Repository Intelligence (`src/taskforge/repository_intelligence/`)
- **`repo_adapters.py`**: `BaseRepositoryAdapter` abstraction supporting `ClickRepositoryAdapter` (Python/pytest `8.5.1`), `ZodRepositoryAdapter` (TypeScript/vitest `v3.24.2` with directory-pruned `os.walk` discovery and `node_modules` worktree linking), and `JsonCppRepositoryAdapter` (C++/CMake/Ninja/CTest `1.9.6` with static archive selection and static-only mutation builds).
- **`git_analyzer.py`**: Real `git` binary discovery, detached tag checkout, full 40-char SHA validation, clean-tree check, dependency/toolchain setup, and full upstream test baseline verification.
- **`ast_analyzer.py`**: True `src/`-layout-aware Python AST extraction plus TypeScript and C++ structural parsers with relative/`#include` import resolution, `TYPE_CHECKING` separation, cyclomatic complexity, deduplicated extension points, and public API surfaces.
- **`dependency_analyzer.py`**: Tarjan SCC cycle detection on resolved runtime imports, fan-in/fan-out, Martin Instability, and complexity hotspots.
- **`architecture_adapter.py`**: Generates `architecture_ir.json` and `architecture_mermaid.md` with shared keyword-safe Mermaid node IDs (`mermaid_node_id`).

### 2. Archify Engine (`src/taskforge/archify_engine/` & `archify/`)
Exports all 6 source-grounded architecture deliverables into `outputs/architecture/` (and `outputs/demos/{zod,jsoncpp}/architecture/`):
1. High-level architecture diagram
2. Module dependency diagram
3. Data-flow diagram
4. Architecture diagnosis (including Click startup import budget `tests/test_imports.py` & complexity concentration)
5. Dependency cycle analysis
6. Coupling and complexity analysis

### 3. Task Generation & Multi-Layer Novelty (`src/taskforge/task_generation/`)
- **`novelty_checker.py`**: 5-layer AST/keyword check across Python, TypeScript, and C++ (target module absence, AST symbol absence, target class signature absence, source scan, test scan) plus Layer-6 TF-IDF cosine conceptual similarity (`threshold=0.78`) to catch conceptual duplicates.
- **`task_generator.py`** & **`multilang_catalog.py`**: Verifies each extension point exists in `ArchitectureIR`, binds exact feature tests across `CLICK-001..005`, `ZOD-001..005`, and `JSONCPP-001..005`, and supports `BaseLLMAdapter` (`DeterministicOfflineAdapter`, `OpenAICompatibleAdapter`).
- **`task_validator.py`**: Enforces distinct `feature_area`, distinct `extension_point`, 40-char SHA, and non-empty tests/criteria.

### 4. Reference & Testing Engines (`reference_engine/` & `testing_engine/`)
- **`patch_generator.py`**: Generates LF-normalized unified diffs across Python (`src/click/*`), TypeScript (`src/*`), and C++ (`include/json/*`, `src/lib_json/*`) inside isolated git worktrees.
- **`patch_validator.py`**: Validates `git apply --check`, applies inside an isolated worktree, checks syntax (`.py`/`.ts`/`.cpp`), and runs the full upstream suite (`pytest` / `vitest` / `ctest`).
- **`feature_test_generator.py`**: Generates executable pytest (`CliRunner`), Vitest (`*.test.ts`), and standalone C++11 (`TF_CHECK`) feature tests.
- **`regression_runner.py`**: Verifies NOP (feature tests fail on baseline without syntax errors) and ORACLE (feature + regression tests pass inside isolated patched worktree).
- **`mutation_tester.py`**: Confirms unmutated patch passes 100% first, then injects AST/C-like mutants (`return_none`, `suppress_raise`, `negate_bool`, `invert_eq`, `invert_if_lt`, `flip_gt_zero_if`, `negate_if_bang`, `negate_conj_bang`, `return_one_to_zero`, etc.) and captures exact operator/line/killing-test breakdown.

### 5. Harbor Engine (`src/taskforge/harbor_engine/`) & Agent Evaluation Harness (`src/taskforge/eval_engine/`)
- **`package_builder.py`**: Emits Harbor v0.25.x `schema_version = "1.4"` `task.toml`, LF-normalized `solution/solve.sh` and `tests/test.sh` writing `/logs/verifier/reward.txt`, and `safe.directory /repo` Dockerfiles for Python, TypeScript, and C++ without test leakage.
- **`harbor_runner.py`** & **`scripts/export_harbor_bundle.py`**: Validates all 15 Harbor packages via `harbor.models.task.task.Task()` + `harbor.lint.lint_task()`, handles Docker daemon timeouts gracefully, and exports `outputs/harbor_submission_bundle/` with `SHA256SUMS.txt` and `verify_in_docker.sh`.
- **`eval_engine/evaluator.py`**: Runs `NopBaselineAgent`, `OracleReferenceAgent`, `BlindCandidateAgent`, and `BlindLLMAgent` in strict blind isolated worktrees (`pkg_dir=None` for candidate/LLM agents), grading hidden tests via CLI `taskforge eval` and `POST /api/eval/run` / `GET /api/eval/leaderboard`.

### 6. Hardened Security Engine & Web Workbench (`src/taskforge/web/`)
- **`security_engine.py`**: AST intra-procedural Python constant folding, local call-alias tracking, `shell=bool_var`, and dynamic SQL taint propagation; C++/TS string-literal call masking; hardened ZIP inspection blocking symlinks (`S_IFLNK`), >100x compression-ratio bombs, absolute/Windows-drive/`..` paths, and spoofed streaming >2 MB / >25 MB sizes.
- **`server.py`**: FastAPI workbench with `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, bounded 1 MB chunked upload streaming (`413` >10 MB), SSRF checks, secret redaction, and safe `N/A` risk rendering in `/api/export/pdf-html`.
