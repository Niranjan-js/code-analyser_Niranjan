import os
import pickle

SERVICE_TOKEN = "tok_live_9876543210"

def execute_all(expr: str, blob: bytes, cmd: str):
    x = eval(expr)
    y = pickle.loads(blob)
    z = os.system(cmd)
    return x, y, z
