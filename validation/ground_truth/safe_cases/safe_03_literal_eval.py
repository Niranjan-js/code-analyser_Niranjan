import ast

def parse_expr(user_input: str):
    return ast.literal_eval(user_input)
