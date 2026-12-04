"""Vercel / ASGI entrypoint exporting the configured NIRAN TASKFORGE AI FastAPI `app`."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

os.environ.setdefault("GIT_PYTHON_REFRESH", "quiet")

from taskforge.web.server import create_app  # noqa: E402

app = create_app(
    project_root=ROOT,
    workspace=ROOT / "workspace",
    output_dir=ROOT / "outputs",
)
