import argparse

def parse(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    return p.parse_args(argv)
