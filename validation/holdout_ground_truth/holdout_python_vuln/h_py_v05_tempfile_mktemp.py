import tempfile

def staging_path() -> str:
    return tempfile.mktemp(prefix="taskforge_")
