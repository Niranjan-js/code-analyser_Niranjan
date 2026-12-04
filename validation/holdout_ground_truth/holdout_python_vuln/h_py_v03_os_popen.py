import os

def disk_usage(path: str) -> str:
    with os.popen(f"du -sh {path}") as p:
        return p.read()
