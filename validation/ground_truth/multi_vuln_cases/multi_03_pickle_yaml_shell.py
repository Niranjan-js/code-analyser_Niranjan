import pickle
import subprocess
import yaml

def process(raw_b: bytes, raw_y: str, cmd: str):
    a = pickle.loads(raw_b)
    b = yaml.load(raw_y)
    c = subprocess.run(cmd, shell=True)
    return a, b, c
