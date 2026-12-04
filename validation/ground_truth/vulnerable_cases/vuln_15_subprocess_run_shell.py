import subprocess

def list_dir(path: str):
    return subprocess.run(f"ls {path}", shell=True, capture_output=True)
