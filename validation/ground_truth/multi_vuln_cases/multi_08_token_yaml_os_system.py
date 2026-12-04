import os
import yaml

API_TOKEN = "live_token_abcdef12345"

def bootstrap(raw: str, cmd: str):
    data = yaml.load(raw)
    os.system(cmd)
    return data
