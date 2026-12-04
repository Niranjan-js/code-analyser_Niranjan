import subprocess

def spawn_worker(arg: str):
    return subprocess.Popen(["python", "-c", "print(1)", arg])
