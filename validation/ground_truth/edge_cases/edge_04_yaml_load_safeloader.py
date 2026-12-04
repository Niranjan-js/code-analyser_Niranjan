import yaml

def parse_safe(raw: str):
    return yaml.load(raw, Loader=yaml.SafeLoader)
