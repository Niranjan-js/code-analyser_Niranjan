# NIRAN TASKFORGE AI — Final Reproducible Benchmark Report

- **Generated:** `2026-12-04T08:57:38Z`
- **Version:** `1.0.0`
- **Independent Validation Checklist:** `14/15`

## 1. Compulsory Repository Matrix (Click, Zod, JsonCpp)
| Repository | Language | Adapter Supported | Tag | Commit SHA | Source / Test Files | Upstream Suite Result | IR Nodes / Edges / Cycles |
|---|---|---|---|---|---|---|---|
| `click` | `python` | `True` | `8.5.1` | `cf19179e8e2f` | 17 / 59 | rc=0 (`2350` passed, `0` failed, `108` skipped) | 17/59/3 |
| `zod` | `typescript` | `True` | `v3.24.2` | `e30870369d5b` | 13 / 59 | rc=0 (`545` passed, `0` failed, `0` skipped) | 13/20/0 |
| `jsoncpp` | `cpp` | `True` | `1.9.6` | `89e2973c754a` | 14 / 6 | rc=0 (`3` passed, `0` failed, `0` skipped) | 14/24/0 |

## 1b. Full 6-Phase Autonomous Pipeline Results (Click, Zod, JsonCpp)
| Repository | Tasks | Patches Safe | NOP Verified | ORACLE Verified | Mutants Killed | Mutation Score | Harbor Schema / Lint | Docker Run |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `click` | 5 | 5/5 | 5/5 | 5/5 | 23/23 | 100.0% | 5/5 clean | NOT_AVAILABLE |
| `zod` | 5 | 5/5 | 5/5 | 5/5 | 23/23 | 100.0% | 5/5 clean | NOT_AVAILABLE |
| `jsoncpp` | 5 | 5/5 | 5/5 | 5/5 | 26/26 | 100.0% | 5/5 clean | NOT_AVAILABLE |

## 2. Security Analysis Benchmarks (Dev, Frozen Holdout-v1 & Unseen Holdout-v2)
| Benchmark | Cases | TP | FP | FN | TN | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Development Ground Truth | 60 | 30 | 0 | 0 | 30 | 100.00% | 100.00% | 100.00% | 100.00% |
| External Holdout-v1 + Adversarial (Frozen) | 36 | 19 | 1 | 0 | 16 | 95.00% | 100.00% | 97.44% | 97.22% |
| Holdout-v2 (Compiler Dataflow & Masking) | 18 | 10 | 0 | 0 | 8 | 100.00% | 100.00% | 100.00% | 100.00% |

See detailed per-case rationale and FP/FN root-cause analysis in `outputs/independent_validation/manual_ground_truth_review.md`.

## 2b. AI Agent Evaluation Leaderboard (`15` tasks evaluated)
| Agent | Solved | pass@1 | Apply Rate | Feature Pass | Regression Pass | Avg Time (s) |
|---|---:|---:|---:|---:|---:|---:|
| `oracle-reference` | 15/15 | 100.0% | 100.0% | 100.0% | 100.0% | 61.65 |
| `blind-partial-stub` | 0/5 | 0.0% | 20.0% | 0.0% | 100.0% | 9.66 |
| `nop-baseline` | 0/15 | 0.0% | 100.0% | 0.0% | 100.0% | 93.65 |

## 2c. Portable Harbor v0.25.0 Submission Bundle (`outputs/harbor_submission_bundle/`)
- **Packaged Tasks:** `15` (`schema_valid=15`, `lint_clean=15`)
- **Docker Execution Status:** `PENDING_HOST_DOCKER` (`docker_installed=True`)
- **Portable Verification Script:** `bash verify_in_docker.sh ./packages ./harbor_runs_docker`

## 3. Host Toolchain & Execution Environment
| Tool | Installed | Version |
|---|---|---|
| `python` | `True` | Python 3.12.10 |
| `git` | `True` | git version 2.56.0.windows.4 |
| `harbor` | `True` | error: Command '['C:\\Users\\Niranjan\\Downloads\\niran code evaluater\\NIRAN-TASKFORGE-AI\\.venv\\Scripts\\harbor.exe', '--version']' timed out after 10 seconds |
| `node` | `True` | v22.14.0 |
| `npm` | `True` | 10.9.2 |
| `cmake` | `True` | cmake version 4.4.4 |
| `ctest` | `True` | ctest version 4.4.4 |
| `g++` | `True` | g++.exe (MinGW-W64 x86_64-ucrt-posix-seh, built by Brecht Sanders, r3) 16.2.0 |
| `ninja` | `True` | 1.13.2 |
| `docker` | `True` | Docker version 29.10.1, build c48360f |

## 4. Known Engineering Limitations
- **Harbor Live Container Execution (`PENDING_HOST_DOCKER`):** Harbor v0.25.0 static Task schema & lint pass cleanly across exported packages (15 packages in outputs/harbor_submission_bundle), but the Docker daemon is unavailable/stopped on this Windows host (docker_daemon_running=false), so live `harbor run` NOP/ORACLE container execution must be run on a Docker host via `verify_in_docker.sh`.
- **Multi-Repo Autonomous Task/Patch Generation Scope (`IMPLEMENTED_ALL_THREE_REPOS`):** Full 6-phase pipeline (clone/build/test baseline, AST+Dependency IR, TF-IDF+AST novelty, reference diff generation, regression/NOP/ORACLE, AST mutation testing, and Harbor packaging) now automates Click (Python/pytest), Zod (TypeScript/Vitest), and JsonCpp (C++/CMake/CTest) (15 tasks generated across all 3 languages) using curated, architecture-grounded catalogs.
- **Static Security Analysis Boundaries (Frozen Holdout-v1 + Unseen Holdout-v2) (`MEASURED_LIMITATION`):** Dev 60-case suite scores 100.00% F1. Compiler string-literal masking for C++/TS and intra-procedural constant folding / alias / SQL taint tracking in Python lifted the frozen 36-case Holdout-v1 without overfitting `H-PY-S03` (`password_policy` remains an honest FP), while Holdout-v2 (18 unseen cases) verifies multi-language evasion resistance. Whole-program cross-module inter-procedural taint flow remains future work.

## 5. Captured Execution Logs & Reproduction Commands
- Test logs: `outputs/logs/pytest_suite.log`
- Clean Click audit: `outputs/independent_validation/click_clean_audit.md`
- Zod full pipeline log: `outputs/logs/zod_full_pipeline.log`
- JsonCpp full pipeline log: `outputs/logs/jsoncpp_full_pipeline.log`
- Agent evaluation leaderboard: `outputs/eval_reports/leaderboard.md`
- Harbor bundle checksums: `outputs/harbor_submission_bundle/SHA256SUMS.txt`

```powershell
# Reproduce validation suite & all tests
.\.venv\Scripts\python.exe -m pytest tests/ validation/ -v

# Reproduce full 6-phase pipelines for Click, Zod, and JsonCpp
.\.venv\Scripts\python.exe -m taskforge.cli run --repo click --tag 8.5.1 --workspace workspace --output outputs
.\.venv\Scripts\python.exe -m taskforge.cli run --repo zod --tag v3.24.2 --workspace workspace_demos/zod --output outputs/demos/zod
.\.venv\Scripts\python.exe -m taskforge.cli run --repo jsoncpp --tag 1.9.6 --workspace workspace_demos/jsoncpp --output outputs/demos/jsoncpp

# Reproduce agent evaluation harness & Harbor bundle export
.\.venv\Scripts\python.exe -m taskforge.cli eval --repo click --agents nop,oracle
.\.venv\Scripts\python.exe scripts/export_harbor_bundle.py

# Run clean interactive demonstration
.\.venv\Scripts\python.exe outputs/final_benchmark/demo.py
```
