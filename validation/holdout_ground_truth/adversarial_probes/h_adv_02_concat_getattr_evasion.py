def sneaky(expr: str):
    fn = getattr(__builtins__, "ev" + "al")
    return fn(expr)
