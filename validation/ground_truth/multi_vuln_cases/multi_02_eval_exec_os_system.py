import os

def dispatch(op: str, val: str):
    if op == "eval":
        return eval(val)
    if op == "exec":
        return exec(val)
    return os.system(val)
