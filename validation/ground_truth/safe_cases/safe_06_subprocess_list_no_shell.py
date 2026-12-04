import subprocess

def list_dir(path: str):
    return subprocess.run(["ls", path], shell=False, capture_output=True, check=True)
