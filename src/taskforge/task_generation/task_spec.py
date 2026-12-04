"""
task_spec.py
============
Pydantic v2 schema for a single coding benchmark task specification.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class TaskSpec(BaseModel):
    task_id: str = Field(description="Unique task identifier, e.g. CLICK-001")
    title: str = Field(description="Short human-readable title")
    description: str = Field(description="Detailed feature specification")
    feature_area: str = Field(description="Distinct subsystem this feature extends")
    extension_point: str = Field(description="Verified AST class/module extension point")
    acceptance_criteria: list[str] = Field(description="Verifiable acceptance criteria")
    test_strategy: str = Field(description="Testing strategy for feature and regression tests")
    novelty_evidence: list[str] = Field(description="Live-verified evidence that feature is absent")
    difficulty: str = Field(description="easy | medium | hard")
    estimated_loc: int = Field(description="Estimated lines of code for reference implementation")
    base_commit: str = Field(description="Full 40-char SHA of baseline commit")
    repo_url: str = Field(description="Repository URL")
    fail_to_pass_tests: list[str] = Field(description="Exact pytest function names that go FAIL->PASS")
    pass_to_pass_tests: list[str] = Field(description="Existing pytest node IDs that remain PASS")
    archify_grounding: dict = Field(default_factory=dict, description="Source file & line grounding from Archify/AST")
