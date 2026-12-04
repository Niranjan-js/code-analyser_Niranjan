from contextlib import contextmanager

@contextmanager
def open_utf8(path):
    with open(path, "r", encoding="utf-8") as fh:
        yield fh
