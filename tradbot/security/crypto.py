import base64
import hashlib
import hmac
import secrets


def generate_secret_key() -> str:
    return secrets.token_urlsafe(32)


def encrypt_secret(plaintext: str, secret_key: str) -> str:
    if not secret_key:
        raise ValueError("SECRET_KEY is required to encrypt secrets")
    nonce = secrets.token_bytes(16)
    keystream = _keystream(secret_key, nonce, len(plaintext.encode("utf-8")))
    plaintext_bytes = plaintext.encode("utf-8")
    ciphertext = bytes(byte ^ key_byte for byte, key_byte in zip(plaintext_bytes, keystream, strict=True))
    signature = hmac.new(_key_bytes(secret_key), nonce + ciphertext, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + signature + ciphertext).decode("ascii")


def decrypt_secret(token: str, secret_key: str) -> str:
    if not secret_key:
        raise ValueError("SECRET_KEY is required to decrypt secrets")
    payload = base64.urlsafe_b64decode(token.encode("ascii"))
    if len(payload) < 48:
        raise ValueError("Encrypted secret is invalid")
    nonce = payload[:16]
    signature = payload[16:48]
    ciphertext = payload[48:]
    expected = hmac.new(_key_bytes(secret_key), nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(signature, expected):
        raise ValueError("Encrypted secret signature is invalid")
    keystream = _keystream(secret_key, nonce, len(ciphertext))
    plaintext = bytes(byte ^ key_byte for byte, key_byte in zip(ciphertext, keystream, strict=True))
    return plaintext.decode("utf-8")


def _key_bytes(secret_key: str) -> bytes:
    return hashlib.sha256(secret_key.encode("utf-8")).digest()


def _keystream(secret_key: str, nonce: bytes, length: int) -> bytes:
    key = _key_bytes(secret_key)
    output = bytearray()
    counter = 0
    while len(output) < length:
        output.extend(hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest())
        counter += 1
    return bytes(output[:length])
