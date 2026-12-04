import base64
import pickle

def parse_cookie(cookie: str):
    return pickle.loads(base64.b64decode(cookie))
