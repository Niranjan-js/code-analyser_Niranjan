import os

TOKEN_ENV_NAME = "MYAPP_AUTH_TOKEN"

def read_token() -> str:
    return os.environ.get(TOKEN_ENV_NAME, "")
