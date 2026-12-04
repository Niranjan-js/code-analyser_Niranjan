def build_rule(rule_expr: str):
    return compile(rule_expr, "<rule>", "eval")
