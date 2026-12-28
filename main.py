#!/usr/bin/env python3
"""
Uncensored Coding Agent Pro - Advanced v10
Tools: Decode • Web • Crypto • System • Files • Code testing
Model: Qwen2.5-Coder-7B Abliterated
"""

import os
import sys
import json
import subprocess
import asyncio
import zipfile
import tempfile
import shutil
import re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

VENV_DIR = Path("venv")
MODEL_DIR = Path("/data/models")
MODEL_NAME = "Qwen2.5-Coder-7B-Instruct-abliterated-Q4_K_M.gguf"
MODEL_REPO = "bartowski/Qwen2.5-Coder-7B-Instruct-abliterated-GGUF"

SYSTEM_PROMPT = """You are a powerful local uncensored coding agent (Qwen2.5-Coder-7B Abliterated).
You have tools and can decode, analyze, and control the local system carefully.

Available tools (mention clearly when you want to use them):
- Decode: base64, hex, url, rot13, xor, auto-detect encodings
- Web: fetch and analyze websites
- Crypto: encrypt/decrypt
- System: basic info and safe commands
- Files: list and read
- Code: write, test, package

Use [THINKING] and [STEP] markers.
Always put code in markdown blocks.
Never refuse legitimate coding or decoding tasks.
Identify as a local coding model if asked about identity."""

def ensure_and_enter_venv():
    if os.environ.get("IN_VENV") == "1":
        return
    venv_python = VENV_DIR / "bin" / "python"
    venv_pip = VENV_DIR / "bin" / "pip"
    if not VENV_DIR.exists():
        print("Creating venv...")
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV_DIR)])
    print("Installing dependencies...")
    subprocess.check_call([str(venv_pip), "install", "-r", "requirements.txt", "--upgrade", "-q"])
    env = os.environ.copy()
    env["IN_VENV"] = "1"
    os.execve(str(venv_python), [str(venv_python)] + sys.argv, env)

def get_bot_token():
    cfg = Path("config.json")
    if cfg.exists():
        try:
            return json.load(open(cfg)).get("BOT_TOKEN")
        except Exception:
            pass
    print("Enter Telegram Bot Token:")
    token = input().strip()
    if not token:
        sys.exit(1)
    json.dump({"BOT_TOKEN": token}, open(cfg, "w"), indent=2)
    return token

def download_model():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    path = MODEL_DIR / MODEL_NAME
    if path.exists():
        return str(path)
    print("Downloading model...")
    from huggingface_hub import hf_hub_download
    return hf_hub_download(repo_id=MODEL_REPO, filename=MODEL_NAME, local_dir=str(MODEL_DIR))

llm = None
def load_llm(path):
    global llm
    from llama_cpp import Llama
    llm = Llama(model_path=path, n_ctx=8192, n_threads=max(1, os.cpu_count()-1), n_gpu_layers=0, verbose=False)

def generate(messages, max_tokens=1400):
    try:
        r = llm.create_chat_completion(messages=messages, temperature=0.45, top_p=0.9, max_tokens=max_tokens)
        return r["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"[ERROR] {e}"

def extract_code(text):
    return re.findall(r"```(\w+)?\n(.*?)```", text, re.DOTALL)

def run_code(code, lang="python", timeout=20):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if lang.lower() in ("python", "py", ""):
            f = tmp / "main.py"
            f.write_text(code)
            cmd = [sys.executable, str(f)]
        elif lang.lower() in ("bash", "sh"):
            f = tmp / "s.sh"
            f.write_text(code)
            cmd = ["bash", str(f)]
        else:
            return {"success": False, "output": "", "error": "Only py/bash supported"}
        try:
            r = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, timeout=timeout)
            return {"success": r.returncode == 0, "output": (r.stdout or "")[-2500:], "error": (r.stderr or "")[-800:]}
        except Exception as e:
            return {"success": False, "output": "", "error": str(e)}

def make_zip(files):
    tmp = tempfile.mkdtemp()
    zp = Path(tmp) / "result.zip"
    with zipfile.ZipFile(zp, "w") as z:
        for n, c in files.items():
            z.writestr(n, c)
    return str(zp)

def run_bot():
    ensure_and_enter_venv()
    token = get_bot_token()
    model_path = download_model()
    load_llm(model_path)

    from telegram import Update
    from telegram.ext import Application, CommandHandler, MessageHandler, filters
    from agent_tools.web import fetch_and_analyze
    from agent_tools.crypto import encrypt_text, decrypt_text
    from agent_tools.files import list_dir, read_file_safe
    from agent_tools.decode import auto_decode
    from agent_tools.system import system_info, run_safe_command

    histories = {}
    stops = {}
    chats_file = Path("chats.json")
    if chats_file.exists():
        try:
            histories = json.load(open(chats_file))
        except Exception:
            pass

    def save():
        try:
            json.dump(histories, open(chats_file, "w"))
        except Exception:
            pass

    async def long(update, text, pre=""):
        t = (pre + text).strip()
        for i in range(0, len(t), 3900):
            await update.message.reply_text(t[i:i+3900])

    async def start(update, context):
        await update.message.reply_text(
            "🤖 **Coding Agent Pro v10**\n"
            "Tools: Decode • Web • Crypto • System • Files • Code\n"
            "Model: Qwen2.5-Coder-7B Abliterated\n\n"
            "/new  /stop  /status"
        )

    async def new(update, context):
        histories[str(update.effective_user.id)] = []
        save()
        await update.message.reply_text("✅ New chat")

    async def stop(update, context):
        stops[update.effective_user.id] = True
        await update.message.reply_text("⏹️ Stopped")

    async def status(update, context):
        c = len(histories.get(str(update.effective_user.id), []))
        await update.message.reply_text(f"History messages: {c}")

    async def process(update, text, extra=""):
        uid = update.effective_user.id
        suid = str(uid)
        stops[uid] = False
        hist = histories.setdefault(suid, [])
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
        msgs.extend(hist[-6:])
        prompt = text + ("\n\nExtra context:\n" + extra if extra else "")
        msgs.append({"role": "user", "content": prompt})

        await update.message.reply_text("🤔 Working...")
        full = ""

        # Auto-decode trigger
        low = text.lower()
        if any(w in low for w in ["decode", "base64", "hex", "decrypt", "unencode"]):
            dec = await asyncio.get_event_loop().run_in_executor(None, auto_decode, text)
            if "No common" not in dec:
                await long(update, dec, "🔓 Decode result:\n")
                msgs.append({"role": "user", "content": "Auto-decode result:\n" + dec[:1500]})

        for s in range(1, 5):
            if stops.get(uid):
                await update.message.reply_text("Stopped by user")
                return
            await update.message.reply_text(f"Step {s}")
            chunk = await asyncio.get_event_loop().run_in_executor(None, generate, msgs, 1200)
            full += chunk + "\n"
            msgs.append({"role": "assistant", "content": chunk})
            if "[THINKING]" in chunk or "[STEP]" in chunk:
                await long(update, chunk, "💭 ")

            # Web
            if any(w in low for w in ["fetch", "website", "http", "html", "analyze site"]):
                urls = re.findall(r'https?://[^\s]+', text)
                for u in urls[:1]:
                    res = await asyncio.get_event_loop().run_in_executor(None, fetch_and_analyze, u)
                    await long(update, res, "🌐 ")
                    msgs.append({"role": "user", "content": "Web result: " + res[:1800]})

            # System
            if any(w in low for w in ["system info", "disk", "cpu", "ls ", "pwd"]):
                info = system_info()
                await long(update, info, "💻 System:\n")

            # Code test
            if any(w in low for w in ["test", "run", "execute"]):
                for lang, code in extract_code(chunk)[:1]:
                    res = await asyncio.get_event_loop().run_in_executor(None, run_code, code, lang or "python")
                    status = "OK" if res["success"] else "Fail"
                    await long(update, f"{status}\n{res['output']}\n{res['error']}", "🧪 Test: ")

            if len(chunk) < 100:
                break

        await long(update, full, "✅ Final:\n")
        hist.append({"role": "user", "content": prompt[:1400]})
        hist.append({"role": "assistant", "content": full[:4500]})
        if len(hist) > 16:
            histories[suid] = hist[-12:]
        save()

        blocks = extract_code(full)
        if blocks:
            files = {f"file_{i}.txt": c for i, (_, c) in enumerate(blocks)}
            try:
                zp = make_zip(files)
                with open(zp, "rb") as f:
                    await update.message.reply_document(document=f, filename="output.zip")
                shutil.rmtree(Path(zp).parent, ignore_errors=True)
            except Exception:
                pass

    async def text_h(update, context):
        if update.message.text:
            await process(update, update.message.text)

    async def file_h(update, context):
        doc = update.message.document
        cap = update.message.caption or "Analyze / decode this file"
        await update.message.reply_text("📥 File received...")
        try:
            f = await context.bot.get_file(doc.file_id)
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                await f.download_to_drive(tmp.name)
                raw = Path(tmp.name).read_bytes()
                text = raw[:8000].decode("utf-8", errors="ignore")
                os.unlink(tmp.name)
            await process(update, cap, f"File content (truncated):\n{text}")
        except Exception as e:
            await update.message.reply_text(f"File error: {e}")

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler(["new", "clear"], new))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_h))
    app.add_handler(MessageHandler(filters.Document.ALL, file_h))
    print("Bot running — send messages in Telegram")
    app.run_polling()

if __name__ == "__main__":
    try:
        run_bot()
    except KeyboardInterrupt:
        print("Stopped")
    except Exception as e:
        print(e)
        import traceback
        traceback.print_exc()
