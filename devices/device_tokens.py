import hashlib
import secrets

DEVICE_TOKEN_BYTES = 32


def generate_device_token() -> str:
    return secrets.token_urlsafe(DEVICE_TOKEN_BYTES)


def hash_device_token(device_token: str) -> str:
    return hashlib.sha256(device_token.encode()).hexdigest()
