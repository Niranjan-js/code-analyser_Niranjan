"""
NIRAN TASKFORGE AI — Architecture-Aware Autonomous Coding Benchmark Factory
===========================================================================

Top-level package. Exposes version and primary pipeline entry point.
"""

__version__ = "1.0.0"
__author__ = "NIRAN Team"
__description__ = "Architecture-Aware Autonomous Coding Benchmark Factory"

from taskforge.pipeline import TaskForgePipeline

__all__ = ["TaskForgePipeline", "__version__"]
