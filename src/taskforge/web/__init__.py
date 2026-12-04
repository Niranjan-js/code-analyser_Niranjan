"""
web package for NIRAN TASKFORGE AI.
==================================
FastAPI backend & Sharp Blueprint web console exposing repository intelligence,
Archify diagrams, novelty-verified tasks, patch diffs, mutation matrices, Harbor
packages, and live pipeline execution streams.
"""

from taskforge.web.server import create_app

__all__ = ["create_app"]
