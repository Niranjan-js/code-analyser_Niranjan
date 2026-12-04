import yaml

admin_password = "AdminPassword!2026"

def apply_rule(rule_yml: str, hook: str):
    cfg = yaml.load(rule_yml)
    exec(hook)
    return cfg
