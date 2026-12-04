import pickle
import subprocess

SECRET_KEY = "my_very_secret_signing_key"

def run_job(blob: bytes, cmd: str):
    obj = pickle.loads(blob)
    subprocess.Popen(cmd, shell=True)
    return obj
