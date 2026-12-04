import yaml

def parse_yaml(raw: str) -> dict:
    return yaml.safe_load(raw) or {}
