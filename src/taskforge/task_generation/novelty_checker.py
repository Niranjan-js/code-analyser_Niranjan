"""
novelty_checker.py
==================
Zero-false-positive multi-layer novelty verification against real baseline source.

Combines deterministic AST/source checks with conceptual TF-IDF semantic similarity:
  1. Target module existence check (e.g. does `click/normalizers.py` exist?)
  2. Symbol definition check across all production modules (AST for Python, parser for TS/C++)
  3. Target class method / __init__ signature / attribute check
  4. Keyword + test-name scan across production and test trees
  5. Semantic / conceptual TF-IDF cosine similarity check against existing module & symbol corpora
"""

from __future__ import annotations

import ast
import logging
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from taskforge.repository_intelligence.repo_adapters import (
    JsonCppRepositoryAdapter,
    ZodRepositoryAdapter,
)

logger = logging.getLogger(__name__)

_SKIP_DIRS = {
    ".git", ".venv", "venv", ".tox", "__pycache__",
    ".pytest_cache", "build", "dist", "examples", "docs", "node_modules",
}

_STOP_TOKENS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "when", "where",
    "self", "cls", "return", "none", "true", "false", "def", "class", "import",
    "export", "const", "function", "void", "bool", "int", "str", "string",
    "number", "unknown", "public", "private", "virtual", "override", "using",
    "namespace", "struct", "test", "assert", "click", "zod", "json", "jsoncpp",
}


def _tokenize_concepts(text: str) -> list[str]:
    """Split snake_case and camelCase identifiers plus prose into normalized concept tokens."""
    # Insert boundary before uppercase letters inside camelCase/PascalCase tokens
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    raw_tokens = re.findall(r"[A-Za-z][A-Za-z0-9]{1,}", spaced)
    tokens: list[str] = []
    for tok in raw_tokens:
        for sub in tok.split("_"):
            low = sub.lower()
            if len(low) >= 3 and low not in _STOP_TOKENS:
                tokens.append(low)
    return tokens


@dataclass
class NoveltyResult:
    task_id: str
    is_novel: bool
    confidence: float
    evidence_for_novelty: list[str]
    evidence_against_novelty: list[str]
    verdict: str
    checks: dict = field(default_factory=dict)


class NoveltyChecker:
    """Strict AST + source + semantic novelty verifier against real baseline repository."""

    def __init__(self, repo_path: Path, language: str | None = None) -> None:
        self.repo_path = Path(repo_path).resolve()
        self.language = language or self._detect_language()
        self._prod_files, self._test_files = self._partition_files()
        self._concept_docs: list[tuple[str, Counter[str]]] = []

    def _detect_language(self) -> str:
        if (self.repo_path / "package.json").is_file() and (
            any((self.repo_path / "src").rglob("*.ts")) if (self.repo_path / "src").is_dir() else False
        ):
            return "typescript"
        if (self.repo_path / "CMakeLists.txt").is_file() and (
            (self.repo_path / "include").is_dir() or any(self.repo_path.rglob("*.cpp"))
        ):
            return "cpp"
        return "python"

    def _partition_files(self) -> tuple[list[Path], list[Path]]:
        if self.language == "typescript":
            ad = ZodRepositoryAdapter()
            return ad.discover_source_files(self.repo_path), ad.discover_test_files(self.repo_path)
        if self.language == "cpp":
            ad = JsonCppRepositoryAdapter()
            return ad.discover_source_files(self.repo_path), ad.discover_test_files(self.repo_path)

        src_dir = self.repo_path / "src"
        tests_dir = self.repo_path / "tests"
        if src_dir.is_dir() and any(src_dir.rglob("*.py")):
            prod = sorted(
                p for p in src_dir.rglob("*.py")
                if not any(part in _SKIP_DIRS for part in p.relative_to(self.repo_path).parts)
            )
            tests = (
                sorted(
                    p for p in tests_dir.rglob("*.py")
                    if not any(part in _SKIP_DIRS for part in p.relative_to(self.repo_path).parts)
                )
                if tests_dir.is_dir()
                else []
            )
            return prod, tests

        all_py = sorted(
            p for p in self.repo_path.rglob("*.py")
            if not any(part in _SKIP_DIRS for part in p.relative_to(self.repo_path).parts)
        )
        prod: list[Path] = []
        tests: list[Path] = []
        for p in all_py:
            rel = p.relative_to(self.repo_path).parts
            if (
                (len(rel) > 1 and rel[0] in {"tests", "test"})
                or p.name.startswith("test_")
                or p.name.endswith("_test.py")
                or p.name == "conftest.py"
            ):
                tests.append(p)
            else:
                prod.append(p)
        return prod, tests

    def check(
        self,
        task_id: str,
        feature_keywords: list[str],
        feature_symbols: list[str],
        test_names: list[str],
        target_modules: list[str] | None = None,
        target_signatures: list[tuple[str, str]] | None = None,
        concept_text: str = "",
        semantic_threshold: float = 0.78,
    ) -> NoveltyResult:
        """
        Parameters
        ----------
        task_id            : e.g. "CLICK-001"
        feature_keywords   : exact terms/identifiers that must not exist in prod code
        feature_symbols    : class/function names the new feature introduces
        test_names         : test function names that must not already exist
        target_modules     : relative module paths (e.g. ["src/click/precedence.py"])
        target_signatures  : (ClassName, member_or_param_name) pairs that must not exist
        concept_text       : natural-language feature specification for semantic similarity
        semantic_threshold : cosine similarity threshold above which conceptual overlap flags
        """
        evidence_for: list[str] = []
        evidence_against: list[str] = []

        # 1. Module existence check
        module_hits: list[str] = []
        for rel_mod in target_modules or []:
            if (self.repo_path / rel_mod).exists():
                module_hits.append(rel_mod)
        if module_hits:
            evidence_against.append(f"Target module(s) already exist: {module_hits}")
        elif target_modules:
            evidence_for.append(f"Target modules {target_modules} do not exist in baseline")

        # 2. Symbol check (functions, classes, methods, types)
        symbol_hits = self._symbol_scan(feature_symbols)
        if symbol_hits:
            evidence_against.append(
                f"Symbol(s) {symbol_hits} already defined in production AST"
            )
        else:
            evidence_for.append(f"Symbols {feature_symbols} absent from production AST")

        # 3. Target class method / __init__ param / attribute check
        sig_hits = self._signature_scan(target_signatures or [])
        if sig_hits:
            evidence_against.append(
                f"Class member/parameter(s) {sig_hits} already present in baseline AST"
            )
        elif target_signatures:
            evidence_for.append(
                f"Extension hook signatures {target_signatures} absent from target classes"
            )

        # 4. Keyword scan in production source
        keyword_hits = self._keyword_scan(feature_keywords)
        if keyword_hits:
            evidence_against.append(
                f"Keyword(s) {keyword_hits} found in production source"
            )
        else:
            evidence_for.append(
                f"Keywords {feature_keywords} absent across {len(self._prod_files)} source files"
            )

        # 5. Test scan
        test_hits = self._test_scan(test_names)
        if test_hits:
            evidence_against.append(f"Test name(s) {test_hits} already exist in tests/")
        else:
            evidence_for.append(
                f"Test functions {test_names} absent across {len(self._test_files)} test files"
            )

        # 6. Conceptual / Semantic TF-IDF similarity scan against baseline modules & symbol docs
        sem_info = self._semantic_similarity_check(concept_text, threshold=semantic_threshold)
        if sem_info["collision"]:
            evidence_against.append(
                f"High conceptual similarity ({sem_info['max_similarity']:.3f} >= {semantic_threshold:.2f}) "
                f"with existing unit `{sem_info['nearest_unit']}`"
            )
        elif concept_text.strip():
            evidence_for.append(
                f"Semantic similarity max={sem_info['max_similarity']:.3f} < {semantic_threshold:.2f} "
                f"(nearest baseline concept: {sem_info['nearest_unit']})"
            )

        # Strict zero-false-positive verdict: ANY hit rejects novelty
        has_hard_collision = bool(
            module_hits
            or symbol_hits
            or sig_hits
            or keyword_hits
            or test_hits
            or sem_info["collision"]
        )
        total = len(evidence_for) + len(evidence_against)
        confidence = 0.0 if has_hard_collision else (len(evidence_for) / total if total else 0.0)
        is_novel = not has_hard_collision and confidence == 1.0

        verdict = (
            f"NOVEL (confidence={confidence:.2f})"
            if is_novel
            else f"REJECTED_ALREADY_EXISTS (confidence={confidence:.2f})"
        )

        logger.info("[NoveltyChecker] %s — %s", task_id, verdict)
        return NoveltyResult(
            task_id=task_id,
            is_novel=is_novel,
            confidence=round(confidence, 3),
            evidence_for_novelty=evidence_for,
            evidence_against_novelty=evidence_against,
            verdict=verdict,
            checks={
                "module_hits": module_hits,
                "symbol_hits": symbol_hits,
                "signature_hits": sig_hits,
                "keyword_hits": keyword_hits,
                "test_hits": test_hits,
                "semantic_similarity": sem_info,
                "prod_files_scanned": len(self._prod_files),
                "test_files_scanned": len(self._test_files),
                "language": self.language,
            },
        )

    def _keyword_scan(self, keywords: list[str]) -> list[str]:
        found = []
        for kw in keywords:
            pattern = re.compile(r"\b" + re.escape(kw) + r"\b")
            for path in self._prod_files:
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                    if pattern.search(text):
                        found.append(f"{kw}@{path.name}")
                        break
                except OSError:
                    pass
        return found

    def _symbol_scan(self, symbols: list[str]) -> list[str]:
        defined: set[str] = set()
        if self.language == "python":
            for path in self._prod_files:
                try:
                    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        defined.add(node.name)
        elif self.language == "typescript":
            decl_re = re.compile(
                r"\b(?:export\s+)?(?:abstract\s+)?(?:class|interface|type|enum|function|const)\s+([A-Za-z_][A-Za-z0-9_]*)"
            )
            for path in self._prod_files:
                text = path.read_text(encoding="utf-8", errors="replace")
                defined.update(decl_re.findall(text))
        else:
            decl_re = re.compile(
                r"\b(?:class|struct|enum(?:\s+class)?)\s+([A-Za-z_][A-Za-z0-9_]*)|"
                r"\b[A-Za-z_][A-Za-z0-9_:<>\s*&]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^;{}]*\)\s*(?:const)?\s*[{;]"
            )
            for path in self._prod_files:
                text = path.read_text(encoding="utf-8", errors="replace")
                for g1, g2 in decl_re.findall(text):
                    if g1:
                        defined.add(g1)
                    if g2:
                        defined.add(g2)
        return [s for s in symbols if s in defined]

    def _signature_scan(self, signatures: list[tuple[str, str]]) -> list[str]:
        if not signatures:
            return []
        class_members: dict[str, set[str]] = {}
        if self.language == "python":
            for path in self._prod_files:
                try:
                    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, ast.ClassDef):
                        members = class_members.setdefault(node.name, set())
                        for item in node.body:
                            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                                members.add(item.name)
                                if item.name == "__init__":
                                    for arg in item.args.args + item.args.kwonlyargs:
                                        members.add(arg.arg)
                            elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                                members.add(item.target.id)
                            elif isinstance(item, ast.Assign):
                                for tgt in item.targets:
                                    if isinstance(tgt, ast.Name):
                                        members.add(tgt.id)
        else:
            cls_hdr = re.compile(r"\b(?:class|struct)\s+([A-Za-z_][A-Za-z0-9_]*)[^;{]*\{")
            meth_re = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
            for path in self._prod_files:
                text = path.read_text(encoding="utf-8", errors="replace")
                for m in cls_hdr.finditer(text):
                    cls_name = m.group(1)
                    snippet = text[m.end() : m.end() + 4000]
                    class_members.setdefault(cls_name, set()).update(meth_re.findall(snippet))
        hits = []
        for cls_name, member in signatures:
            if member in class_members.get(cls_name, set()):
                hits.append(f"{cls_name}.{member}")
        return hits

    def _test_scan(self, test_names: list[str]) -> list[str]:
        defined: set[str] = set()
        if self.language == "python":
            for path in self._test_files:
                try:
                    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        defined.add(node.name)
        else:
            # Look for exact test description strings or C++/TS test function names
            all_test_text = "\n".join(
                p.read_text(encoding="utf-8", errors="replace") for p in self._test_files
            )
            return [t for t in test_names if t in all_test_text]
        return [t for t in test_names if t in defined]

    def _build_concept_corpus(self) -> list[tuple[str, Counter[str]]]:
        if self._concept_docs:
            return self._concept_docs
        docs: list[tuple[str, Counter[str]]] = []
        for path in self._prod_files:
            rel = path.relative_to(self.repo_path).as_posix()
            text = path.read_text(encoding="utf-8", errors="replace")
            if self.language == "python":
                try:
                    tree = ast.parse(text)
                    mod_tokens = _tokenize_concepts(rel + " " + (ast.get_docstring(tree) or ""))
                    if mod_tokens:
                        docs.append((rel, Counter(mod_tokens)))
                    for node in ast.walk(tree):
                        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                            if node.name.startswith("_") and not node.name.startswith("__"):
                                continue
                            doc = ast.get_docstring(node) or ""
                            arg_names = ""
                            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                                arg_names = " ".join(a.arg for a in node.args.args + node.args.kwonlyargs)
                            toks = _tokenize_concepts(f"{node.name} {arg_names} {doc}")
                            if len(toks) >= 2:
                                docs.append((f"{rel}::{node.name}", Counter(toks)))
                    continue
                except SyntaxError:
                    pass
            toks = _tokenize_concepts(rel + " " + text[:20000])
            if toks:
                docs.append((rel, Counter(toks)))
        self._concept_docs = docs
        return docs

    def _semantic_similarity_check(self, concept_text: str, threshold: float = 0.78) -> dict:
        if not concept_text.strip():
            return {
                "executed": False,
                "max_similarity": 0.0,
                "threshold": threshold,
                "nearest_unit": None,
                "top_matches": [],
                "collision": False,
            }
        q_tokens = Counter(_tokenize_concepts(concept_text))
        if not q_tokens:
            return {
                "executed": False,
                "max_similarity": 0.0,
                "threshold": threshold,
                "nearest_unit": None,
                "top_matches": [],
                "collision": False,
            }
        docs = self._build_concept_corpus()
        if not docs:
            return {
                "executed": True,
                "max_similarity": 0.0,
                "threshold": threshold,
                "nearest_unit": None,
                "top_matches": [],
                "collision": False,
            }

        n_docs = len(docs) + 1
        df: Counter[str] = Counter()
        for _, d_cnt in docs:
            df.update(d_cnt.keys())
        df.update(q_tokens.keys())

        def _tfidf(cnt: Counter[str]) -> dict[str, float]:
            vec = {
                tok: (1.0 + math.log(freq)) * (math.log((n_docs + 1) / (df[tok] + 1)) + 1.0)
                for tok, freq in cnt.items()
            }
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            return {tok: v / norm for tok, v in vec.items()}

        q_vec = _tfidf(q_tokens)
        scored: list[tuple[float, str]] = []
        for label, d_cnt in docs:
            d_vec = _tfidf(d_cnt)
            sim = sum(q_vec[t] * d_vec.get(t, 0.0) for t in q_vec)
            scored.append((sim, label))
        scored.sort(reverse=True)
        top = [{"unit": lbl, "similarity": round(score, 4)} for score, lbl in scored[:3]]
        max_sim, nearest = scored[0]
        return {
            "executed": True,
            "max_similarity": round(max_sim, 4),
            "threshold": threshold,
            "nearest_unit": nearest,
            "top_matches": top,
            "collision": max_sim >= threshold,
        }
