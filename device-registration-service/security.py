import hashlib
import secrets


def generate_token() -> str:
    """Generate a random 64-char hex token."""
    return secrets.token_hex(32)


def hash_token(token: str) -> str:
    """Hash a token using SHA-256 for secure storage."""
    return hashlib.sha256(token.encode()).hexdigest()


def verify_token(plain_token: str, token_hash: str) -> bool:
    """Check if a plaintext token matches its hash."""
    return hash_token(plain_token) == token_hash
