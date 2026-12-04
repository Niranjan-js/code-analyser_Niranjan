import hashlib
import hmac

def verify_sig(secret: bytes, msg: bytes, sig: str) -> bool:
    expected = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)
