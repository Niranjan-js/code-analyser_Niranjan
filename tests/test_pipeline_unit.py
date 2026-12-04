"""
tests/test_pipeline_unit.py
============================
Comprehensive unit & integration tests for NIRAN TASKFORGE AI.
Zero skipped/fake placeholder tests — every assertion tests real logic.
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from taskforge.harbor_engine.harbor_runner import HarborRunner
from taskforge.harbor_engine.package_builder import HarborPackageBuilder
from taskforge.repository_intelligence.architecture_adapter import ArchitectureAdapter
from taskforge.repository_intelligence.ast_analyzer import ASTAnalyzer
from taskforge.repository_intelligence.dependency_analyzer import DependencyAnalyzer
from taskforge.repository_intelligence.repo_adapters import (
    ClickRepositoryAdapter,
    JsonCppRepositoryAdapter,
    ZodRepositoryAdapter,
    get_repository_adapter,
)
from taskforge.task_generation.novelty_checker import NoveltyChecker
from taskforge.task_generation.task_spec import TaskSpec
from taskforge.task_generation.task_validator import TaskValidationError, TaskValidator
from taskforge.testing_engine.feature_test_generator import (
    FeatureTestGenerator,
    get_feature_test_names,
)
from taskforge.testing_engine.mutation_tester import MutationTester
from taskforge.testing_engine.regression_runner import RegressionRunner
from taskforge.utils.tooling import find_tool, run_git


# ===========================================================================
# Repo Adapters
# ===========================================================================


class TestRepositoryAdapters:
    def test_approved_adapters_registered(self):
        click_ad = get_repository_adapter("click")
        zod_ad = get_repository_adapter("zod")
        cpp_ad = get_repository_adapter("jsoncpp")

        assert click_ad.metadata.supported is True
        assert click_ad.metadata.language == "python"
        assert zod_ad.metadata.supported is True
        assert zod_ad.metadata.language == "typescript"
        assert cpp_ad.metadata.supported is True
        assert cpp_ad.metadata.language == "cpp"

    def test_unknown_adapter_and_multilang_discovery_and_parsers(self, tmp_path):
        with pytest.raises(ValueError):
            get_repository_adapter("unknown_repo")

        # Zod TypeScript discovery & Vitest summary parsing
        zod_root = tmp_path / "zod_sample"
        (zod_root / "src" / "__tests__").mkdir(parents=True)
        (zod_root / "src" / "types.ts").write_text("export class ZodType {}\n", encoding="utf-8")
        (zod_root / "src" / "types.d.ts").write_text("export declare class ZodType {}\n", encoding="utf-8")
        (zod_root / "src" / "__tests__" / "types.test.ts").write_text("test('ok', () => {})\n", encoding="utf-8")
        zod_ad = get_repository_adapter("zod")
        assert [p.name for p in zod_ad.discover_source_files(zod_root)] == ["types.ts"]
        assert [p.name for p in zod_ad.discover_test_files(zod_root)] == ["types.test.ts"]

        vit_sum = ZodRepositoryAdapter.parse_vitest_summary(
            " Test Files  12 passed (12)\n      Tests  245 passed | 2 skipped (247)\n", 0
        )
        assert vit_sum["passed"] == 245
        assert vit_sum["skipped"] == 2
        assert vit_sum["test_files_passed"] == 12

        # JsonCpp C++ discovery & CTest summary parsing
        cpp_root = tmp_path / "cpp_sample"
        (cpp_root / "include" / "json").mkdir(parents=True)
        (cpp_root / "src" / "lib_json").mkdir(parents=True)
        (cpp_root / "src" / "test_lib_json").mkdir(parents=True)
        (cpp_root / "include" / "json" / "value.h").write_text("class Value {};\n", encoding="utf-8")
        (cpp_root / "src" / "lib_json" / "json_value.cpp").write_text("int ok() { return 1; }\n", encoding="utf-8")
        (cpp_root / "src" / "test_lib_json" / "main.cpp").write_text("int main() { return 0; }\n", encoding="utf-8")
        cpp_ad = get_repository_adapter("jsoncpp")
        assert {p.name for p in cpp_ad.discover_source_files(cpp_root)} == {"value.h", "json_value.cpp"}
        assert [p.name for p in cpp_ad.discover_test_files(cpp_root)] == ["main.cpp"]

        ctest_out = (
            "1/2 Test #1: jsoncpp_test .....................   Passed    0.18 sec\n"
            "2/2 Test #2: jsontestrunner_check .............   Passed    0.11 sec\n"
            "100% tests passed, 0 tests failed out of 2\n"
            "Total Test time (real) =   0.31 sec\n"
        )
        ct_sum = JsonCppRepositoryAdapter.parse_ctest_summary(ctest_out, 0)
        assert ct_sum["passed"] == 2
        assert ct_sum["failed"] == 0
        assert ct_sum["total_tests"] == 2
        assert len(ct_sum["tests"]) == 2
        # CMake 4.x "100% tests passed out of N" format without explicit "0 tests failed"
        ct_v4 = JsonCppRepositoryAdapter.parse_ctest_summary("100% tests passed out of 3\n", 0)
        assert ct_v4["passed"] == 3 and ct_v4["failed"] == 0 and ct_v4["total_tests"] == 3

    def test_parse_pytest_summary_counts(self):
        out = "2350 passed, 108 skipped, 31000 deselected, 1 xfailed in 17.17s\n"
        summary = ClickRepositoryAdapter.parse_pytest_summary(out, 0)
        assert summary["passed"] == 2350
        assert summary["skipped"] == 108
        assert summary["xfailed"] == 1
        assert summary["failed"] == 0


# ===========================================================================
# AST & Dependency & Architecture IR
# ===========================================================================


class TestASTAndDependencies:
    def test_src_layout_and_testing_py_not_misclassified(self, tmp_path):
        src_pkg = tmp_path / "src" / "click"
        tests_dir = tmp_path / "tests"
        src_pkg.mkdir(parents=True)
        tests_dir.mkdir()

        (src_pkg / "__init__.py").write_text("from .core import Command as Command\n", encoding="utf-8")
        (src_pkg / "core.py").write_text(
            textwrap.dedent("""\
                import typing as t
                from .testing import CliRunner

                if t.TYPE_CHECKING:
                    from .unused_type_mod import OnlyType

                class Command:
                    def invoke(self, ctx):
                        if ctx:
                            return 1
                        return 0
            """),
            encoding="utf-8",
        )
        (src_pkg / "testing.py").write_text("class CliRunner:\n    pass\n", encoding="utf-8")
        (tests_dir / "test_core.py").write_text(
            "from click.core import Command\ndef test_cmd():\n    assert Command\n",
            encoding="utf-8",
        )

        ast_rep = ASTAnalyzer(tmp_path, tmp_path).analyze()
        mod_names = {m.module_name for m in ast_rep.modules}
        # click.testing MUST be classified as production module, NOT excluded as a test file!
        assert mod_names == {"click", "click.core", "click.testing"}
        assert "click.core.Command" in ast_rep.extension_points

        core_mod = next(m for m in ast_rep.modules if m.module_name == "click.core")
        assert "click.testing" in core_mod.imports
        assert "click.unused_type_mod" not in core_mod.imports
        assert "click.unused_type_mod" in core_mod.type_imports

        dep_rep = DependencyAnalyzer(tmp_path).analyze(ast_rep)
        assert ("click.core", "click.testing") in dep_rep.edges
        assert ("click", "click.core") in dep_rep.edges
        assert dep_rep.cycles == []

        ir = ArchitectureAdapter(tmp_path, "click", "a" * 40).build_ir(ast_rep, dep_rep)
        core_node = next(n for n in ir.nodes if n.id == "click.core")
        assert core_node.extension_point is True
        mermaid = (tmp_path / "architecture_mermaid.md").read_text(encoding="utf-8")
        assert "click_core" in mermaid

    def test_detects_real_dependency_cycle(self, tmp_path):
        pkg = tmp_path / "src" / "pkg"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "a.py").write_text("from . import b\n", encoding="utf-8")
        (pkg / "b.py").write_text("from . import a\n", encoding="utf-8")

        ast_rep = ASTAnalyzer(tmp_path, tmp_path).analyze()
        dep_rep = DependencyAnalyzer(tmp_path).analyze(ast_rep)
        assert len(dep_rep.cycles) == 1
        assert dep_rep.cycles[0].cycle == ["pkg.a", "pkg.b"]

    def test_typescript_and_cpp_ast_and_dependency_analysis(self, tmp_path):
        # TypeScript (Zod-style) AST + relative import graph + extension points
        ts_repo = tmp_path / "ts_repo"
        (ts_repo / "src" / "helpers").mkdir(parents=True)
        (ts_repo / "src" / "__tests__").mkdir(parents=True)
        (ts_repo / "package.json").write_text('{"name": "zod-mini"}\n', encoding="utf-8")
        (ts_repo / "src" / "types.ts").write_text(
            "export abstract class ZodType {\n  abstract _parse(v: unknown): unknown;\n}\n"
            "export class ZodString extends ZodType {\n  _parse(v: unknown) { return v; }\n}\n",
            encoding="utf-8",
        )
        (ts_repo / "src" / "helpers" / "util.ts").write_text(
            'import { ZodType } from "../types";\nexport function checkVal(x: unknown) { if (x) return 1; return 0; }\n',
            encoding="utf-8",
        )
        (ts_repo / "src" / "__tests__" / "types.test.ts").write_text(
            'import { ZodType } from "../types";\n', encoding="utf-8"
        )
        ts_ws = tmp_path / "ws_ts"
        ts_ws.mkdir()
        ts_ast = ASTAnalyzer(ts_repo, ts_ws).analyze()
        ts_dep = DependencyAnalyzer(ts_ws).analyze(ts_ast)
        assert {m.module_name for m in ts_ast.modules} == {"types", "helpers.util"}
        assert ("helpers.util", "types") in ts_dep.edges
        assert "types.ZodType" in ts_ast.extension_points

        # C++ (JsonCpp-style) AST + #include graph + extension points
        cpp_repo = tmp_path / "cpp_repo"
        (cpp_repo / "include" / "json").mkdir(parents=True)
        (cpp_repo / "src" / "lib_json").mkdir(parents=True)
        (cpp_repo / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.10)\nproject(jsoncpp)\n", encoding="utf-8")
        (cpp_repo / "include" / "json" / "reader.h").write_text(
            "class CharReader {\npublic:\n  virtual bool parse(const char* b) = 0;\n};\n",
            encoding="utf-8",
        )
        (cpp_repo / "src" / "lib_json" / "json_reader.cpp").write_text(
            '#include "json/reader.h"\nbool readDoc(CharReader* r) { return r != nullptr; }\n',
            encoding="utf-8",
        )
        cpp_ws = tmp_path / "ws_cpp"
        cpp_ws.mkdir()
        cpp_ast = ASTAnalyzer(cpp_repo, cpp_ws).analyze()
        cpp_dep = DependencyAnalyzer(cpp_ws).analyze(cpp_ast)
        assert {"include.json.reader", "src.lib_json.json_reader"} <= {m.module_name for m in cpp_ast.modules}
        assert ("src.lib_json.json_reader", "include.json.reader") in cpp_dep.edges
        assert "include.json.reader.CharReader" in cpp_ast.extension_points


# ===========================================================================
# Zero-False-Positive Novelty Checker & Task Validator
# ===========================================================================


class TestNoveltyAndValidation:
    def test_rejects_when_keyword_or_symbol_or_signature_exists(self, tmp_path):
        src = tmp_path / "src" / "click"
        src.mkdir(parents=True)
        (src / "core.py").write_text(
            textwrap.dedent("""\
                class Command:
                    def invoke(self, ctx):
                        pass

                class Context:
                    def __init__(self, token_normalize_func=None):
                        self.token_normalize_func = token_normalize_func
            """),
            encoding="utf-8",
        )
        checker = NoveltyChecker(tmp_path)

        # Case 1: Existing parameter signature -> MUST reject (no 2/3 confidence bypass!)
        res_sig = checker.check(
            task_id="CLICK-X",
            feature_keywords=["brand_new_kw"],
            feature_symbols=["BrandNewClass"],
            test_names=["test_brand_new"],
            target_signatures=[("Context", "token_normalize_func")],
        )
        assert res_sig.is_novel is False
        assert res_sig.confidence == 0.0

        # Case 2: Existing symbol -> MUST reject
        res_sym = checker.check(
            task_id="CLICK-Y",
            feature_keywords=["brand_new_kw"],
            feature_symbols=["Command"],
            test_names=["test_brand_new"],
        )
        assert res_sym.is_novel is False

        # Case 3: Existing keyword -> MUST reject
        res_kw = checker.check(
            task_id="CLICK-Z",
            feature_keywords=["token_normalize_func"],
            feature_symbols=["BrandNewClass"],
            test_names=["test_brand_new"],
        )
        assert res_kw.is_novel is False

        # Case 4: Genuinely absent feature -> MUST accept with confidence 1.0
        res_ok = checker.check(
            task_id="CLICK-001",
            feature_keywords=["PrecedenceProfile"],
            feature_symbols=["PrecedenceProfile"],
            test_names=["test_precedence_profile"],
            target_modules=["src/click/precedence.py"],
            target_signatures=[("Context", "precedence_profile")],
        )
        assert res_ok.is_novel is True
        assert res_ok.confidence == 1.0

    def test_validator_rejects_duplicate_extension_point(self):
        def make(tid, area, ext):
            return TaskSpec(
                task_id=tid,
                title="Valid Feature Title",
                description="D" * 60,
                feature_area=area,
                extension_point=ext,
                acceptance_criteria=["ac1"],
                test_strategy="pytest",
                novelty_evidence=["absent"],
                difficulty="medium",
                estimated_loc=80,
                base_commit="a" * 40,
                repo_url="https://github.com/pallets/click.git",
                fail_to_pass_tests=["test_x"],
                pass_to_pass_tests=[],
            )

        with pytest.raises(TaskValidationError, match="Duplicate extension_point"):
            TaskValidator().validate_all([
                make("CLICK-001", "area-a", "click.core.Option"),
                make("CLICK-002", "area-b", "click.core.Option"),
            ])


# ===========================================================================
# Harbor Package Builder & Real Harbor 0.25.0 Schema / Lint Verification
# ===========================================================================


class TestHarborPackaging:
    def test_builds_harbor_025_compliant_package(self, tmp_path):
        patch_file = tmp_path / "CLICK-001.patch"
        patch_file.write_text("--- a/x.py\n+++ b/x.py\n", encoding="utf-8")
        feat_file = tmp_path / "test_click_001_feature.py"
        feat_file.write_text("def test_alpha():\n    assert True\n", encoding="utf-8")

        spec = TaskSpec(
            task_id="CLICK-001",
            title="Env Precedence Profiles",
            description="D" * 60,
            feature_area="option / envvar",
            extension_point="click.core.Option",
            acceptance_criteria=["c1"],
            test_strategy="pytest",
            novelty_evidence=["absent"],
            difficulty="medium",
            estimated_loc=80,
            base_commit="c" * 40,
            repo_url="https://github.com/pallets/click.git",
            fail_to_pass_tests=["test_alpha"],
            pass_to_pass_tests=["tests/test_basic.py::test_hello"],
        )

        builder = HarborPackageBuilder(tmp_path / "packages")
        pkgs = builder.build_all(
            tasks=[spec],
            patches={"CLICK-001": patch_file},
            feature_tests={"CLICK-001": feat_file},
            pass_to_pass_tests={"CLICK-001": ["tests/test_basic.py::test_hello"]},
        )
        pkg = pkgs["CLICK-001"]

        assert (pkg / "task.toml").exists()
        assert (pkg / "instruction.md").exists()
        assert (pkg / "solution" / "reference.patch").exists()
        assert (pkg / "solution" / "solve.sh").exists()
        assert (pkg / "tests" / "test.sh").exists()
        assert (pkg / "tests" / "test_runner.sh").exists()
        assert (pkg / "tests" / "fail_to_pass.json").exists()
        assert (pkg / "tests" / "pass_to_pass.json").exists()
        assert (pkg / "environment" / "Dockerfile").exists()

        # Verify LF line endings on shell scripts & Dockerfile
        assert b"\r\n" not in (pkg / "tests" / "test.sh").read_bytes()
        assert b"\r\n" not in (pkg / "solution" / "solve.sh").read_bytes()
        assert "/logs/verifier/reward.txt" in (pkg / "tests" / "test.sh").read_text(encoding="utf-8")

        # Validate with real Harbor 0.25.0 Task + lint_task if installed
        runner = HarborRunner(tmp_path / "harbor_out")
        checks = runner.lint_and_validate_schemas(pkgs)
        chk = checks["CLICK-001"]
        if chk.harbor_installed:
            assert chk.schema_valid is True, f"Harbor Task() failed: {chk.error}"
            assert chk.lint_findings == [], f"Unexpected Harbor lint findings: {chk.lint_findings}"
            # Also verify non-default rules (unpinned-image, root-agent) pass cleanly
            from harbor.lint import lint_task
            from harbor.lint.models import LintRule

            all_non_shared = lint_task(pkg, selected_rules=set(LintRule) - {LintRule.SHARED_VERIFIER})
            assert all_non_shared == [], f"Strict ALL-rule Harbor lint findings: {all_non_shared}"

    def test_feature_test_names_sync(self, tmp_path):
        spec = TaskSpec(
            task_id="CLICK-004",
            title="Argument Normalizers",
            description="D" * 60,
            feature_area="normalizer",
            extension_point="click.core.Parameter",
            acceptance_criteria=["c1"],
            test_strategy="pytest",
            novelty_evidence=["absent"],
            difficulty="easy",
            estimated_loc=80,
            base_commit="d" * 40,
            repo_url="https://github.com/pallets/click.git",
            fail_to_pass_tests=get_feature_test_names("CLICK-004"),
            pass_to_pass_tests=[],
        )
        assert len(spec.fail_to_pass_tests) == 4
        files = FeatureTestGenerator(tmp_path).generate_all([spec])
        content = files["CLICK-004"].read_text(encoding="utf-8")
        for fn in spec.fail_to_pass_tests:
            assert f"def {fn}(" in content


# ===========================================================================
# Live Worktree NOP / ORACLE / Mutation Engine Verification on Local Mini Repo
# ===========================================================================


class TestWorktreeNopOracleMutation:
    def test_regression_and_mutation_reject_untested_and_kill_mutants(self, tmp_path):
        if find_tool("git") is None:
            pytest.skip("git executable unavailable")

        repo = tmp_path / "mini_repo"
        src_pkg = repo / "src" / "mini"
        tests_dir = repo / "tests"
        src_pkg.mkdir(parents=True)
        tests_dir.mkdir()
        (src_pkg / "__init__.py").write_text("", encoding="utf-8")
        (src_pkg / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        (tests_dir / "test_calc.py").write_text(
            "from mini.calc import add\ndef test_add():\n    assert add(2, 3) == 5\n",
            encoding="utf-8",
        )
        run_git(["init"], cwd=repo, check=True)
        run_git(["config", "user.email", "test@example.com"], cwd=repo, check=True)
        run_git(["config", "user.name", "Test"], cwd=repo, check=True)
        run_git(["add", "-A"], cwd=repo, check=True)
        run_git(["commit", "-m", "init"], cwd=repo, check=True)

        # Create a real feature patch adding src/mini/mul.py
        (src_pkg / "mul.py").write_text("def mul(a, b):\n    return a * b\n", encoding="utf-8")
        run_git(["add", "src/mini/mul.py"], cwd=repo, check=True)
        diff = run_git(["diff", "--cached"], cwd=repo, check=True).stdout
        run_git(["reset", "--hard", "HEAD"], cwd=repo, check=True)
        (src_pkg / "mul.py").unlink(missing_ok=True)

        patch_path = tmp_path / "MINI-001.patch"
        patch_path.write_bytes(diff.replace("\r\n", "\n").encode("utf-8"))

        feat_test = tmp_path / "test_mini_feature.py"
        feat_test.write_text(
            "from mini.mul import mul\ndef test_mul():\n    assert mul(3, 4) == 12\n",
            encoding="utf-8",
        )

        runner = RegressionRunner(repo, tmp_path, python_exe=Path(sys.executable))
        res = runner.verify_nop_and_oracle(
            {"MINI-001": (patch_path, feat_test)},
            {"MINI-001": ["tests/test_calc.py::test_add"]},
        )
        assert res["MINI-001"].nop_verified is True
        assert res["MINI-001"].oracle_verified is True
        assert res["MINI-001"].oracle_passed_count == 1

        mut = MutationTester(repo, tmp_path, python_exe=Path(sys.executable))
        mut_res = mut.test_patch("MINI-001", patch_path, feat_test, "src/mini/mul.py")
        assert mut_res.unmutated_passed is True
        assert mut_res.mutants_generated == 1
        assert mut_res.mutants_killed == 1
        assert mut_res.mutation_score == 1.0


class TestBugFixRegressions:
    def test_harbor_test_sh_preserves_spaces_in_pass_to_pass_ids(self, tmp_path):
        patch_file = tmp_path / "CLICK-099.patch"
        patch_file.write_text("--- a/x.py\n+++ b/x.py\n", encoding="utf-8")
        feat_file = tmp_path / "test_feature.py"
        feat_file.write_text("def test_alpha():\n    assert True\n", encoding="utf-8")

        spaced_node_id = "tests/test_formatting.py::test_wrap_text[2-a b-expect2]"
        spec = TaskSpec(
            task_id="CLICK-099",
            title="Spaced Node ID Regression",
            description="D" * 60,
            feature_area="formatting",
            extension_point="click.core.Parameter",
            acceptance_criteria=["c1"],
            test_strategy="pytest",
            novelty_evidence=["absent"],
            difficulty="easy",
            estimated_loc=40,
            base_commit="e" * 40,
            repo_url="https://github.com/pallets/click.git",
            fail_to_pass_tests=["test_alpha"],
            pass_to_pass_tests=[spaced_node_id],
        )
        builder = HarborPackageBuilder(tmp_path / "pkgs")
        pkgs = builder.build_all(
            tasks=[spec],
            patches={"CLICK-099": patch_file},
            feature_tests={"CLICK-099": feat_file},
            pass_to_pass_tests={"CLICK-099": [spaced_node_id]},
        )
        test_sh = (pkgs["CLICK-099"] / "tests" / "test.sh").read_text(encoding="utf-8")
        assert "$P2P_ARGS" not in test_sh
        assert "subprocess.call" in test_sh

        # Verify that the exact JSON argv loading preserves node IDs with spaces as single elements
        p2p_path = pkgs["CLICK-099"] / "tests" / "pass_to_pass.json"
        loaded = json.loads(p2p_path.read_text(encoding="utf-8"))
        assert loaded == [spaced_node_id]

    def test_ast_dedup_nested_structs_and_archify_multi_repo(self, tmp_path):
        from taskforge.archify_engine.engine import ArchifyEngine
        from taskforge.repository_intelligence.architecture_adapter import mermaid_node_id
        from taskforge.repository_intelligence.git_analyzer import GitBaseline
        from taskforge.repository_intelligence.intelligence_report import IntelligenceReport

        assert mermaid_node_id("helpers.zod-core") == "mod_helpers_zod_core"

        # 1) Nested duplicate struct names in same C++ file must not emit duplicate extension points
        cpp_repo = tmp_path / "cpp_dup"
        (cpp_repo / "include" / "json").mkdir(parents=True)
        (cpp_repo / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.10)\n", encoding="utf-8")
        (cpp_repo / "include" / "json" / "reader.h").write_text(
            "class Reader {\npublic:\n  struct StructuredError { virtual bool parse() { return true; } };\n};\n"
            "class CharReader {\npublic:\n  struct StructuredError { virtual bool parse() { return false; } };\n};\n",
            encoding="utf-8",
        )
        cpp_ws = tmp_path / "ws_dup"
        cpp_ws.mkdir()
        cpp_ast = ASTAnalyzer(cpp_repo, cpp_ws).analyze()
        qnames = [ep.qualified_name for ep in cpp_ast.extension_point_details]
        assert len(qnames) == len(set(qnames)), f"Duplicate extension points found: {qnames}"

        # 2) ArchifyEngine on a non-Click TS repo must not emit Click subgraphs or parser traces
        ts_repo = tmp_path / "ts_arch"
        (ts_repo / "src").mkdir(parents=True)
        (ts_repo / "package.json").write_text('{"name": "zod-mini"}\n', encoding="utf-8")
        (ts_repo / "src" / "index.ts").write_text('export * from "./zod-core";\n', encoding="utf-8")
        (ts_repo / "src" / "zod-core.ts").write_text(
            "export class ZodType {\n  _parse(v: unknown) { return v; }\n}\n",
            encoding="utf-8",
        )
        ws = tmp_path / "ws_arch"
        ws.mkdir()
        ast_rep = ASTAnalyzer(ts_repo, ws).analyze()
        dep_rep = DependencyAnalyzer(ws).analyze(ast_rep)
        ir = ArchitectureAdapter(ws, "zod", "b" * 40).build_ir(ast_rep, dep_rep)
        baseline = GitBaseline(
            repo_name="zod",
            repo_url="https://github.com/colinhacks/zod.git",
            tag="v3.24.2",
            full_sha="b" * 40,
            repo_path=ts_repo,
            python_exe=Path(sys.executable),
            is_clean=True,
            baseline_tests_passed=True,
        )
        intel = IntelligenceReport(baseline=baseline, ast_report=ast_rep, dep_report=dep_rep, arch_ir=ir)
        proj = tmp_path / "proj_out"
        out = proj / "outputs"
        artifacts = ArchifyEngine(proj, out).generate(intel)

        hi_md = artifacts.high_level_diagram.read_text(encoding="utf-8")
        df_md = artifacts.data_flow_diagram.read_text(encoding="utf-8")
        assert "click.core" not in hi_md
        assert "src/click/parser.py" not in df_md
        assert "mod_zod_core" in hi_md
        assert "ZodType" in df_md

    def test_pipeline_html_report_escapes_html_entities(self, tmp_path):
        from taskforge.pipeline import TaskForgePipeline

        pipe = TaskForgePipeline(
            workspace=tmp_path / "ws",
            output_dir=tmp_path / "out",
            project_root=tmp_path,
        )
        out_html = tmp_path / "report.html"
        report = {
            "repo_url": "https://example.com/<bad>",
            "tag": "1.0",
            "base_commit": "a" * 40,
            "baseline_test_summary": {"passed": 10},
            "tasks": [
                {
                    "task_id": "T-1",
                    "title": 'Title <script>alert("xss")</script>',
                    "extension_point": "pkg.<mod>",
                }
            ],
            "local_worktree_nop_oracle": {"T-1": {"nop_verified": True, "oracle_verified": True}},
            "patch_validation": {"T-1": {"regression_safe": True}},
            "mutation_testing": {"T-1": {"score": 1.0}},
            "harbor_schema_lint": {"T-1": {"schema_valid": True}},
            "harbor_docker_validation": {"executed": False},
            "pipeline_warnings": ['Warn <img src=x onerror=alert(1)>'],
            "pipeline_errors": [],
        }
        pipe._generate_html_report(report, out_html)
        rendered = out_html.read_text(encoding="utf-8")
        assert "<script>" not in rendered
        assert "<img " not in rendered
        assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in rendered
        assert "&lt;img src=x onerror=alert(1)&gt;" in rendered
