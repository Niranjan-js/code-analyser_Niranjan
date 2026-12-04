"""
repository_intelligence/__init__.py
"""

from taskforge.repository_intelligence.repo_adapters import (
    ADAPTER_REGISTRY,
    BaseRepositoryAdapter,
    ClickRepositoryAdapter,
    JsonCppRepositoryAdapter,
    ZodRepositoryAdapter,
    get_repository_adapter,
)
from taskforge.repository_intelligence.git_analyzer import GitAnalyzer, GitBaseline
from taskforge.repository_intelligence.ast_analyzer import ASTAnalyzer, ASTReport
from taskforge.repository_intelligence.dependency_analyzer import (
    DependencyAnalyzer,
    DependencyReport,
)
from taskforge.repository_intelligence.architecture_adapter import (
    ArchitectureAdapter,
    ArchitectureIR,
)
from taskforge.repository_intelligence.intelligence_report import IntelligenceReport

__all__ = [
    "ADAPTER_REGISTRY",
    "BaseRepositoryAdapter",
    "ClickRepositoryAdapter",
    "ZodRepositoryAdapter",
    "JsonCppRepositoryAdapter",
    "get_repository_adapter",
    "GitAnalyzer",
    "GitBaseline",
    "ASTAnalyzer",
    "ASTReport",
    "DependencyAnalyzer",
    "DependencyReport",
    "ArchitectureAdapter",
    "ArchitectureIR",
    "IntelligenceReport",
]
