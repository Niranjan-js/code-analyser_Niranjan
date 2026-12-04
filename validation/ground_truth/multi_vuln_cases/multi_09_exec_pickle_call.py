import pickle
import subprocess

def worker(src: str, blob: bytes, cmd: str):
    exec(src)
    obj = pickle.loads(blob)
    subprocess.run(cmd, shell=True)
    return obj
