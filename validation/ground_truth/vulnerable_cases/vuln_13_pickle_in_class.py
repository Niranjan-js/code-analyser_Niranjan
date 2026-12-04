import pickle

class Cache:
    def decode(self, raw: bytes):
        return pickle.loads(raw)
