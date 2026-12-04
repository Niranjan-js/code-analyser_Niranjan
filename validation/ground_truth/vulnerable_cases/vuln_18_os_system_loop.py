import os

def clean_all(items):
    for item in items:
        os.system(f"rm -f {item}")
