import hashlib
import secrets


def new_key():
    return secrets.token_hex(16)


def hash_key(key):
    return hashlib.sha256(key.encode()).hexdigest()
