"""File system helpers"""
from pathlib import Path
import os

def list_dir(path: str = ".") -> str:
    try:
        p = Path(path).resolve()
        items = []
        for item in p.iterdir():
            typ = "DIR" if item.is_dir() else "FILE"
            size = item.stat().st_size if item.is_file() else 0
            items.append(f"{typ} {item.name} ({size} bytes)")
        return "\n".join(items[:50]) or "Empty"
    except Exception as e:
        return f"Error: {e}"

def read_file_safe(path: str, max_chars=8000) -> str:
    try:
        content = Path(path).read_text(encoding="utf-8", errors="ignore")
        return content[:max_chars]
    except Exception as e:
        return f"Cannot read: {e}"
