import subprocess

def exec_cmd(cmd: str):
    use_shell = True
    return subprocess.run(cmd, shell=use_shell)
