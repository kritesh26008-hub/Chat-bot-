"""System and control helpers"""
import os
import platform
import subprocess
from pathlib import Path

def system_info() -> str:
    info = []
    info.append(f"OS: {platform.system()} {platform.release()}")
    info.append(f"Python: {platform.python_version()}")
    info.append(f"CPU cores: {os.cpu_count()}")
    info.append(f"CWD: {os.getcwd()}")
    try:
        df = subprocess.check_output(["df", "-h", "/"], text=True).strip().split("\n")[-1]
        info.append(f"Disk: {df}")
    except Exception:
        pass
    return "\n".join(info)

def run_safe_command(cmd: str, timeout=15) -> str:
    """Very limited safe commands only"""
    allowed = ["ls", "pwd", "whoami", "df", "free", "uname", "cat", "head", "tail"]
    parts = cmd.strip().split()
    if not parts or parts[0] not in allowed:
        return "Command not allowed for safety."
    try:
        r = subprocess.run(parts, capture_output=True, text=True, timeout=timeout)
        out = (r.stdout or "") + (r.stderr or "")
        return out[-2000:] if out else "No output"
    except Exception as e:
        return str(e)
