import subprocess

def invoke(cmd: str) -> int:
    return subprocess.call(cmd, shell=True)
