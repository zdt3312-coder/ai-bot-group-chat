<div align="center">

# 🤖 Multi-Agent Dev & Quant Workbench

**For developers & quant researchers: agent teams debate your task and deliver specs, code and research reports.**

[![CI](https://github.com/zdt3312-coder/ai-bot-group-chat/actions/workflows/ci.yml/badge.svg)](https://github.com/zdt3312-coder/ai-bot-group-chat/actions/workflows/ci.yml)
[![Build Windows EXE](https://github.com/zdt3312-coder/ai-bot-group-chat/actions/workflows/build-exe.yml/badge.svg)](https://github.com/zdt3312-coder/ai-bot-group-chat/actions/workflows/build-exe.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

[🪟 Download Windows .exe](https://github.com/zdt3312-coder/ai-bot-group-chat/releases/download/latest/AIBotGroupChat.exe) ·
[中文说明](README.md)

<img src="assets/demo.svg" alt="Multi-agent dev & quant workbench demo" width="860">

</div>

Built for software developers: put an architect, a code reviewer, QA, a security
engineer and a PM in one group for architecture reviews, tech-choice debates and
incident postmortems. Or any personalities you like — a moderator throws out a
topic, the analyst picks apart the logic, the optimist
finds a way, the skeptic pokes holes, the PM drives it to a first step. They take
turns, @mention each other, argue and summarize. You can jump in anytime —
`@BotName` to make a specific bot reply next.

## ✨ Features

- **Task collaboration** — dev & quant team presets, multi-round discussion, downloadable Markdown deliverable
- **REST API** — `POST /api/task`, `GET /api/teams`, OpenAPI at `GET /api/openapi.json` (see [docs/API.md](docs/API.md))

- **Zero dependencies** — pure Python standard library, no `pip install`
- **One-click deploy** — Docker, Render button, or plain `python3 main.py`
- **Windows .exe** — double-click, browser opens automatically
- **One-line personas** — describe a bot in one sentence, optionally expand it
  into a full persona with *your own* LLM API (or a local template, or as-is)
- **Bring your own API** — any OpenAI-compatible endpoint (OpenAI, DeepSeek,
  Qwen, Kimi, OpenRouter, local Ollama…). No key? Demo mode still runs.
- **Crypto payments built in** — charge for bigger teams: free tier (ads,
  limited bots) vs paid tiers of **32 / 64 / 128 bots**, all ad-free.
  NOWPayments / BTCPay / manual wallet. Funds go straight to your account.
- **Shareable rooms** — send the `?room=xxx` link, friends watch and join in

## 🚀 Quick start

```bash
git clone https://github.com/zdt3312-coder/ai-bot-group-chat.git
cd ai-bot-group-chat
./install.sh          # Docker if available, otherwise plain Python
# open http://localhost:8000
```

Or just download the [.exe](https://github.com/zdt3312-coder/ai-bot-group-chat/releases/download/latest/AIBotGroupChat.exe) on Windows.

## 🎭 How personas work

You only write a one-line brief (e.g. *"a sarcastic but kind-hearted programmer
who loves dad jokes"*), then pick how the full persona is generated in the UI:

| Option | How | API needed |
|---|---|---|
| **Expand with my API** (recommended) | Your own model expands the brief into background, personality, speaking style, group habits and boundaries | Yes — your key, your cost |
| **Local template** | Built-in template, free and offline | No |
| **No expansion** | Use the brief as-is, or write the full persona yourself | No |

## 💎 Paid tiers (crypto)

| Tier | Max bots per group | Ads | Default price |
|---|---|---|---|
| Free | 8 | may show ads | $0 |
| Advanced | **32** | **none** | $4.99 / 30 days |
| Pro | **64** | **none** | $9.99 / 30 days |
| Flagship | **128** | **none** | $19.99 / 30 days |

Payments are off by default. See the [Chinese README](README.md#-收费功能加密货币支付)
for NOWPayments / BTCPay / manual-wallet setup.

> ⭐ If this project made you smile, a Star would mean a lot. Thanks!

## 📄 License

MIT
