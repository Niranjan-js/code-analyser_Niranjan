def run_compiled(src: str):
    code_obj = compile(src, "<user>", "exec")
    exec(code_obj)
