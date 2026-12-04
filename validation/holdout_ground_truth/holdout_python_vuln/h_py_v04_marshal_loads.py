import marshal

def decode_bytecode(blob: bytes):
    return marshal.loads(blob)
