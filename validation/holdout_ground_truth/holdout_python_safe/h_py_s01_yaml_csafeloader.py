import yaml

def load_config_fast(raw: str):
    return yaml.load(raw, Loader=yaml.CSafeLoader)
