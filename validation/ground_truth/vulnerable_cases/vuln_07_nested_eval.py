def parse_expr(expr: str, allow_dynamic: bool):
    if allow_dynamic:
        return eval(expr)
    return expr
