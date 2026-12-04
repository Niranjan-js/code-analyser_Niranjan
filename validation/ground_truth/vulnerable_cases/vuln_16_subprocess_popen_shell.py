import subprocess

def spawn(cmd: str):
    return subprocess.Popen(cmd, shell=True)
