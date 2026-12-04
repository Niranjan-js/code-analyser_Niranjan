import os

def get_token() -> str:
    return os.environ.get("AUTH_TOKEN", "")
