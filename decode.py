"""Advanced decoding and encoding tools"""
import base64
import binascii
import hashlib
import urllib.parse
import re
from typing import Optional

def try_base64(data: str) -> str:
    try:
        # Pad if needed
        missing = len(data) % 4
        if missing:
            data += "=" * (4 - missing)
        decoded = base64.b64decode(data).decode("utf-8", errors="ignore")
        return decoded
    except Exception:
        return ""

def try_hex(data: str) -> str:
    try:
        clean = re.sub(r"[^0-9a-fA-F]", "", data)
        if len(clean) % 2:
            clean = clean[:-1]
        return bytes.fromhex(clean).decode("utf-8", errors="ignore")
    except Exception:
        return ""

def rot13(text: str) -> str:
    return text.translate(str.maketrans(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
        "NOPQRSTUVWXYZABCDEFGHIJKLMnopqrstuvwxyzabcdefghijklm"
    ))

def xor_decode(data: str, key: int = 0x42) -> str:
    try:
        if data.startswith("0x") or all(c in "0123456789abcdefABCDEF" for c in data.replace(" ", "")):
            raw = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", data))
        else:
            raw = data.encode()
        return bytes(b ^ key for b in raw).decode("utf-8", errors="ignore")
    except Exception:
        return ""

def auto_decode(text: str) -> str:
    """Try common decodings and return best results"""
    results = []
    text = text.strip()
    
    # Base64
    b64 = try_base64(text)
    if b64 and len(b64) > 5 and any(c.isprintable() for c in b64[:50]):
        results.append(f"Base64 → {b64[:500]}")
    
    # Hex
    hx = try_hex(text)
    if hx and len(hx) > 3:
        results.append(f"Hex → {hx[:500]}")
    
    # URL
    try:
        url = urllib.parse.unquote(text)
        if url != text:
            results.append(f"URL decode → {url[:500]}")
    except Exception:
        pass
    
    # ROT13
    r13 = rot13(text)
    if r13 != text and any(c.isalpha() for c in r13):
        results.append(f"ROT13 → {r13[:300]}")
    
    if not results:
        return "No common encoding detected."
    return "\n".join(results)

def hash_text(text: str, algo: str = "sha256") -> str:
    h = hashlib.new(algo)
    h.update(text.encode())
    return h.hexdigest()
