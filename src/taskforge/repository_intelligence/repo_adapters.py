"""
repo_adapters.py
================
Repository Adapter Interface supporting the three Innodata AI Hackathon
compulsory repositories:
  1. pallets/click (Python / pytest)
  2. colinhacks/zod (TypeScript / vitest)
  3. open-source-parsers/jsoncpp (C++ / ctest)
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from taskforge.utils.tooling import find_tool, require_tool, with_tool_paths

logger = logging.getLogger(__name__)

_TS_SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", "coverage", ".next", ".turbo", ".cache", "deno",
}
_TS_TEST_DIRS = {"__tests__", "test", "tests"}
_CPP_SKIP_DIRS = {
    ".git", "build", "cmake-build-debug", "cmake-build-release", "doc", "docs", "example", "examples",
}
_CPP_EXTS = {".cpp", ".cc", ".cxx", ".c", ".h", ".hpp", ".hh"}


def _walk_filtered(root: Path, extensions: tuple[str, ...], skip_dirs: set[str]) -> list[Path]:
    """Walk *root* pruning *skip_dirs* before descending so node_modules/build trees are never traversed."""
    if not root.exists():
        return []
    exts = {e.lower() for e in extensions}
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        dp = Path(dirpath)
        for fn in filenames:
            if any(fn.lower().endswith(e) for e in exts):
                found.append(dp / fn)
    return sorted(found)


def ensure_worktree_dependencies(base_repo: Path, worktree_dir: Path) -> None:
    """Link heavy dependency dirs (like node_modules) from baseline clone into worktree on Windows/POSIX."""
    src_nm = Path(base_repo) / "node_modules"
    dst_nm = Path(worktree_dir) / "node_modules"
    if not src_nm.is_dir() or dst_nm.exists():
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(dst_nm), str(src_nm)],
                capture_output=True,
                text=True,
                check=True,
            )
        else:
            os.symlink(src_nm, dst_nm, target_is_directory=True)
    except Exception as exc:
        logger.debug("Could not link node_modules into worktree %s: %s", worktree_dir, exc)


def compile_and_run_cpp_feature_test(
    repo_dir: Path,
    build_dir: Path,
    feature_cpp: Path,
    out_exe: Path,
) -> tuple[int, str]:
    """Compile and execute a standalone C++ feature test linked against built JsonCpp libs."""
    cxx = require_tool("g++")
    env = with_tool_paths()
    lib_dir = Path(build_dir) / "lib"
    bin_dir = Path(build_dir) / "bin"
    # Prefer true static archive (excluding MinGW .dll.a import libs) for portable execution
    static_libs = [p for p in sorted(lib_dir.glob("*jsoncpp*.a")) if not p.name.endswith(".dll.a")]
    shared_libs = sorted(lib_dir.glob("*jsoncpp*.dll.a")) + sorted(lib_dir.glob("*jsoncpp*.so*"))
    link_args: list[str] = []
    extra_defs: list[str] = []
    if static_libs:
        link_args = [str(static_libs[0])]
    elif shared_libs:
        link_args = [str(shared_libs[0])]
        extra_defs = ["-DJSON_DLL"]
    else:
        link_args = [f"-L{lib_dir}", "-ljsoncpp"]

    if bin_dir.is_dir():
        env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    if lib_dir.is_dir():
        env["LD_LIBRARY_PATH"] = f"{lib_dir}{os.pathsep}{env.get('LD_LIBRARY_PATH', '')}"

    comp_cmd = [
        cxx,
        "-std=c++11",
        "-Wall",
        "-Wextra",
        *extra_defs,
        f"-I{Path(repo_dir) / 'include'}",
        str(feature_cpp),
        *link_args,
        "-o",
        str(out_exe),
    ]
    cres = subprocess.run(
        comp_cmd, cwd=str(repo_dir), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if cres.returncode != 0:
        return cres.returncode, (cres.stdout or "") + "\n" + (cres.stderr or "")

    rres = subprocess.run(
        [str(out_exe)], cwd=str(repo_dir), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    return rres.returncode, (rres.stdout or "") + "\n" + (rres.stderr or "")


@dataclass(frozen=True)
class RepoMetadata:
    name: str
    url: str
    language: str
    test_framework: str
    default_tag: str
    task_prefix: str
    supported: bool


class BaseRepositoryAdapter(ABC):
    """Abstract adapter interface for benchmark target repositories."""

    metadata: RepoMetadata

    @abstractmethod
    def discover_source_files(self, repo_path: Path) -> list[Path]:
        """Return production source files inside *repo_path*."""

    @abstractmethod
    def discover_test_files(self, repo_path: Path) -> list[Path]:
        """Return test files inside *repo_path*."""

    @abstractmethod
    def install(self, repo_path: Path, python_exe: Path | None = None) -> None:
        """Install dependencies / editable package for testing."""

    @abstractmethod
    def run_test_suite(
        self,
        repo_path: Path,
        python_exe: Path | None = None,
        extra_paths: list[Path] | None = None,
        test_targets: list[str] | None = None,
    ) -> tuple[bool, dict]:
        """Execute test suite and return (passed, structured_summary)."""


class ClickRepositoryAdapter(BaseRepositoryAdapter):
    """Full production adapter for pallets/click (Click 8.5.x, flit_core + pytest)."""

    metadata = RepoMetadata(
        name="click",
        url="https://github.com/pallets/click.git",
        language="python",
        test_framework="pytest",
        default_tag="8.5.1",
        task_prefix="CLICK",
        supported=True,
    )

    def discover_source_files(self, repo_path: Path) -> list[Path]:
        src_root = Path(repo_path) / "src" / "click"
        if not src_root.exists():
            # Fallback if non-src layout
            src_root = Path(repo_path) / "click"
        if not src_root.exists():
            return []
        return sorted(
            p for p in src_root.rglob("*.py")
            if "__pycache__" not in p.parts
        )

    def discover_test_files(self, repo_path: Path) -> list[Path]:
        tests_root = Path(repo_path) / "tests"
        if not tests_root.exists():
            return []
        return sorted(
            p for p in tests_root.rglob("*.py")
            if "__pycache__" not in p.parts
        )

    def install(self, repo_path: Path, python_exe: Path | None = None) -> None:
        py = str(python_exe or sys.executable)
        # Ensure flit_core and pytest exist in the target Python
        check = subprocess.run(
            [py, "-c", "import flit_core, pytest"],
            capture_output=True,
            text=True,
        )
        if check.returncode != 0:
            res_deps = subprocess.run(
                [py, "-m", "pip", "install", "flit_core", "pytest", "-q"],
                capture_output=True,
                text=True,
            )
            if res_deps.returncode != 0:
                raise RuntimeError(
                    f"Failed installing Click build/test deps:\n{res_deps.stderr or res_deps.stdout}"
                )

        # Click 8.5.1 uses PEP 735 [dependency-groups] instead of extras; install editable cleanly
        res = subprocess.run(
            [py, "-m", "pip", "install", "--no-build-isolation", "--no-deps", "-e", ".", "-q"],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"pip install -e . failed for Click:\n{res.stderr or res.stdout}")

    def run_test_suite(
        self,
        repo_path: Path,
        python_exe: Path | None = None,
        extra_paths: list[Path] | None = None,
        test_targets: list[str] | None = None,
    ) -> tuple[bool, dict]:
        import os

        py = str(python_exe or sys.executable)
        cmd = [py, "-m", "pytest", "-q", "--tb=short", "--no-header"]
        if test_targets:
            cmd.extend(test_targets)

        env = os.environ.copy()
        src_dir = Path(repo_path) / "src"
        py_paths = [str(p) for p in (extra_paths or [])]
        if src_dir.exists():
            py_paths.append(str(src_dir))
        if env.get("PYTHONPATH"):
            py_paths.append(env["PYTHONPATH"])
        if py_paths:
            env["PYTHONPATH"] = os.pathsep.join(py_paths)

        result = subprocess.run(
            cmd,
            cwd=str(repo_path),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        output = (result.stdout or "") + "\n" + (result.stderr or "")
        summary = self.parse_pytest_summary(output, result.returncode)
        return result.returncode == 0, summary

    @staticmethod
    def parse_pytest_summary(output: str, returncode: int) -> dict:
        passed = 0
        failed = 0
        errors = 0
        skipped = 0
        xfailed = 0

        for line in reversed(output.splitlines()):
            if " in " in line and any(
                k in line for k in ("passed", "failed", "error", "skipped")
            ):
                m_pass = re.search(r"(\d+)\s+passed", line)
                m_fail = re.search(r"(\d+)\s+failed", line)
                m_err = re.search(r"(\d+)\s+errors?", line)
                m_skip = re.search(r"(\d+)\s+skipped", line)
                m_xfail = re.search(r"(\d+)\s+xfailed", line)
                if m_pass:
                    passed = int(m_pass.group(1))
                if m_fail:
                    failed = int(m_fail.group(1))
                if m_err:
                    errors = int(m_err.group(1))
                if m_skip:
                    skipped = int(m_skip.group(1))
                if m_xfail:
                    xfailed = int(m_xfail.group(1))
                break

        return {
            "returncode": returncode,
            "passed": passed,
            "failed": failed,
            "errors": errors,
            "skipped": skipped,
            "xfailed": xfailed,
            "output_tail": output[-2500:].strip(),
        }


class ZodRepositoryAdapter(BaseRepositoryAdapter):
    """Full TypeScript / Vitest adapter for colinhacks/zod and TypeScript repos."""

    metadata = RepoMetadata(
        name="zod",
        url="https://github.com/colinhacks/zod.git",
        language="typescript",
        test_framework="vitest",
        default_tag="v3.24.2",
        task_prefix="ZOD",
        supported=True,
    )

    @staticmethod
    def _is_test_file(path: Path, repo_path: Path) -> bool:
        name = path.name.lower()
        if any(name.endswith(sfx) for sfx in (".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx")):
            return True
        rel_parts = {part.lower() for part in path.relative_to(repo_path).parts[:-1]}
        return bool(rel_parts & _TS_TEST_DIRS)

    def discover_source_files(self, repo_path: Path) -> list[Path]:
        root = Path(repo_path).resolve()
        search_root = (
            root / "src"
            if (root / "src").is_dir()
            else (root / "packages" if (root / "packages").is_dir() else root)
        )
        skip = _TS_SKIP_DIRS | {"benchmarks", "examples", "docs", "scripts"}
        files: list[Path] = []
        for p in _walk_filtered(search_root, (".ts", ".tsx"), skip):
            if p.name.endswith(".d.ts") or self._is_test_file(p, root):
                continue
            files.append(p)
        return sorted(files)

    def discover_test_files(self, repo_path: Path) -> list[Path]:
        root = Path(repo_path).resolve()
        return sorted(
            p for p in _walk_filtered(root, (".ts", ".tsx"), _TS_SKIP_DIRS)
            if p.name.lower().endswith((".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx"))
        )

    def install(self, repo_path: Path, python_exe: Path | None = None) -> None:
        root = Path(repo_path).resolve()
        if not (root / "package.json").is_file():
            raise FileNotFoundError(f"Cannot install TypeScript dependencies: missing package.json in {root}")

        if (root / "node_modules" / "vitest").is_dir():
            return

        env = with_tool_paths()
        if (root / "pnpm-lock.yaml").is_file() and find_tool("pnpm"):
            cmd = [require_tool("pnpm"), "install", "--no-frozen-lockfile", "--ignore-scripts"]
        elif (root / "yarn.lock").is_file() and find_tool("yarn"):
            cmd = [require_tool("yarn"), "install", "--ignore-scripts"]
        else:
            npm_exe = require_tool("npm")
            if (root / "package-lock.json").is_file():
                cmd = [npm_exe, "ci", "--no-audit", "--no-fund", "--ignore-scripts"]
            else:
                cmd = [npm_exe, "install", "--no-audit", "--no-fund", "--no-package-lock", "--ignore-scripts"]

        res = subprocess.run(
            cmd,
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode != 0:
            raise RuntimeError(
                f"Node package install failed ({' '.join(cmd)}):\n{res.stderr or res.stdout}"
            )

    @staticmethod
    def _find_vitest_config(root: Path) -> str | None:
        for rel in (
            "vitest.config.ts",
            "vitest.config.mts",
            "vitest.config.js",
            "configs/vitest.config.ts",
            "configs/vitest.config.mts",
            "configs/vitest.config.js",
        ):
            if (root / rel).is_file():
                return rel
        pkg_path = root / "package.json"
        if pkg_path.is_file():
            try:
                scripts = json.loads(pkg_path.read_text(encoding="utf-8", errors="replace")).get("scripts", {})
                for key in ("test:vitest", "test"):
                    val = str(scripts.get(key, ""))
                    m = re.search(r"vitest\b.*?--config\s+([^\s]+)", val)
                    if m and (root / m.group(1)).is_file():
                        return m.group(1)
            except (json.JSONDecodeError, OSError):
                pass
        return None

    def run_test_suite(
        self,
        repo_path: Path,
        python_exe: Path | None = None,
        extra_paths: list[Path] | None = None,
        test_targets: list[str] | None = None,
    ) -> tuple[bool, dict]:
        root = Path(repo_path).resolve()
        env = with_tool_paths()
        node_exe = require_tool("node")

        vitest_mjs = root / "node_modules" / "vitest" / "vitest.mjs"
        vitest_cli = root / "node_modules" / "vitest" / "dist" / "cli.js"
        vitest_bin = root / "node_modules" / ".bin" / ("vitest.cmd" if os.name == "nt" else "vitest")
        if vitest_mjs.is_file():
            base_cmd = [node_exe, str(vitest_mjs)]
        elif vitest_cli.is_file():
            base_cmd = [node_exe, str(vitest_cli)]
        elif vitest_bin.is_file():
            base_cmd = [str(vitest_bin)]
        else:
            npx_exe = require_tool("npx")
            base_cmd = [npx_exe, "--no-install", "vitest"]

        cfg_rel = self._find_vitest_config(root)

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
            json_report_path = Path(tf.name)

        try:
            cmd = [
                *base_cmd,
                "run",
                *(["--config", cfg_rel] if cfg_rel else []),
                "--reporter=default",
                "--reporter=json",
                f"--outputFile={json_report_path}",
            ]
            if test_targets:
                cmd.extend(test_targets)

            res = subprocess.run(
                cmd,
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            output = (res.stdout or "") + "\n" + (res.stderr or "")
            json_data: dict | None = None
            if json_report_path.is_file() and json_report_path.stat().st_size > 0:
                try:
                    json_data = json.loads(json_report_path.read_text(encoding="utf-8", errors="replace"))
                except json.JSONDecodeError:
                    json_data = None
            summary = self.parse_vitest_summary(output, res.returncode, json_data=json_data)
            return res.returncode == 0, summary
        finally:
            json_report_path.unlink(missing_ok=True)

    @staticmethod
    def parse_vitest_summary(
        output: str,
        returncode: int,
        json_data: dict | None = None,
    ) -> dict:
        passed = 0
        failed = 0
        skipped = 0
        total_tests = 0
        files_passed = 0
        files_failed = 0

        if isinstance(json_data, dict):
            passed = int(json_data.get("numPassedTests", 0) or 0)
            failed = int(json_data.get("numFailedTests", 0) or 0)
            skipped = int(json_data.get("numPendingTests", 0) or 0) + int(json_data.get("numTodoTests", 0) or 0)
            total_tests = int(json_data.get("numTotalTests", passed + failed + skipped) or 0)
            files_passed = int(json_data.get("numPassedTestSuites", 0) or 0)
            files_failed = int(json_data.get("numFailedTestSuites", 0) or 0)
        else:
            clean = re.sub(r"\x1b\[[0-9;]*m", "", output)
            for line in reversed(clean.splitlines()):
                s = line.strip()
                if s.startswith("Test Files"):
                    m_p = re.search(r"(\d+)\s+passed", s)
                    m_f = re.search(r"(\d+)\s+failed", s)
                    if m_p:
                        files_passed = int(m_p.group(1))
                    if m_f:
                        files_failed = int(m_f.group(1))
                elif s.startswith("Tests"):
                    m_p = re.search(r"(\d+)\s+passed", s)
                    m_f = re.search(r"(\d+)\s+failed", s)
                    m_s = re.search(r"(\d+)\s+skipped", s)
                    if m_p:
                        passed = int(m_p.group(1))
                    if m_f:
                        failed = int(m_f.group(1))
                    if m_s:
                        skipped = int(m_s.group(1))
                    total_tests = passed + failed + skipped

        return {
            "returncode": returncode,
            "framework": "vitest",
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "errors": 0,
            "total_tests": total_tests or (passed + failed + skipped),
            "test_files_passed": files_passed,
            "test_files_failed": files_failed,
            "output_tail": output[-2500:].strip(),
        }


class JsonCppRepositoryAdapter(BaseRepositoryAdapter):
    """Full C++ / CMake / CTest adapter for open-source-parsers/jsoncpp and C++ repos."""

    metadata = RepoMetadata(
        name="jsoncpp",
        url="https://github.com/open-source-parsers/jsoncpp.git",
        language="cpp",
        test_framework="ctest",
        default_tag="1.9.6",
        task_prefix="JSONCPP",
        supported=True,
    )

    @staticmethod
    def _is_test_file(path: Path, repo_path: Path) -> bool:
        rel_parts = {p.lower() for p in path.relative_to(repo_path).parts[:-1]}
        if rel_parts & {"test_lib_json", "tests", "test", "fuzz", "jsontestrunner"}:
            return True
        name = path.name.lower()
        return name.startswith("test_") or "_test." in name or name.endswith("test.cpp")

    def discover_source_files(self, repo_path: Path) -> list[Path]:
        root = Path(repo_path).resolve()
        if not root.exists():
            return []
        files: list[Path] = []
        roots = [d for d in (root / "include", root / "src") if d.is_dir()] or [root]
        for base in roots:
            for p in _walk_filtered(base, tuple(_CPP_EXTS), _CPP_SKIP_DIRS):
                if not self._is_test_file(p, root):
                    files.append(p)
        return sorted(set(files))

    def discover_test_files(self, repo_path: Path) -> list[Path]:
        root = Path(repo_path).resolve()
        return sorted(
            p for p in _walk_filtered(root, tuple(_CPP_EXTS), _CPP_SKIP_DIRS)
            if self._is_test_file(p, root)
        )

    @staticmethod
    def build_dir_for(repo_path: Path) -> Path:
        """Keep CMake build artifacts out-of-source so the cloned git tree stays clean."""
        key = hashlib.sha256(str(Path(repo_path).resolve()).encode("utf-8")).hexdigest()[:12]
        return Path(tempfile.gettempdir()) / "taskforge_cmake_builds" / f"{Path(repo_path).name}_{key}"

    def install(
        self,
        repo_path: Path,
        python_exe: Path | None = None,
        targets: list[str] | None = None,
        configure_tests: bool = True,
    ) -> None:
        root = Path(repo_path).resolve()
        if not (root / "CMakeLists.txt").is_file():
            raise FileNotFoundError(f"Cannot build C++ repo: missing CMakeLists.txt in {root}")

        cmake_exe = require_tool("cmake")
        env = with_tool_paths()
        build_dir = self.build_dir_for(root)
        build_dir.mkdir(parents=True, exist_ok=True)

        if not (build_dir / "CMakeCache.txt").is_file():
            cfg_cmd = [
                cmake_exe,
                "-S", str(root),
                "-B", str(build_dir),
                "-DBUILD_TESTING=" + ("ON" if configure_tests else "OFF"),
                "-DJSONCPP_WITH_TESTS=" + ("ON" if configure_tests else "OFF"),
                "-DJSONCPP_WITH_POST_BUILD_UNITTEST=OFF",
                "-DJSONCPP_WITH_WARNING_AS_ERROR=OFF",
                "-DJSONCPP_WITH_PKGCONFIG_SUPPORT=OFF",
                "-DJSONCPP_WITH_CMAKE_PACKAGE=OFF",
                "-DBUILD_SHARED_LIBS=OFF",
                "-DBUILD_OBJECT_LIBS=OFF",
                "-DBUILD_STATIC_LIBS=ON",
                "-DCMAKE_BUILD_TYPE=Release",
            ]

            ninja_exe = find_tool("ninja")
            mingw_make = find_tool("mingw32-make")
            if ninja_exe:
                cfg_cmd.extend(["-G", "Ninja"])
            elif os.name == "nt" and mingw_make:
                cfg_cmd.extend(["-G", "MinGW Makefiles"])

            c_comp = find_tool("gcc") or find_tool("clang")
            cxx_comp = find_tool("g++") or find_tool("clang++")
            if c_comp and cxx_comp and (ninja_exe or os.name == "nt"):
                cfg_cmd.extend([
                    f"-DCMAKE_C_COMPILER={c_comp}",
                    f"-DCMAKE_CXX_COMPILER={cxx_comp}",
                ])

            cfg_res = subprocess.run(
                cfg_cmd,
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if cfg_res.returncode != 0:
                raise RuntimeError(
                    f"CMake configure failed for {root}:\n{cfg_res.stderr or cfg_res.stdout}"
                )

        build_cmd = [cmake_exe, "--build", str(build_dir), "--parallel", str(os.cpu_count() or 2)]
        if targets:
            build_cmd.append("--target")
            build_cmd.extend(targets)
        bld_res = subprocess.run(
            build_cmd,
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if bld_res.returncode != 0:
            raise RuntimeError(
                f"CMake build failed for {root}:\n{bld_res.stderr or bld_res.stdout}"
            )

    def run_test_suite(
        self,
        repo_path: Path,
        python_exe: Path | None = None,
        extra_paths: list[Path] | None = None,
        test_targets: list[str] | None = None,
    ) -> tuple[bool, dict]:
        root = Path(repo_path).resolve()
        ctest_exe = require_tool("ctest")
        env = with_tool_paths()

        build_dir = self.build_dir_for(root)
        build_tgts = ["jsoncpp_test"] if test_targets == ["jsoncpp_test"] else None
        # Always ensure configured & compiled (incremental when already built)
        self.install(root, python_exe=python_exe, targets=build_tgts)

        cmd = [
            ctest_exe,
            "--test-dir", str(build_dir),
            "--output-on-failure",
        ]
        if test_targets:
            cmd.extend(["-R", "|".join(re.escape(t) for t in test_targets)])

        res = subprocess.run(
            cmd,
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        output = (res.stdout or "") + "\n" + (res.stderr or "")
        summary = self.parse_ctest_summary(output, res.returncode)
        return res.returncode == 0, summary

    @staticmethod
    def parse_ctest_summary(output: str, returncode: int) -> dict:
        passed = 0
        failed = 0
        total_tests = 0
        elapsed_seconds = 0.0
        tests: list[dict] = []

        for line in output.splitlines():
            m_case = re.search(
                r"Test\s+#(\d+):\s+(\S+)\s+\.+\s+(Passed|Failed|\*\*\*Failed|\*\*\*Timeout)\s+([\d.]+)\s+sec",
                line,
            )
            if m_case:
                tests.append({
                    "id": int(m_case.group(1)),
                    "name": m_case.group(2),
                    "status": "Passed" if "Passed" in m_case.group(3) else "Failed",
                    "seconds": float(m_case.group(4)),
                })

            m_sum = re.search(r"(?:100%\s+tests\s+passed(?:,\s*0\s+tests\s+failed)?|(\d+)\s+tests?\s+failed)\s+out\s+of\s+(\d+)", line)
            if m_sum:
                failed = int(m_sum.group(1) or 0)
                total_tests = int(m_sum.group(2))
                passed = max(0, total_tests - failed)

            m_time = re.search(r"Total Test time \(real\)\s*=\s*([\d.]+)\s+sec", line)
            if m_time:
                elapsed_seconds = float(m_time.group(1))

        if total_tests == 0 and tests:
            total_tests = len(tests)
            passed = sum(1 for t in tests if t["status"] == "Passed")
            failed = total_tests - passed

        return {
            "returncode": returncode,
            "framework": "ctest",
            "passed": passed,
            "failed": failed,
            "skipped": 0,
            "errors": 0,
            "total_tests": total_tests,
            "elapsed_seconds": elapsed_seconds,
            "tests": tests,
            "output_tail": output[-2500:].strip(),
        }


ADAPTER_REGISTRY: dict[str, BaseRepositoryAdapter] = {
    "click": ClickRepositoryAdapter(),
    "zod": ZodRepositoryAdapter(),
    "jsoncpp": JsonCppRepositoryAdapter(),
}


def get_repository_adapter(repo_name: str) -> BaseRepositoryAdapter:
    adapter = ADAPTER_REGISTRY.get(repo_name)
    if adapter is None:
        raise ValueError(
            f"Unknown repository '{repo_name}'. Approved repositories: {list(ADAPTER_REGISTRY)}"
        )
    return adapter
