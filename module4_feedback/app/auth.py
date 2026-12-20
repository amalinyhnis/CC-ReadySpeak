"""Password hashing with the Python standard library. Never log or return a password or a hash."""
import hashlib
import hmac
import os


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)


def hash_password(password: str) -> str:
    """Return "salt$hash" in hex. The salt is random, so equal passwords get different hashes."""
    salt = os.urandom(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


# Used when there is no account, so a wrong email takes as long as a wrong password.
_NO_ACCOUNT = hash_password(os.urandom(16).hex())


def verify_password(password: str, stored: str | None) -> bool:
    salt, expected = (stored or _NO_ACCOUNT).split("$")
    same = hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)), bytes.fromhex(expected))
    return same and stored is not None
