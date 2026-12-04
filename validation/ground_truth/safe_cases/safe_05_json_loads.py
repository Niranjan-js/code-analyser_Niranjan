import json

def parse_payload(raw: str) -> dict:
    return json.loads(raw)
