import subprocess

def grep_safe(pattern: str) -> str:
    res = subprocess.run(["grep", "-F", pattern, "app.log"], shell=False, capture_output=True, text=True)
    return res.stdout
