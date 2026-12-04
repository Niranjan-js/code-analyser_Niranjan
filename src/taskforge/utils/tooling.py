"""
utils/tooling.py
================
Cross-platform tool discovery and safe subprocess execution.
Eliminates hardcoded PATH assumptions (e.g. GitHub Desktop's bundled git.exe
on Windows, local .venv tools, Docker Desktop binaries).
"""

from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_C_COMMENT_OR_STR_RE = re.compile(
    r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|/\*[\s\S]*?\*/|//[^\n]*)'
)


def strip_c_style_comments(text: str) -> str:
    """Blank out /* ... */ and // ... comments while preserving string literals and newlines."""
    def _repl(match: re.Match[str]) -> str:
        tok = match.group(0)
        if tok.startswith("/*") or tok.startswith("//"):
            return re.sub(r"[^\n]", " ", tok)
        return tok

    return _C_COMMENT_OR_STR_RE.sub(_repl, text)


def find_tool(name: str) -> str | None:
    """Locate an executable on PATH or in known Windows/Unix locations."""
    found = shutil.which(name)
    if found:
        return found

    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "")
        prog_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        prog_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        candidates: list[str] = []

        if name == "git":
            candidates.extend([
                os.path.join(prog_files, "Git", "cmd", "git.exe"),
                os.path.join(prog_files, "Git", "bin", "git.exe"),
                os.path.join(prog_files_x86, "Git", "cmd", "git.exe"),
                os.path.join(local_app, "Programs", "Git", "cmd", "git.exe"),
            ])
            if local_app:
                candidates.extend(
                    sorted(
                        glob.glob(
                            os.path.join(
                                local_app,
                                "GitHubDesktop",
                                "app-*",
                                "resources",
                                "app",
                                "git",
                                "cmd",
                                "git.exe",
                            )
                        ),
                        reverse=True,
                    )
                )
        elif name == "docker":
            candidates.extend([
                os.path.join(prog_files, "Docker", "Docker", "resources", "bin", "docker.exe"),
                os.path.join(local_app, "Docker", "docker.exe"),
            ])
        elif name == "harbor":
            venv_dir = Path(sys.executable).parent
            candidates.extend([
                str(venv_dir / "harbor.exe"),
                str(Path.cwd() / ".venv" / "Scripts" / "harbor.exe"),
            ])
        elif name in ("node", "npm", "npx", "pnpm", "yarn"):
            exe = f"{name}.exe" if name == "node" else f"{name}.cmd"
            candidates.extend([
                os.path.join(local_app, "Programs", "nodejs", exe),
                os.path.join(prog_files, "nodejs", exe),
                os.path.join(local_app, "pnpm", exe),
            ])
        elif name in ("cmake", "ctest", "ninja", "g++", "gcc", "clang++", "clang", "mingw32-make", "make"):
            exe = f"{name}.exe"
            candidates.extend([
                os.path.join(local_app, "Programs", "winlibs", "mingw64", "bin", exe),
                os.path.join(local_app, "Microsoft", "WinGet", "Links", exe),
                os.path.join(prog_files, "CMake", "bin", exe),
                os.path.join(prog_files, "LLVM", "bin", exe),
                os.path.join(r"C:\msys64", "mingw64", "bin", exe),
                os.path.join(r"C:\msys64", "ucrt64", "bin", exe),
            ])
            if local_app:
                candidates.extend(
                    sorted(
                        glob.glob(
                            os.path.join(
                                local_app,
                                "Microsoft",
                                "WinGet",
                                "Packages",
                                "BrechtSanders.WinLibs*",
                                "mingw64",
                                "bin",
                                exe,
                            )
                        ),
                        reverse=True,
                    )
                )

        for candidate in candidates:
            if candidate and os.path.isfile(candidate):
                return candidate

    return None


def with_tool_paths(env: dict[str, str] | None = None) -> dict[str, str]:
    """Return an environment mapping whose PATH includes discovered Node/C++ tool dirs."""
    merged = dict(env) if env is not None else os.environ.copy()
    current_path = merged.get("PATH", "")
    parts = [p for p in current_path.split(os.pathsep) if p] if current_path else []
    extra_dirs: list[str] = []
    for tool_name in ("node", "cmake", "g++", "ninja", "git"):
        found = find_tool(tool_name)
        if found:
            parent = str(Path(found).resolve().parent)
            if parent not in parts and parent not in extra_dirs:
                extra_dirs.append(parent)
    if extra_dirs:
        merged["PATH"] = os.pathsep.join([*extra_dirs, *parts])
    return merged


def require_tool(name: str) -> str:
    """Return path to *name* or raise a clear RuntimeError."""
    tool = find_tool(name)
    if not tool:
        raise RuntimeError(
            f"Required executable '{name}' was not found on PATH or standard install locations."
        )
    return tool


def run_git(
    args: list[str],
    cwd: Path | None = None,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run git using the discovered git binary with UTF-8 output decoding."""
    git_exe = require_tool("git")
    result = subprocess.run(
        [git_exe, *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed (exit {result.returncode}):\n{result.stderr or result.stdout}"
        )
    return result


def write_lf_text(path: Path, content: str) -> None:
    """
    Write text with UNIX LF (\\n) line endings on all platforms.
    Critical for Linux Docker scripts (.sh), Dockerfiles, and git patches
    generated on Windows.
    """
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(normalized.encode("utf-8"))


def ensure_venv_python(workspace: Path) -> Path:
    """
    Return the Python executable inside an isolated target-repo venv under
    *workspace/.repo_venv* (or fall back to current sys.executable if venv
    creation is unavailable). Using an isolated venv prevents global pytest
    plugins (e.g. pytest-asyncio) from tripping strict filterwarnings=['error']
    inside repositories like Click.
    """
    venv_dir = Path(workspace) / ".repo_venv"
    if os.name == "nt":
        py_exe = venv_dir / "Scripts" / "python.exe"
    else:
        py_exe = venv_dir / "bin" / "python"

    if py_exe.exists():
        return py_exe

    # Prefer Python 3.12+ if current interpreter works
    result = subprocess.run(
        [sys.executable, "-m", "venv", str(venv_dir)],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0 and py_exe.exists():
        return py_exe

    return Path(sys.executable)
