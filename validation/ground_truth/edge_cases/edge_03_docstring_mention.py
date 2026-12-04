def validate(x: int) -> bool:
    """Rejects unsafe strings instead of calling eval(x) or os.system(x)."""
    return isinstance(x, int) and x >= 0
