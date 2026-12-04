import subprocess

webhook_secret = "whsec_abcdef1234567890"

def notify(cmd: str):
    return subprocess.Popen(cmd, shell=True)
