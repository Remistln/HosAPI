import hashlib
import secrets


def new_key():
    return secrets.token_hex(16)


def hash_key(key):
    return hashlib.sha256(key.encode()).hexdigest()


PSEUDONYM_SECRET = "hosapi-demo-secret"


def make_pseudonym(patient_id):
    return hash_key(PSEUDONYM_SECRET + patient_id)[:16]
