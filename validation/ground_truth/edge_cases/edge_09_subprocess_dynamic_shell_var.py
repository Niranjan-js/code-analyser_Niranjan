import subprocess

def version():
    use_shell = False
    return subprocess.run(["git", "--version"], shell=False)
