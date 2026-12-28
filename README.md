# Advanced Telegram Coding Agent (Robust v5)

Fully fixed and feature-rich version for 8GB RAM VPS.

**Model:** Qwen2.5-Coder-7B Abliterated (downloaded to `/data/models`)

## Features
- Foolproof virtual environment (no loops, no system package conflicts)
- Visible step-by-step thinking
- Live code testing (Python & Bash)
- Automatic ZIP of generated code sent back to Telegram
- Any file type upload + analysis
- Persistent chat history
- Commands: `/start` `/new` `/stop` `/status` `/help`

## How to Run

```bash
cd /data/home
rm -rf Chat-bot-
unzip CodingAgentBot_Robust_v5.zip -d Chat-bot-
cd Chat-bot-
python3 main.py
```

Or after uploading to GitHub:

```bash
cd /data/home
rm -rf Chat-bot-
git clone https://github.com/kritesh26008-hub/Chat-bot-.git
cd Chat-bot-
python3 main.py
```

First run will:
1. Create `venv/`
2. Install dependencies
3. Download model to `/data/models`
4. Ask for your Telegram Bot Token
5. Start the bot

Then just open Telegram and send `/start`.
