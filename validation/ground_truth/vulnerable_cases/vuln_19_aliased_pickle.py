import pickle as pkl

def restore(data: bytes):
    return pkl.loads(data)
