#!/usr/bin/env python3
"""
Advanced Telegram Coding Agent - Robust v5
- Foolproof virtual environment (no loops)
- Model to /data/models
- Step-by-step thinking, live testing, auto ZIP
- Any file support, persistent chats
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

# ==================== CONFIG ====================
VENV_DIR = Path("venv")
MODEL_DIR = Path("/data/models")
MODEL_NAME = "Qwen2.5-Coder-7B-Instruct-Abliterated-Q4_K_M.gguf"
MODEL_REPO = "nyan-ame/Qwen2.5-Coder-7B-Instruct-Abliterated-GGUF"

SYSTEM_PROMPT = """You are a powerful uncensored coding agent running locally.
Always think step-by-step and show your reasoning clearly.
Use these markers:
[THINKING] your detailed reasoning
[STEP] what you are doing now
Then give the final code or answer.
Put all code inside proper markdown code blocks.
Handle complex tasks, debugging, reverse engineering, testing, and multi-step projects.
Never refuse coding-related requests."""

# ==================== VENV + SETUP ====================
def ensure_and_enter_venv():
    """Create venv if needed and re-launch once inside it."""
    if os.environ.get("IN_VENV") == "1":
        return  # Already inside

    venv_python = VENV_DIR / "bin" / "python"
    venv_pip = VENV_DIR / "bin" / "pip"

    if not VENV_DIR.exists():
        print("🔧 Creating virtual environment...")
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV_DIR)])
        print("✅ venv created")

    # Install requirements inside venv
    print("📦 Installing dependencies...")
    subprocess.check_call([str(venv_pip), "install", "-r", "requirements.txt", "--upgrade", "-q"])
    print("✅ Dependencies ready")

    # Re-launch once inside venv
    print("🚀 Launching inside virtual environment...")
    env = os.environ.copy()
    env["IN_VENV"] = "1"
    os.execve(str(venv_python), [str(venv_python)] + sys.argv, env)

def get_bot_token():
    config_path = Path("config.json")
    if config_path.exists():
        try:
            with open(config_path) as f:
                cfg = json.load(f)
                if cfg.get("BOT_TOKEN"):
                    return cfg["BOT_TOKEN"]
        except:
            pass
    print("\n" + "="*60)
    print("🔑 Enter your Telegram Bot Token from @BotFather")
    print("="*60)
    token = input("Token: ").strip()
    if not token:
        print("No token provided. Exiting.")
        sys.exit(1)
    with open(config_path, "w") as f:
        json.dump({"BOT_TOKEN": token}, f, indent=2)
    print("✅ Token saved")
    return token

def download_model():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model_path = MODEL_DIR / MODEL_NAME
    if model_path.exists():
        print(f"✅ Model found: {model_path}")
        return str(model_path)
    print("📥 Downloading model to /data/models (this may take several minutes)...")
    from huggingface_hub import hf_hub_download
    path = hf_hub_download(
        repo_id=MODEL_REPO,
        filename=MODEL_NAME,
        local_dir=str(MODEL_DIR),
        local_dir_use_symlinks=False
    )
    print(f"✅ Model downloaded: {path}")
    return path

# ==================== LLM ====================
llm = None

def load_llm(model_path: str):
    global llm
    print("🧠 Loading model into memory (CPU)...")
    from llama_cpp import Llama
    n_threads = max(1, (os.cpu_count() or 4) - 1)
    llm = Llama(
        model_path=model_path,
        n_ctx=8192,
        n_threads=n_threads,
        n_gpu_layers=0,
        verbose=False
    )
    print(f"✅ Model loaded ({n_threads} threads)")

def generate(messages: List[Dict], max_tokens: int = 1800) -> str:
    try:
        resp = llm.create_chat_completion(
            messages=messages,
            temperature=0.6,
            top_p=0.9,
            max_tokens=max_tokens,
            stop=["<|im_end|>"]
        )
        return resp["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"[ERROR during generation] {e}"

# ==================== HELPERS ====================
def extract_code_blocks(text: str):
    pattern = r"```(\w+)?\n(.*?)```"
    return re.findall(pattern, text, re.DOTALL)

def run_code_safely(code: str, language: str = "python", timeout: int = 25) -> Dict:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if language.lower() in ("python", "py", ""):
            f = tmp / "main.py"
            f.write_text(code, encoding="utf-8")
            cmd = [sys.executable, str(f)]
        elif language.lower() in ("bash", "sh"):
            f = tmp / "script.sh"
            f.write_text(code, encoding="utf-8")
            cmd = ["bash", str(f)]
        else:
            return {"success": False, "output": "", "error": f"Live testing supports only Python and Bash (got {language})"}

        try:
            result = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, timeout=timeout)
            return {
                "success": result.returncode == 0,
                "output": (result.stdout or "")[-3500:],
                "error": (result.stderr or "")[-1500:]
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "output": "", "error": f"Timeout after {timeout}s"}
        except Exception as e:
            return {"success": False, "output": "", "error": str(e)}

def create_zip_from_files(files: Dict[str, str], prefix: str = "result") -> str:
    tmp = tempfile.mkdtemp()
    zpath = Path(tmp) / f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return str(zpath)

# ==================== TELEGRAM BOT ====================
async def main():
    ensure_and_enter_venv()  # Will re-exec if needed

    token = get_bot_token()
    model_path = download_model()
    load_llm(model_path)

    from telegram import Update, Document
    from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

    chats_path = Path("chats.json")
    user_histories: Dict[str, List] = {}
    if chats_path.exists():
        try:
            with open(chats_path) as f:
                user_histories = json.load(f)
        except:
            pass

    stop_flags: Dict[int, bool] = {}

    def save_histories():
        try:
            with open(chats_path, "w") as f:
                json.dump(user_histories, f)
        except:
            pass

    async def reply_long(update: Update, text: str, prefix: str = ""):
        msg = (prefix + text).strip()
        if not msg:
            return
        for i in range(0, len(msg), 4000):
            await update.message.reply_text(msg[i:i+4000])

    async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "🤖 **Advanced Coding Agent** is online!\n\n"
            "Features:\n"
            "• Step-by-step visible thinking\n"
            "• Live code testing (Python/Bash)\n"
            "• Auto ZIP of generated code\n"
            "• Any file upload + analysis\n"
            "• Persistent chat history\n\n"
            "Commands:\n"
            "/new - Start fresh chat\n"
            "/stop - Interrupt current generation\n"
            "/status - Show chat info\n"
            "/help - Show this message\n\n"
            "Just send a prompt or upload a file!"
        )

    async def cmd_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
        uid = str(update.effective_user.id)
        user_histories[uid] = []
        save_histories()
        stop_flags[update.effective_user.id] = False
        await update.message.reply_text("✅ New chat started. History cleared.")

    async def cmd_stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
        stop_flags[update.effective_user.id] = True
        await update.message.reply_text("⏹️ Stop requested. Generation will halt soon.")

    async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
        uid = str(update.effective_user.id)
        count = len(user_histories.get(uid, []))
        await update.message.reply_text(f"📊 Messages in history: {count}\nModel: Qwen2.5-Coder-7B Abliterated")

    async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await cmd_start(update, context)

    async def process(update: Update, user_text: str, file_content: Optional[str] = None, filename: str = ""):
        uid = update.effective_user.id
        suid = str(uid)
        stop_flags[uid] = False

        if suid not in user_histories:
            user_histories[suid] = []

        history = user_histories[suid]
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(history[-10:])

        full_prompt = user_text
        if file_content:
            full_prompt = f"Uploaded file: {filename}\n```\n{file_content[:12000]}\n```\n\nUser request: {user_text}"

        messages.append({"role": "user", "content": full_prompt})

        await update.message.reply_text("🤔 Starting step-by-step analysis...")

        full_output = ""
        for step in range(1, 7):
            if stop_flags.get(uid):
                await update.message.reply_text("⏹️ Stopped by user.")
                return

            await update.message.reply_text(f"Step {step}...")
            chunk = await asyncio.get_event_loop().run_in_executor(None, generate, messages, 1600)
            full_output += chunk + "\n\n"
            messages.append({"role": "assistant", "content": chunk})

            # Show thinking if present
            if any(m in chunk for m in ["[THINKING]", "[STEP]", "thinking", "Step"]):
                await reply_long(update, chunk, "💭 ")

            # Live testing
            if any(word in user_text.lower() for word in ["test", "run", "execute", "verify", "check"]):
                blocks = extract_code_blocks(chunk)
                for lang, code in blocks[:2]:
                    if stop_flags.get(uid):
                        break
                    await update.message.reply_text(f"🧪 Testing {lang or 'python'} code...")
                    result = await asyncio.get_event_loop().run_in_executor(None, run_code_safely, code, lang or "python")
                    status = "✅ Success" if result["success"] else "❌ Failed"
                    report = f"{status}\n\nOutput:\n{result['output']}\n\nError:\n{result['error']}"
                    await reply_long(update, report, "📊 Test result:\n")
                    messages.append({"role": "user", "content": f"Test result: {report}"})

            if len(chunk) < 180 or any(x in chunk.lower() for x in ["final answer", "done", "complete", "here is the"]):
                break

        await reply_long(update, full_output, "✅ **Final Result:**\n\n")

        # Save history
        history.append({"role": "user", "content": full_prompt})
        history.append({"role": "assistant", "content": full_output[:10000]})
        if len(history) > 24:
            user_histories[suid] = history[-20:]
        save_histories()

        # Create and send ZIP if code was generated
        blocks = extract_code_blocks(full_output)
        if blocks:
            files = {}
            for i, (lang, code) in enumerate(blocks, 1):
                ext = (lang or "py").lower()
                if ext not in ["py", "js", "sh", "bash", "json", "txt", "md", "html", "css"]:
                    ext = "txt"
                files[f"file_{i}.{ext}"] = code
            if files:
                try:
                    zpath = create_zip_from_files(files)
                    with open(zpath, "rb") as f:
                        await update.message.reply_document(
                            document=f,
                            filename="generated_code.zip",
                            caption="📦 Generated files ZIP"
                        )
                    shutil.rmtree(Path(zpath).parent, ignore_errors=True)
                except Exception as e:
                    await update.message.reply_text(f"Could not send ZIP: {e}")

    async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.message and update.message.text:
            await process(update, update.message.text)

    async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
        doc = update.message.document
        caption = update.message.caption or "Analyze this file thoroughly. If it contains code, test and improve it."
        await update.message.reply_text(f"📥 Receiving {doc.file_name}...")

        try:
            tg_file = await context.bot.get_file(doc.file_id)
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                await tg_file.download_to_drive(tmp.name)
                try:
                    content = Path(tmp.name).read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    content = f"[Could not decode as text: {doc.file_name}]"
                os.unlink(tmp.name)
            await process(update, caption, content, doc.file_name or "uploaded_file")
        except Exception as e:
            await update.message.reply_text(f"⚠️ File handling error: {e}")

    # Build application
    print("🤖 Starting Telegram bot...")
    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler(["new", "clear", "newchat", "reset"], cmd_new))
    app.add_handler(CommandHandler("stop", cmd_stop))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_file))

    print("✅ Bot is running. Open Telegram and send /start")
    await app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Bot stopped")
    except Exception as e:
        print(f"Fatal error: {e}")
        import traceback
        traceback.print_exc()
