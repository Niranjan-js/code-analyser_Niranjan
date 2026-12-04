import yaml

def load_cfg(raw: str):
    return yaml.load(raw, Loader=yaml.Loader)
