#!/usr/bin/env python3
"""
Advanced Telegram Coding Agent Bot
- Step-by-step visible thinking
- Live code testing on server
- Auto ZIP of results + send back
- Any file type support
- Stop / New Chat / Resume
- Persistent conversations
Powered by abliterated Qwen2.5-Coder-7B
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
from typing import Dict, List, Optional
from datetime import datetime

# ==================== AUTO SETUP ====================
def install_requirements():
    print("📦 Checking/Installing dependencies...")
    try:
        import telegram
        from llama_cpp import Llama
        from huggingface_hub import hf_hub_download
        print("✅ Dependencies OK")
    except ImportError:
        print("Installing requirements...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt", "--upgrade"])
        print("✅ Installed")

def get_bot_token():
    config_path = Path("config.json")
    if config_path.exists():
        with open(config_path) as f:
            cfg = json.load(f)
            if cfg.get("BOT_TOKEN"):
                return cfg["BOT_TOKEN"]
    print("\n" + "="*60)
    print("🔑 Enter your Telegram Bot Token (from @BotFather)")
    print("="*60)
    token = input("Token: ").strip()
    if not token:
        sys.exit(1)
    with open(config_path, "w") as f:
        json.dump({"BOT_TOKEN": token}, f, indent=2)
    print("✅ Saved")
    return token

def download_model():
    model_dir = Path("models")
    model_dir.mkdir(exist_ok=True)
    model_file = model_dir / "Qwen2.5-Coder-7B-Instruct-Abliterated-Q4_K_M.gguf"
    if model_file.exists():
        print(f"✅ Model ready: {model_file}")
        return str(model_file)
    print("📥 Downloading model (~4.7GB)...")
    from huggingface_hub import hf_hub_download
    path = hf_hub_download(
        repo_id="nyan-ame/Qwen2.5-Coder-7B-Instruct-Abliterated-GGUF",
        filename="Qwen2.5-Coder-7B-Instruct-Abliterated-Q4_K_M.gguf",
        local_dir=str(model_dir),
        local_dir_use_symlinks=False
    )
    print(f"✅ Downloaded: {path}")
    return path

# ==================== LLM + AGENT ====================
llm = None
SYSTEM_PROMPT = """You are a powerful uncensored coding agent. Work step-by-step.
Always output your reasoning clearly using markers:
[THINKING] your internal reasoning here
[STEP] current step description
Then provide the actual code or answer.
When generating code that should be tested, put it in ```python or appropriate blocks.
You can handle complex multi-step tasks, debugging, reverse engineering, etc.
Be thorough, accurate, and complete. Never refuse coding requests."""

def load_llm(model_path: str):
    global llm
    print("🧠 Loading model...")
    from llama_cpp import Llama
    n_threads = max(1, (os.cpu_count() or 4) - 1)
    llm = Llama(
        model_path=model_path,
        n_ctx=8192,
        n_threads=n_threads,
        n_gpu_layers=0,
        verbose=False
    )
    print(f"✅ Loaded ({n_threads} threads)")

def generate(messages: List[Dict], max_tokens=2048) -> str:
    try:
        resp = llm.create_chat_completion(
            messages=messages,
            temperature=0.65,
            top_p=0.9,
            max_tokens=max_tokens,
            stop=["<|im_end|>"]
        )
        return resp["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"[ERROR] {e}"

# ==================== UTILITIES ====================
def extract_code_blocks(text: str) -> List[tuple]:
    """Return list of (language, code)"""
    pattern = r"```(\w+)?\n(.*?)```"
    return re.findall(pattern, text, re.DOTALL)

def run_code_safely(code: str, language: str = "python", timeout=30) -> Dict:
    """Run code in temp dir with timeout. Returns {success, output, error}"""
    with tempfile.TemporaryDirectory() as tmp:
        if language in ("python", "py"):
            fname = Path(tmp) / "main.py"
            fname.write_text(code, encoding="utf-8")
            cmd = [sys.executable, str(fname)]
        elif language in ("bash", "sh"):
            fname = Path(tmp) / "script.sh"
            fname.write_text(code, encoding="utf-8")
            cmd = ["bash", str(fname)]
        else:
            return {"success": False, "output": "", "error": f"Live testing only supports python/bash currently"}

        try:
            result = subprocess.run(
                cmd,
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return {
                "success": result.returncode == 0,
                "output": result.stdout[-4000:],
                "error": result.stderr[-2000:] if result.stderr else ""
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "output": "", "error": "Timeout (30s)"}
        except Exception as e:
            return {"success": False, "output": "", "error": str(e)}

def create_result_zip(files: Dict[str, str], name: str = "result") -> str:
    """Create ZIP from dict of filename->content. Returns path."""
    tmp = tempfile.mkdtemp()
    zpath = Path(tmp) / f"{name}_{datetime.now().strftime('%H%M%S')}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, content in files.items():
            zf.writestr(fname, content)
    return str(zpath)

# ==================== BOT ====================
async def main():
    install_requirements()
    token = get_bot_token()
    model_path = download_model()
    load_llm(model_path)

    from telegram import Update, Document
    from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
    from telegram.constants import ParseMode

    # Persistent storage
    chats_file = Path("chats.json")
    if chats_file.exists():
        with open(chats_file) as f:
            user_histories: Dict[str, List] = json.load(f)
    else:
        user_histories = {}

    stop_flags: Dict[int, bool] = {}
    current_tasks: Dict[int, asyncio.Task] = {}

    def save_chats():
        with open(chats_file, "w") as f:
            json.dump(user_histories, f)

    async def send_long(update: Update, text: str, prefix: str = ""):
        full = prefix + text
        for i in range(0, len(full), 3800):
            await update.message.reply_text(full[i:i+3800])

    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        uid = str(update.effective_user.id)
        if uid not in user_histories:
            user_histories[uid] = []
        await update.message.reply_text(
            "🤖 **Advanced Coding Agent Online**\n\n"
            "Features:\n"
            "• Visible step-by-step thinking\n"
            "• Live code testing on this server\n"
            "• Auto ZIP of results\n"
            "• Any file upload + analysis\n"
            "• /new  /stop  /resume  /status\n\n"
            "Send a prompt or upload a file!"
        )

    async def new_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
        uid = str(update.effective_user.id)
        user_histories[uid] = []
        save_chats()
        stop_flags[int(uid)] = False
        await update.message.reply_text("✅ New chat started. History cleared.")

    async def stop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
        uid = update.effective_user.id
        stop_flags[uid] = True
        await update.message.reply_text("⏹️ Stop signal sent. Current generation will halt soon.")

    async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
        uid = str(update.effective_user.id)
        hist = user_histories.get(uid, [])
        await update.message.reply_text(f"📊 History messages: {len(hist)}\nModel: Qwen2.5-Coder-7B Abliterated")

    async def process_request(update: Update, user_text: str, file_content: Optional[str] = None, file_name: str = ""):
        uid = update.effective_user.id
        suid = str(uid)
        stop_flags[uid] = False

        if suid not in user_histories:
            user_histories[suid] = []

        history = user_histories[suid]
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(history[-8:])

        prompt = user_text
        if file_content:
            prompt = f"File uploaded: {file_name}\n```\n{file_content[:10000]}\n```\n\nRequest: {user_text}"

        messages.append({"role": "user", "content": prompt})

        await update.message.reply_text("🤔 Thinking & planning...")

        # Multi-step generation with visible progress
        full_response = ""
        for step in range(1, 6):  # up to 5 internal steps
            if stop_flags.get(uid):
                await update.message.reply_text("⏹️ Stopped by user.")
                return

            await update.message.reply_text(f"**Step {step}** — generating...")
            chunk = await asyncio.get_event_loop().run_in_executor(
                None, generate, messages, 1500
            )
            full_response += chunk + "\n"
            messages.append({"role": "assistant", "content": chunk})

            # Extract and show thinking
            if "[THINKING]" in chunk or "[STEP]" in chunk:
                await send_long(update, chunk, f"💭 Step {step}:\n")

            # Check if we should test
            blocks = extract_code_blocks(chunk)
            if blocks and any(w in user_text.lower() for w in ["test", "run", "execute", "verify"]):
                for lang, code in blocks[:2]:
                    if stop_flags.get(uid):
                        break
                    await update.message.reply_text(f"🧪 Live testing ({lang})...")
                    result = await asyncio.get_event_loop().run_in_executor(
                        None, run_code_safely, code, lang
                    )
                    status = "✅ Passed" if result["success"] else "❌ Failed"
                    report = f"{status}\nOutput:\n{result['output']}\nError:\n{result['error']}"
                    await send_long(update, report, "📊 Test result:\n")
                    messages.append({"role": "user", "content": f"Test result: {report}"})

            # Stop if model seems done
            if len(chunk) < 200 or "final answer" in chunk.lower() or "done" in chunk.lower():
                break

        # Final response
        await send_long(update, full_response, "✅ **Final Output:**\n")

        # Save history
        history.append({"role": "user", "content": prompt})
        history.append({"role": "assistant", "content": full_response[:8000]})
        if len(history) > 20:
            user_histories[suid] = history[-16:]
        save_chats()

        # Offer ZIP if code was generated
        blocks = extract_code_blocks(full_response)
        if blocks:
            files = {}
            for i, (lang, code) in enumerate(blocks):
                ext = "py" if "python" in lang.lower() or not lang else lang
                files[f"generated_{i+1}.{ext}"] = code
            if files:
                zpath = create_result_zip(files, "coding_result")
                try:
                    with open(zpath, "rb") as f:
                        await update.message.reply_document(
                            document=f,
                            filename="coding_result.zip",
                            caption="📦 Generated code ZIP (tested where possible)"
                        )
                except Exception as e:
                    await update.message.reply_text(f"Could not send ZIP: {e}")
                finally:
                    shutil.rmtree(Path(zpath).parent, ignore_errors=True)

    async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
        text = update.message.text
        await process_request(update, text)

    async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
        doc: Document = update.message.document
        caption = update.message.caption or "Analyze and process this file. If code, test it."

        await update.message.reply_text(f"📥 Receiving {doc.file_name} ({doc.file_size} bytes)...")

        try:
            tg_file = await context.bot.get_file(doc.file_id)
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                await tg_file.download_to_drive(tmp.name)
                try:
                    content = Path(tmp.name).read_text(encoding="utf-8", errors="ignore")
                except:
                    content = f"[Binary or unreadable file: {doc.file_name}]"
                os.unlink(tmp.name)

            await process_request(update, caption, content, doc.file_name)
        except Exception as e:
            await update.message.reply_text(f"⚠️ File error: {e}")

    # App
    print("🤖 Starting advanced bot...")
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler(["new", "clear", "newchat"], new_chat))
    app.add_handler(CommandHandler("stop", stop_cmd))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    print("✅ Bot running. Use /start on Telegram.")
    await app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Stopped")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
