from pathlib import Path

def safe_read(base: Path, name: str) -> str:
    target = (base / name).resolve()
    if not target.is_relative_to(base.resolve()):
        raise ValueError("outside root")
    return target.read_text(encoding="utf-8")
