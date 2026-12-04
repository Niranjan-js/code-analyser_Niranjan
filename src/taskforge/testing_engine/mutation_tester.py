"""
mutation_tester.py
==================
Genuine worktree-isolated mutation testing across Python, TypeScript, and C++.

Guarantees:
  1. Runs inside an isolated git worktree with the reference patch ACTUALLY APPLIED.
  2. Verifies FIRST that the UNMUTATED patched code passes 100% of the feature tests.
  3. Applies typed mutation operators (`return_none`/`return_false`, `suppress_raise`,
     `negate_bool`, `invert_eq`/`invert_neq`/`invert_not_in`, `flip_boundary`),
     capturing file, line, operator, before/after snippets, exit code, and killing test.
"""

from __future__ import annotations

import ast
import logging
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from taskforge.repository_intelligence.repo_adapters import (
    JsonCppRepositoryAdapter,
    ZodRepositoryAdapter,
    compile_and_run_cpp_feature_test,
    ensure_worktree_dependencies,
)
from taskforge.utils.tooling import run_git

logger = logging.getLogger(__name__)


@dataclass
class MutationResult:
    task_id: str
    unmutated_passed: bool
    mutants_generated: int
    mutants_killed: int
    mutants_survived: int
    mutation_score: float
    details: list[dict]


class MutationTester:
    """Runs real worktree-isolated mutation testing on patched feature implementations."""

    def __init__(
        self,
        repo_path: Path,
        workspace: Path,
        python_exe: Path | None = None,
        language: str = "python",
    ) -> None:
        self.repo_path = Path(repo_path).resolve()
        self.workspace = Path(workspace).resolve()
        self.python_exe = Path(python_exe) if python_exe else Path(sys.executable)
        self.language = language

    def _run_feature_tests(self, wt_dir: Path, feature_test_path: Path) -> tuple[int, str]:
        if self.language == "typescript":
            ensure_worktree_dependencies(self.repo_path, wt_dir)
            tmp_rel = f"src/__tests__/__tf_mut_{feature_test_path.name}"
            if not tmp_rel.endswith(".test.ts"):
                tmp_rel = tmp_rel.rsplit(".", 1)[0] + ".test.ts"
            tmp_test = wt_dir / tmp_rel
            tmp_test.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(feature_test_path, tmp_test)
            try:
                passed, summary = ZodRepositoryAdapter().run_test_suite(wt_dir, test_targets=[tmp_rel])
                return (0 if passed else 1), summary.get("output_tail", "")
            finally:
                tmp_test.unlink(missing_ok=True)
        if self.language == "cpp":
            ad = JsonCppRepositoryAdapter()
            ad.install(wt_dir, targets=["jsoncpp_static"], configure_tests=False)
            build_dir = ad.build_dir_for(wt_dir)
            exe_path = build_dir / ("tf_mut_feat.exe" if os.name == "nt" else "tf_mut_feat")
            compile_rc, compile_out = compile_and_run_cpp_feature_test(
                repo_dir=wt_dir,
                build_dir=build_dir,
                feature_cpp=feature_test_path,
                out_exe=exe_path,
            )
            return compile_rc, compile_out

        env = os.environ.copy()
        src_dir = wt_dir / "src"
        if src_dir.exists():
            env["PYTHONPATH"] = (
                f"{src_dir}{os.pathsep}{env['PYTHONPATH']}"
                if env.get("PYTHONPATH")
                else str(src_dir)
            )
        res = subprocess.run(
            [str(self.python_exe), "-m", "pytest", str(feature_test_path), "-q", "--tb=short", "--no-header"],
            cwd=str(wt_dir),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return res.returncode, (res.stdout or "") + "\n" + (res.stderr or "")

    @staticmethod
    def _extract_killing_test(output: str) -> str:
        for line in output.splitlines():
            s = line.strip()
            if s.startswith("FAILED "):
                node = s.removeprefix("FAILED ").split(" - ", 1)[0].strip()
                if "::" in node:
                    fpart, tpart = node.split("::", 1)
                    return f"{Path(fpart).name}::{tpart}"
                return node
            if s.startswith("FAIL "):
                return s.removeprefix("FAIL ").strip()
            if "Test #" in s and "Failed" in s:
                return s
        for line in output.splitlines():
            s = line.strip()
            if "AssertionError" in s or "TypeError" in s or "AttributeError" in s or "error:" in s.lower():
                return s[:120]
        return ""

    def test_patch(
        self,
        task_id: str,
        patch_path: Path,
        feature_test_path: Path,
        target_rel_path: str,
    ) -> MutationResult:
        wt_dir = self.workspace / f"worktree_mut_{task_id}"
        if wt_dir.exists():
            shutil.rmtree(str(wt_dir), ignore_errors=True)
            run_git(["worktree", "prune"], cwd=self.repo_path)

        wt = run_git(["worktree", "add", "--detach", str(wt_dir), "HEAD"], cwd=self.repo_path)
        if wt.returncode != 0:
            raise RuntimeError(f"Failed creating mutation worktree: {wt.stderr}")

        try:
            run_git(["apply", str(patch_path)], cwd=wt_dir, check=True)
            impl_path = wt_dir / target_rel_path
            if not impl_path.exists():
                raise FileNotFoundError(f"Target file {target_rel_path} missing after applying patch.")

            # Gate 1: unmutated patched implementation MUST PASS all feature tests first!
            base_rc, base_out = self._run_feature_tests(wt_dir, feature_test_path)
            if base_rc != 0:
                logger.error(
                    "[MutationTester] %s unmutated patch FAILED feature tests — aborting mutation check:\n%s",
                    task_id, base_out[-800:],
                )
                return MutationResult(
                    task_id=task_id,
                    unmutated_passed=False,
                    mutants_generated=0,
                    mutants_killed=0,
                    mutants_survived=0,
                    mutation_score=0.0,
                    details=[{"error": "Unmutated patch failed feature tests"}],
                )

            source = impl_path.read_text(encoding="utf-8", errors="replace")
            mutants = (
                self._generate_mutants(source)
                if self.language == "python"
                else self._generate_c_like_mutants(source)
            )
            details: list[dict] = []
            killed = 0

            for i, m in enumerate(mutants):
                impl_path.write_text(m["code"], encoding="utf-8")
                rc, out = self._run_feature_tests(wt_dir, feature_test_path)
                impl_path.write_text(source, encoding="utf-8")

                is_killed = rc != 0
                if is_killed:
                    killed += 1
                killing_test = self._extract_killing_test(out) if is_killed else ""
                details.append({
                    "mutant_id": f"{task_id}-M{i + 1:02d}",
                    "index": i,
                    "file": target_rel_path,
                    "line": m["line"],
                    "operator": m["operator"],
                    "before_snippet": m["before"],
                    "after_snippet": m["after"],
                    "description": m["description"],
                    "killed": is_killed,
                    "status": "KILLED" if is_killed else "SURVIVED",
                    "returncode": rc,
                    "killing_test": killing_test,
                })
                logger.info(
                    "[MutationTester] %s %s (%s @ line %d): %s",
                    task_id, f"M{i + 1:02d}", m["operator"], m["line"],
                    f"KILLED by {killing_test}" if is_killed else "SURVIVED",
                )

            total = len(mutants)
            score = killed / total if total > 0 else 0.0
            return MutationResult(
                task_id=task_id,
                unmutated_passed=True,
                mutants_generated=total,
                mutants_killed=killed,
                mutants_survived=total - killed,
                mutation_score=round(score, 3),
                details=details,
            )
        finally:
            run_git(["worktree", "remove", "--force", str(wt_dir)], cwd=self.repo_path)
            if wt_dir.exists():
                shutil.rmtree(str(wt_dir), ignore_errors=True)
            run_git(["worktree", "prune"], cwd=self.repo_path)

    def _generate_mutants(self, source: str) -> list[dict]:
        mutants: list[dict] = []
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return mutants

        lines = source.splitlines(keepends=True)

        skip_funcs = {"__repr__", "__str__"}
        ignored_lines: set[int] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in skip_funcs:
                for ln in range(node.lineno, getattr(node, "end_lineno", node.lineno) + 1):
                    ignored_lines.add(ln)

        def _try_add(operator: str, lineno: int, before: str, after: str, desc: str, mutant_lines: list[str]) -> None:
            candidate = "".join(mutant_lines)
            try:
                ast.parse(candidate)
            except SyntaxError:
                return
            mutants.append({
                "operator": operator,
                "line": lineno,
                "before": before.strip(),
                "after": after.strip(),
                "description": desc,
                "code": candidate,
            })

        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Return)
                and node.value is not None
                and node.lineno not in ignored_lines
            ):
                if not (isinstance(node.value, ast.Constant) and node.value.value is None):
                    start = node.lineno - 1
                    end = getattr(node, "end_lineno", node.lineno)
                    orig = lines[start]
                    indent = len(orig) - len(orig.lstrip())
                    new_line = " " * indent + "return None\n"
                    mutated = lines.copy()
                    mutated[start:end] = [new_line]
                    _try_add("return_none", node.lineno, orig, new_line, f"return None @ line {node.lineno}", mutated)

            elif (
                isinstance(node, ast.Raise)
                and node.lineno not in ignored_lines
            ):
                start = node.lineno - 1
                end = getattr(node, "end_lineno", node.lineno)
                orig = lines[start]
                indent = len(orig) - len(orig.lstrip())
                new_line = " " * indent + "pass\n"
                mutated = lines.copy()
                mutated[start:end] = [new_line]
                _try_add("suppress_raise", node.lineno, orig, new_line, f"suppress raise @ line {node.lineno}", mutated)

            elif (
                isinstance(node, ast.Compare)
                and len(node.ops) == 1
                and node.lineno not in ignored_lines
                and getattr(node, "end_lineno", node.lineno) == node.lineno
            ):
                start = node.lineno - 1
                orig = lines[start]
                op = node.ops[0]
                replacements = [
                    (ast.NotIn, " not in ", " in ", "invert_not_in", "invert 'not in'"),
                    (ast.In, " in ", " not in ", "invert_in", "invert 'in'"),
                    (ast.Eq, " == ", " != ", "invert_eq", "invert '=='"),
                    (ast.NotEq, " != ", " == ", "invert_neq", "invert '!='"),
                    (ast.GtE, " >= ", " > ", "flip_boundary_gte", "flip '>=' to '>'"),
                    (ast.LtE, " <= ", " < ", "flip_boundary_lte", "flip '<=' to '<'"),
                ]
                for ast_op, old_s, new_s, op_name, label in replacements:
                    if isinstance(op, ast_op) and old_s in orig:
                        mutated = lines.copy()
                        new_line = orig.replace(old_s, new_s, 1)
                        mutated[start] = new_line
                        _try_add(op_name, node.lineno, orig, new_line, f"{label} @ line {node.lineno}", mutated)
                        break

            elif (
                isinstance(node, ast.If)
                and node.lineno not in ignored_lines
                and isinstance(node.test, ast.UnaryOp)
                and isinstance(node.test.op, ast.Not)
            ):
                start = node.lineno - 1
                orig = lines[start]
                if "if not " in orig:
                    mutated = lines.copy()
                    new_line = orig.replace("if not ", "if ", 1)
                    mutated[start] = new_line
                    _try_add("negate_bool", node.lineno, orig, new_line, f"negate 'if not' @ line {node.lineno}", mutated)

            if len(mutants) >= 8:
                break

        return mutants[:8]

    def _generate_c_like_mutants(self, source: str) -> list[dict]:
        """Generate semantic line-level mutants for TypeScript and C++ files."""
        mutants: list[dict] = []
        lines = source.splitlines(keepends=True)
        patterns = [
            ("invert_strict_eq", r" === ", " !== ", "replace '===' with '!=='"),
            ("invert_eq", r" == ", " != ", "replace '==' with '!='"),
            ("invert_neq", r" !== ", " === ", "replace '!==' with '==='"),
            ("invert_c_neq", r" != ", " == ", "replace '!=' with '=='"),
            ("flip_boundary_gte", r" >= ", " > ", "replace '>=' with '>'"),
            ("flip_boundary_lte", r" <= ", " < ", "replace '<=' with '<'"),
            ("invert_if_lt", r"^(\s*if\s*\([^;\n]*?\s)<\s", r"\1>= ", "replace '<' with '>=' in if condition"),
            ("flip_gt_zero_if", r"^(\s*if\s*\([^;\n]*?\s)>\s*0\b", r"\1>= 0", "replace '> 0' with '>= 0' in if condition"),
            ("negate_if_bang", r"^(\s*if\s*\(\s*)!(?!=)", r"\1", "remove '!' negation in if condition"),
            ("negate_conj_bang", r"&&\s*!(?!=)", "&& ", "remove '!' after '&&'"),
            ("return_one_to_zero", r"^(\s*return\s+)1(\s*;)", r"\g<1>0\2", "replace 'return 1;' with 'return 0;'"),
            ("return_bool_false", r"\breturn\s+true\b", "return false", "replace 'return true' with 'return false'"),
            ("return_bool_true", r"\breturn\s+false\b", "return true", "replace 'return false' with 'return true'"),
        ]
        for idx, orig in enumerate(lines):
            stripped = orig.strip()
            if not stripped or stripped.startswith("//") or stripped.startswith("*") or stripped.startswith("#"):
                continue
            for op_name, pat, repl, desc in patterns:
                if re.search(pat, orig):
                    new_line = re.sub(pat, repl, orig, count=1)
                    if new_line != orig:
                        mutated = lines.copy()
                        mutated[idx] = new_line
                        mutants.append({
                            "operator": op_name,
                            "line": idx + 1,
                            "before": stripped,
                            "after": new_line.strip(),
                            "description": f"{desc} @ line {idx + 1}",
                            "code": "".join(mutated),
                        })
                        break
            if len(mutants) >= 6:
                break
        return mutants[:6]
