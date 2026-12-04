from os import system

def run_cli(arg: str) -> int:
    return system(f"echo {arg}")
