def run_hook(code_str: str) -> dict:
    ns = {}
    exec(code_str, ns)
    return ns
