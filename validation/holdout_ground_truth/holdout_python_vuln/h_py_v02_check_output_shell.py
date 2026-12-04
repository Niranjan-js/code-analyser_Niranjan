import subprocess

class LogTool:
    def grep(self, user_pat: str) -> str:
        return subprocess.check_output(f"grep {user_pat} /var/log/app.log", shell=True, text=True)
