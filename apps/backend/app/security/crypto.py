"""AES-256-GCM encryption for social tokens, with key ids so keys can be rotated.

TOKEN_ENCRYPTION_KEYS="k2:<base64 32 bytes>,k1:<base64 32 bytes>"
The first key encrypts new data; every listed key can still decrypt old data.
"""

import base64
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings
from app.errors import AppError


class CryptoError(AppError):
    status_code, code = 500, "crypto_error"


def generate_key() -> str:
    return base64.b64encode(os.urandom(32)).decode()


def _load_keys(raw: str) -> list[tuple[str, bytes]]:
    keys: list[tuple[str, bytes]] = []
    for part in [p.strip() for p in raw.split(",") if p.strip()]:
        key_id, _, b64 = part.partition(":")
        key = base64.b64decode(b64)
        if not key_id or len(key) != 32:
            raise CryptoError("TOKEN_ENCRYPTION_KEYS entries must look like id:<base64 of 32 bytes>")
        keys.append((key_id, key))
    return keys


def _keys() -> list[tuple[str, bytes]]:
    keys = _load_keys(get_settings().token_encryption_keys.get_secret_value())
    if not keys:
        raise CryptoError("TOKEN_ENCRYPTION_KEYS is not set; cannot store social tokens")
    return keys


def encrypt(plaintext: str, aad: str = "") -> str:
    key_id, key = _keys()[0]
    nonce = os.urandom(12)
    ct = AESGCM(key).encrypt(nonce, plaintext.encode(), aad.encode())
    return f"{key_id}.{base64.urlsafe_b64encode(nonce + ct).decode()}"


def decrypt(token: str, aad: str = "") -> str:
    key_id, _, blob = token.partition(".")
    key = dict(_keys()).get(key_id)
    if key is None:
        raise CryptoError(f"Unknown encryption key id: {key_id}")
    raw = base64.urlsafe_b64decode(blob)
    try:
        return AESGCM(key).decrypt(raw[:12], raw[12:], aad.encode()).decode()
    except InvalidTag as exc:
        raise CryptoError("Could not decrypt token (wrong key or tampered data)") from exc
