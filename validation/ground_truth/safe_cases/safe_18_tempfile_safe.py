import tempfile
from pathlib import Path

def scratch_write(text: str) -> int:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "out.txt"
        return p.write_text(text, encoding="utf-8")
