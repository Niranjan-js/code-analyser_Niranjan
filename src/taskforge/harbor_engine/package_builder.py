"""
package_builder.py
==================
Builds Harbor v0.25.x-compliant task packages from verified TaskSpec,
reference patch, feature tests, and baseline regression manifest.

Mandatory layout:
  <task_id>/
  ├── task.toml               (Harbor schema_version = "1.4", full 40-char base_commit)
  ├── instruction.md
  ├── solution/
  │   ├── reference.patch     (LF-normalized unified git diff)
  │   └── solve.sh            (LF-normalized executable script)
  ├── tests/
  │   ├── feature_tests/
  │   │   └── test_<task_id>_feature.py
  │   ├── fail_to_pass.json
  │   ├── pass_to_pass.json
  │   ├── test.sh             (Harbor v0.25.x verifier writing /logs/verifier/reward.txt)
  │   └── test_runner.sh      (Compatibility symlink/alias wrapper delegating to test.sh)
  └── environment/
      └── Dockerfile          (No test leakage, pinned dependencies, baseline check)
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import stat
import textwrap
from pathlib import Path

from taskforge.task_generation.task_spec import TaskSpec
from taskforge.utils.tooling import write_lf_text

logger = logging.getLogger(__name__)


class HarborPackageBuilder:
    """Builds strict Harbor v0.25.x task packages with zero placeholders."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = Path(output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def build_all(
        self,
        tasks: list[TaskSpec],
        patches: dict[str, Path],
        feature_tests: dict[str, Path],
        pass_to_pass_tests: dict[str, list[str]],
        language: str = "python",
        repo_name: str | None = None,
    ) -> dict[str, Path]:
        results: dict[str, Path] = {}
        for task in tasks:
            patch_path = patches.get(task.task_id)
            feat_path = feature_tests.get(task.task_id)
            if not patch_path or not patch_path.exists():
                raise FileNotFoundError(
                    f"Cannot build Harbor package for {task.task_id}: missing reference patch {patch_path}"
                )
            if not feat_path or not feat_path.exists():
                raise FileNotFoundError(
                    f"Cannot build Harbor package for {task.task_id}: missing feature tests {feat_path}"
                )

            resolved_lang = language
            if task.task_id.startswith("ZOD-"):
                resolved_lang = "typescript"
            elif task.task_id.startswith("JSONCPP-"):
                resolved_lang = "cpp"

            pkg_dir = self._build_package(
                task,
                patch_path=patch_path,
                feature_test_path=feat_path,
                pass_tests=pass_to_pass_tests.get(task.task_id, []),
                language=resolved_lang,
                repo_name=repo_name,
            )
            results[task.task_id] = pkg_dir
        return results

    def _build_package(
        self,
        task: TaskSpec,
        patch_path: Path,
        feature_test_path: Path,
        pass_tests: list[str],
        language: str = "python",
        repo_name: str | None = None,
    ) -> Path:
        # Read source artifacts BEFORE removing an existing target package directory,
        # in case patch_path or feature_test_path resides inside pkg.
        patch_text = patch_path.read_text(encoding="utf-8", errors="replace")
        feat_text = feature_test_path.read_text(encoding="utf-8", errors="replace")

        pkg = self.output_dir / task.task_id
        if pkg.exists():
            shutil.rmtree(pkg)

        (pkg / "solution").mkdir(parents=True, exist_ok=True)
        (pkg / "tests" / "feature_tests").mkdir(parents=True, exist_ok=True)
        (pkg / "environment").mkdir(parents=True, exist_ok=True)

        # Normalize reference patch and feature tests to LF line endings
        write_lf_text(pkg / "solution" / "reference.patch", patch_text)
        write_lf_text(pkg / "tests" / "feature_tests" / feature_test_path.name, feat_text)

        # Manifests
        fail_to_pass = [
            f"/tests/feature_tests/{feature_test_path.name}::{fn}"
            for fn in task.fail_to_pass_tests
        ]
        (pkg / "tests" / "fail_to_pass.json").write_text(
            json.dumps(fail_to_pass, indent=2) + "\n", encoding="utf-8"
        )
        (pkg / "tests" / "pass_to_pass.json").write_text(
            json.dumps(pass_tests[:50], indent=2) + "\n", encoding="utf-8"
        )

        self._write_task_toml(pkg, task, language=language, repo_name=repo_name)
        self._write_instruction(pkg, task, language=language)
        self._write_solve_sh(pkg, task)
        self._write_test_sh(pkg, task, feature_test_path.name, language=language)
        self._write_dockerfile(pkg, task, language=language)

        logger.info("[HarborPackageBuilder] Built Harbor package: %s (%s)", pkg, language)
        return pkg

    def _write_task_toml(
        self,
        pkg: Path,
        task: TaskSpec,
        language: str = "python",
        repo_name: str | None = None,
    ) -> None:
        patch_path = pkg / "solution" / "reference.patch"
        patch_checksum = hashlib.sha256(patch_path.read_bytes()).hexdigest()
        slug = task.task_id.lower()
        escaped_desc = f"{task.title} — {task.feature_area} ({task.extension_point})".replace('"', '\\"')
        escaped_title = task.title.replace('"', '\\"')
        inferred_repo = repo_name or (
            "zod" if language == "typescript" else "jsoncpp" if language == "cpp" else "click"
        )
        kw_json = json.dumps([inferred_repo, language, "feature-development", "niran-taskforge"])

        toml_content = textwrap.dedent(f"""\
            schema_version = "1.4"

            [task]
            name = "niran-taskforge/{slug}"
            version = "1.0.0"
            description = "{escaped_desc}"
            keywords = {kw_json}

            [[task.authors]]
            name = "NIRAN Team"

            [metadata]
            task_id = "{task.task_id}"
            title = "{escaped_title}"
            repo_url = "{task.repo_url}"
            base_commit = "{task.base_commit}"
            difficulty = "{task.difficulty}"
            estimated_loc = {task.estimated_loc}
            feature_area = "{task.feature_area}"
            extension_point = "{task.extension_point}"
            patch_checksum = "{patch_checksum}"
            nop_expected_reward = 0.0
            oracle_expected_reward = 1.0
            fail_to_pass = "tests/fail_to_pass.json"
            pass_to_pass = "tests/pass_to_pass.json"

            [metadata.harbor.lint]
            ignore = ["shared-verifier"]

            [verifier]
            timeout_sec = 600.0
            user = "root"
            environment_mode = "shared"

            [agent]
            timeout_sec = 900.0
            user = "agent"

            [environment]
            build_timeout_sec = 600.0
            workdir = "/repo"
            cpus = 2
            memory_mb = 2048

            [solution]
        """)
        write_lf_text(pkg / "task.toml", toml_content)

    def _write_instruction(self, pkg: Path, task: TaskSpec, language: str = "python") -> None:
        criteria_md = "\n".join(f"- {c}" for c in task.acceptance_criteria)
        novelty_md = "\n".join(f"- {e}" for e in task.novelty_evidence)
        lang_label = {"python": "Python", "typescript": "TypeScript", "cpp": "C++11"}.get(language, language)
        extra_note = (
            "- Preserve Click's startup import budget (`tests/test_imports.py`) and zero-warning policy."
            if language == "python"
            else "- Preserve existing public API exports, strict types, and passing upstream test suites."
        )

        md = "\n".join([
            f"# {task.task_id}: {task.title}",
            "",
            f"- **Repository:** {task.repo_url}",
            f"- **Base commit:** `{task.base_commit}`",
            f"- **Difficulty:** {task.difficulty}",
            f"- **Feature area:** {task.feature_area}",
            f"- **Extension point:** `{task.extension_point}`",
            "",
            "---",
            "",
            "## Description",
            "",
            task.description.strip(),
            "",
            "---",
            "",
            "## Acceptance Criteria",
            "",
            criteria_md,
            "",
            "---",
            "",
            "## Test Strategy",
            "",
            task.test_strategy.strip(),
            "",
            "---",
            "",
            "## Novelty Verification Evidence",
            "",
            novelty_md,
            "",
            "---",
            "",
            "## Implementation Notes",
            "",
            "- Do **not** modify or delete any existing upstream tests.",
            extra_note,
            f"- Estimated implementation size: ~{task.estimated_loc} lines of {lang_label}.",
            "",
        ])
        write_lf_text(pkg / "instruction.md", md)

    def _write_solve_sh(self, pkg: Path, task: TaskSpec) -> None:
        sh = textwrap.dedent(f"""\
            #!/usr/bin/env bash
            set -euo pipefail

            REPO_DIR="${{REPO_DIR:-/repo}}"
            SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
            PATCH="${{PATCH:-$SCRIPT_DIR/reference.patch}}"

            echo "[solve] Applying reference patch for {task.task_id}..."
            cd "$REPO_DIR"
            git apply --whitespace=fix "$PATCH"
            echo "[solve] Patch applied cleanly."
        """)
        path = pkg / "solution" / "solve.sh"
        write_lf_text(path, sh)
        self._chmod_exec(path)

    def _write_test_sh(
        self,
        pkg: Path,
        task: TaskSpec,
        feat_filename: str,
        language: str = "python",
    ) -> None:
        if language == "typescript":
            body = textwrap.dedent(f"""\
                TMP_FEAT="$REPO_DIR/src/__tests__/__tf_feature_{feat_filename}"
                cleanup() {{ rm -f "$TMP_FEAT"; }}
                trap cleanup EXIT
                cp "$TESTS_DIR/feature_tests/{feat_filename}" "$TMP_FEAT"

                echo "[test] Running fail_to_pass Vitest feature tests ({feat_filename})..."
                if npx --no-install vitest run --config configs/vitest.config.ts "src/__tests__/__tf_feature_{feat_filename}"; then
                  FEAT_OK=1
                fi

                echo "[test] Running pass_to_pass Vitest regression tests..."
                if TESTS_DIR="$TESTS_DIR" node -e "const fs=require('fs'), cp=require('child_process'), path=require('path'); const args=JSON.parse(fs.readFileSync(path.join(process.env.TESTS_DIR,'pass_to_pass.json'),'utf8')); const r=cp.spawnSync('npx',['--no-install','vitest','run','--config','configs/vitest.config.ts',...args],{{stdio:'inherit'}}); process.exit(r.status===null?1:r.status);"; then
                  REG_OK=1
                fi
            """)
        elif language == "cpp":
            body = textwrap.dedent(f"""\
                BUILD_DIR="/tmp/jcpp_verify_build"
                cmake -S "$REPO_DIR" -B "$BUILD_DIR" -G Ninja -DBUILD_OBJECT_LIBS=OFF -DJSONCPP_WITH_TESTS=ON -DJSONCPP_WITH_POST_BUILD_UNITTEST=OFF -DJSONCPP_WITH_WARNING_AS_ERROR=OFF -DCMAKE_BUILD_TYPE=Release
                cmake --build "$BUILD_DIR" --parallel

                echo "[test] Building & running fail_to_pass C++ feature tests ({feat_filename})..."
                if g++ -std=c++11 -Wall -Wextra -I"$REPO_DIR/include" "$TESTS_DIR/feature_tests/{feat_filename}" "$BUILD_DIR"/lib/libjsoncpp.a -o /tmp/tf_feat_test && /tmp/tf_feat_test; then
                  FEAT_OK=1
                elif g++ -std=c++11 -Wall -Wextra -I"$REPO_DIR/include" "$TESTS_DIR/feature_tests/{feat_filename}" -L"$BUILD_DIR/lib" -Wl,-rpath,"$BUILD_DIR/lib" -ljsoncpp -o /tmp/tf_feat_test && /tmp/tf_feat_test; then
                  FEAT_OK=1
                fi

                echo "[test] Running pass_to_pass CTest regression tests..."
                if ctest --test-dir "$BUILD_DIR" -R "jsoncpp_test" --output-on-failure; then
                  REG_OK=1
                fi
            """)
        else:
            body = textwrap.dedent(f"""\
                echo "[test] Running fail_to_pass feature tests ({feat_filename})..."
                if python -m pytest "$TESTS_DIR/feature_tests/{feat_filename}" -v --tb=short; then
                  FEAT_OK=1
                fi

                echo "[test] Running pass_to_pass regression tests..."
                if TESTS_DIR="$TESTS_DIR" python -c "import json, os, subprocess, sys; p = os.path.join(os.environ['TESTS_DIR'], 'pass_to_pass.json'); f = open(p, encoding='utf-8'); args = json.load(f); f.close(); sys.exit(subprocess.call([sys.executable, '-m', 'pytest', '-q', '--tb=short', '--no-header'] + args))"; then
                  REG_OK=1
                fi
            """)

        sh = (
            "#!/usr/bin/env bash\n"
            "set -u\n\n"
            "mkdir -p /logs/verifier\n"
            'REPO_DIR="${REPO_DIR:-/repo}"\n'
            'TESTS_DIR="${TESTS_DIR:-$(cd "$(dirname "$0")" && pwd)}"\n\n'
            'cd "$REPO_DIR"\n\n'
            "FEAT_OK=0\n"
            "REG_OK=0\n\n"
            + body
            + '\nif [ "$FEAT_OK" -eq 1 ] && [ "$REG_OK" -eq 1 ]; then\n'
            '  echo "1" > /logs/verifier/reward.txt\n'
            '  echo "[test] VERDICT: PASS (reward=1)"\n'
            "  exit 0\n"
            "else\n"
            '  echo "0" > /logs/verifier/reward.txt\n'
            '  echo "[test] VERDICT: FAIL (reward=0, feat_ok=$FEAT_OK, reg_ok=$REG_OK)"\n'
            "  exit 0\n"
            "fi\n"
        )
        test_sh = pkg / "tests" / "test.sh"
        write_lf_text(test_sh, sh)
        self._chmod_exec(test_sh)

        # Compatibility wrapper for guidelines mentioning test_runner.sh
        runner_sh = pkg / "tests" / "test_runner.sh"
        write_lf_text(
            runner_sh,
            '#!/usr/bin/env bash\nexec "$(cd "$(dirname "$0")" && pwd)/test.sh" "$@"\n',
        )
        self._chmod_exec(runner_sh)

    # Official Docker Hub multi-arch digest for python:3.12-slim
    _PYTHON_SLIM_IMAGE = (
        "python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
    )
    _NODE_SLIM_IMAGE = "node:22-bookworm-slim"
    _CPP_BASE_IMAGE = "debian:bookworm-slim"

    def _write_dockerfile(self, pkg: Path, task: TaskSpec, language: str = "python") -> None:
        if language == "typescript":
            dockerfile = textwrap.dedent(f"""\
                FROM {self._NODE_SLIM_IMAGE}

                LABEL task_id="{task.task_id}"
                LABEL repo="{task.repo_url}"
                LABEL base_commit="{task.base_commit}"

                RUN apt-get update && apt-get install -y --no-install-recommends \\
                    git ca-certificates \\
                    && rm -rf /var/lib/apt/lists/* \\
                    && git config --system --add safe.directory /repo

                RUN (git clone --filter=blob:none --no-checkout {task.repo_url} /repo || git clone --no-checkout {task.repo_url} /repo)
                WORKDIR /repo
                RUN git checkout --detach {task.base_commit} && git status --short

                RUN npm ci --no-audit --no-fund --ignore-scripts

                # Ensure uid 1000 user exists cleanly without colliding with node's uid 1000
                RUN id -u agent >/dev/null 2>&1 || (usermod -l agent -d /home/agent -m node 2>/dev/null || useradd -m -u 1001 agent) && \\
                    chown -R 1000:1000 /repo && \\
                    mkdir -p /logs/verifier && chmod 777 /logs/verifier

                # Verify baseline Vitest suite passes inside the container
                RUN npx --no-install vitest run --config configs/vitest.config.ts
            """)
        elif language == "cpp":
            dockerfile = textwrap.dedent(f"""\
                FROM {self._CPP_BASE_IMAGE}

                LABEL task_id="{task.task_id}"
                LABEL repo="{task.repo_url}"
                LABEL base_commit="{task.base_commit}"

                RUN apt-get update && apt-get install -y --no-install-recommends \\
                    git ca-certificates build-essential cmake ninja-build python3 \\
                    && rm -rf /var/lib/apt/lists/* \\
                    && git config --system --add safe.directory /repo

                RUN (git clone --filter=blob:none --no-checkout {task.repo_url} /repo || git clone --no-checkout {task.repo_url} /repo)
                WORKDIR /repo
                RUN git checkout --detach {task.base_commit} && git status --short

                RUN useradd -m -u 1000 agent && \\
                    chown -R agent:agent /repo && \\
                    mkdir -p /logs/verifier && chmod 777 /logs/verifier

                # Verify baseline JsonCpp CMake build & unit tests pass inside container
                RUN cmake -S /repo -B /tmp/jcpp_baseline -G Ninja -DBUILD_OBJECT_LIBS=OFF -DJSONCPP_WITH_TESTS=ON -DJSONCPP_WITH_POST_BUILD_UNITTEST=OFF -DJSONCPP_WITH_WARNING_AS_ERROR=OFF -DCMAKE_BUILD_TYPE=Release && \\
                    cmake --build /tmp/jcpp_baseline --parallel && \\
                    ctest --test-dir /tmp/jcpp_baseline -R "jsoncpp_test" --output-on-failure && \\
                    rm -rf /tmp/jcpp_baseline
            """)
        else:
            dockerfile = textwrap.dedent(f"""\
                FROM {self._PYTHON_SLIM_IMAGE}

                LABEL task_id="{task.task_id}"
                LABEL repo="{task.repo_url}"
                LABEL base_commit="{task.base_commit}"

                RUN apt-get update && apt-get install -y --no-install-recommends \\
                    git \\
                    && rm -rf /var/lib/apt/lists/* \\
                    && git config --system --add safe.directory /repo

                RUN (git clone --filter=blob:none --no-checkout {task.repo_url} /repo || git clone --no-checkout {task.repo_url} /repo)
                WORKDIR /repo
                RUN git checkout --detach {task.base_commit} && git status --short

                RUN pip install --no-cache-dir flit_core==3.12.0 pytest==9.0.2 && \\
                    pip install --no-cache-dir --no-build-isolation --no-deps -e .

                # Non-root agent user owns /repo while verifier keeps root access for /logs/verifier
                RUN useradd -m -u 1000 agent && \\
                    chown -R agent:agent /repo && \\
                    mkdir -p /logs/verifier && chmod 777 /logs/verifier

                # Verify baseline upstream tests pass inside the container
                RUN python -m pytest -q --tb=short --no-header
            """)
        write_lf_text(pkg / "environment" / "Dockerfile", dockerfile)

    @staticmethod
    def _chmod_exec(path: Path) -> None:
        try:
            path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except Exception:
            pass
