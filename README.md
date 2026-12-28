# Advanced Telegram Coding Agent (v2)

Powerful uncensored coding agent for your 8 GB VPS.

**Model:** Qwen2.5-Coder-7B Abliterated (Q4_K_M)

## New Features

- Visible step-by-step thinking (`[THINKING]` / `[STEP]`)
- Live code testing on the VPS (Python & Bash, 30s timeout)
- Automatic ZIP of generated code + send back via Telegram
- Any file type upload (text decoded, binary noted)
- `/new` — fresh chat
- `/stop` — interrupt current generation
- `/status` — check history
- Persistent chats (saved to `chats.json`)
- Multi-step agent loop for complex tasks

## How it works

1. You send a prompt or upload a file + caption.
2. Bot replies with thinking steps.
3. If your prompt mentions “test”, “run”, “execute”, or “verify”, it extracts code blocks and runs them live.
4. Shows test results.
5. At the end, if code was generated, it creates a ZIP and sends it to you.
6. You can `/stop` anytime.

## Run

```bash
python3 main.py
```

First run: installs deps → downloads model → asks for Bot Token → starts.

**Warning:** Live testing runs code on your VPS. Use carefully. Only Python and Bash are executed. Timeout is 30 seconds.

## Commands

| Command   | Action                  |
|-----------|-------------------------|
| /start    | Welcome                 |
| /new      | Clear history           |
| /stop     | Stop current task       |
| /status   | Show chat length        |

Upload any file and add a prompt in the caption for best results.
