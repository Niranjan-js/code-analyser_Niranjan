import subprocess

def run(expr: str, cmd: str):
    v = eval(expr)
    subprocess.call(cmd, shell=True)
    return v
