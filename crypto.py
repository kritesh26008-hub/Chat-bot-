"""Encryption helpers"""
from cryptography.fernet import Fernet
import base64
import hashlib

def generate_key(password: str) -> bytes:
    return base64.urlsafe_b64encode(hashlib.sha256(password.encode()).digest())

def encrypt_text(text: str, password: str) -> str:
    f = Fernet(generate_key(password))
    return f.encrypt(text.encode()).decode()

def decrypt_text(token: str, password: str) -> str:
    try:
        f = Fernet(generate_key(password))
        return f.decrypt(token.encode()).decode()
    except Exception as e:
        return f"Decryption failed: {e}"
