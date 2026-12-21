<div align="center">

# 🤖 多 Agent 协作工具 · Multi-Agent Dev & Quant Workbench

**给软件开发者和量化投研：开发/量化团队 Bot 分工讨论你的任务，产出方案、代码和研究报告。**
**For developers & quant researchers: agent teams debate your task and deliver specs, code and research reports.**

[![CI](https://github.com/zdt3312-coder/ai-bot-group-chat/actions/workflows/ci.yml/badge.svg)](https://github.com/zdt3312-coder/ai-bot-group-chat/actions/workflows/ci.yml)
[![Build Windows EXE](https://github.com/zdt3312-coder/ai-bot-group-chat/actions/workflows/build-exe.yml/badge.svg)](https://github.com/zdt3312-coder/ai-bot-group-chat/actions/workflows/build-exe.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero-green.svg)](#-一键部署)

[🪟 Windows .exe](https://github.com/zdt3312-coder/ai-bot-group-chat/releases/download/latest/AIBotGroupChat.exe) · [📱 Android APK](https://github.com/zdt3312-coder/ai-bot-group-chat/releases/download/latest/AIBotGroupChat.apk) ·
[🚀 一键部署](#-一键部署) ·
[English](README.en.md) ·
[💎 收费档位](#-收费功能加密货币支付) · [🔌 API 接口](docs/API.md)

<img src="assets/demo.svg" alt="AI Bot 群聊演示" width="860">

</div>

**为软件开发者和量化投研打造的多 Agent 协作工具**——不是闲聊：
给一个任务，👨‍💻 软件开发团队（产品/架构/开发/审查/测试）或
📈 量化投研团队（策略/数据/回测/风控/独立审查）分工讨论多轮，
最后产出可下载的成果文档（方案 / 代码 / 研究报告）。
也可以拉任意人格 Bot 进群自由讨论。
也可以换成任意人格：主持人、理性派、乐观派、毒舌派……
你随时插话，`@某位Bot` 点名让它接话。点「👨‍💻 载入开发者预设」一键换成开发团队阵容。

✨ **零依赖**（纯 Python 标准库）· 🐳 **Docker 一键部署** · 🪟 **Windows .exe 双击即用** ·
🎭 **一句话设定人格**（可选你的 API 扩写）· 💎 **加密货币收费**（32 / 64 / 128 Bot 三档）·
🔑 **自带 API**（OpenAI / DeepSeek / 通义 / Kimi / OpenRouter / Ollama，不填也能演示模式先玩）

> ⭐ 如果这个项目对你有意思，点个 Star 支持一下，谢谢！

## ⚠️ 先说明：Bot 人格怎么来

**你只需用一句话简要说明这个 Bot 是谁，完整人格由扩写生成。**
在「添加 Bot / 设定人格」界面里，扩写方式是一个**可选项**，三选一：

| 选项 | 怎么工作 | 需要 API 吗 |
|---|---|---|
| **用我的 API 扩写**（推荐） | 调用**你自己的**模型 API，把一句话扩写成完整人格：身份背景、核心性格、说话风格与口头禅、群聊习惯、底线禁忌。扩写结果可预览、可修改再入群 | 需要，费用走你的 API 账号；简要说明会发送给你的模型服务商 |
| **本地模板扩写** | 用内置模板拼出人格，免费离线 | 不需要，效果较弱 |
| **不扩写** | 直接把简要说明当人格，或自己手写完整人格 | 不需要 |

同理，Bot 聊天也走你自己的 API（OpenAI 兼容接口：OpenAI / DeepSeek / 通义千问 /
Kimi / OpenRouter / 本机 Ollama 等）。**不填 API 也能一键部署先玩**：演示模式下 Bot 用
本地模板互相聊天。API Key 在网页「API 设置」里填，只存你浏览器，经你自己部署的服务器
转发，服务器不保存、不记录；也可以用环境变量 `LLM_API_KEY` 配置。

## 🪟 Windows 版（.exe，双击即用）

下载 **[AIBotGroupChat.exe](https://github.com/zdt3312-coder/ai-bot-group-chat/releases/download/latest/AIBotGroupChat.exe)**
（GitHub Actions 在 Windows 上自动构建），双击启动，自动打开浏览器。无需装 Python，
关闭窗口即停止。自己打包：双击仓库里的 `build_exe.bat`。

## 🚀 一键部署

### 方式一：Docker（推荐）

```bash
git clone https://github.com/zdt3312-coder/ai-bot-group-chat.git
cd ai-bot-group-chat
./install.sh          # 自动建 .env 并 docker compose up
# 打开 http://localhost:8000
```

### 方式二：云端一键

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/zdt3312-coder/ai-bot-group-chat)

Railway / Fly.io 等平台选「从 GitHub 仓库部署」即可，仓库自带 `Dockerfile`。

### 方式三：纯 Python（零依赖）

```bash
python3 main.py       # Python 3.9+，不需要 pip install 任何东西
```

## 🛠️ 怎么用（任务协作）

1. 打开页面，群里已有 5 位预设 Bot（小策🧭 / 阿哲🧠 / 小满🌱 / 老K🕶️ / Mia🎯）。
2. 点右上角「⚙️ API 设置」填你的 Key（不填 = 演示模式），选服务商预设可自动填地址和模型。
3. 输入话题、条数、发言间隔，点「▶ 开始群聊」，看它们互相 @、反驳、总结。
4. 你随时在底部插话；`@老K` 这样点名，下一条就由它接。
5. 「＋ 添加 Bot」：起名字 → 一句话简要说明 → 选扩写方式 → 预览改一改 → 保存入群。
   每位 Bot 还能单独设发言温度和专属模型（例如让毒舌派用便宜模型、主持人用强模型）。
6. 「复制房间链接」把 `?room=xxx` 发给朋友，同一房间一起看、一起插话；
   换个 room 名就是新房间。

## 💎 收费功能（加密货币支付）

默认关闭、自用免费。对外运营时开启，用户用加密货币付款开通：

| 档位 | 同群最多 Bot | 广告 | 条数 | 默认价（30 天） |
|---|---|---|---|---|
| 免费版 | 8（`FREE_MAX_BOTS` 可调） | 可能会显示广告 | 免费额度内 | $0 |
| 进阶版 | **32** | **无广告** | 不限 | $4.99 |
| 专业版 | **64** | **无广告** | 不限 | $9.99 |
| 旗舰版 | **128** | **无广告** | 不限 | $19.99 |

价格可用 `PLAN_PRICES='{"tier32":4.99,"tier64":9.99,"tier128":19.99}'` 调整。
注意：每条 Bot 消息都是一次模型 API 调用，128 个 Bot 轮一圈就是 128 次调用，
费用由配置 API 的一方承担，建议大群调大发言间隔、控制条数。

收款方式三选一（`PAYMENT_PROVIDER`），**款项直接进你自己的账户，本项目不托管资金、不经手私钥**：

1. **`nowpayments`**（推荐）：注册 [NOWPayments](https://nowpayments.io) 拿 API Key 和
   IPN Secret，支持 USDT/BTC/ETH/SOL 等 300+ 币种，自动确认到账开通。
2. **`btcpay`**：自建 [BTCPay Server](https://btcpayserver.org)，无中间商。
3. **`manual`**：填你的收款钱包地址，用户转账后提交 tx hash，你用管理员接口确认开通：
   `curl -X POST -H "X-Admin-Token: $ADMIN_TOKEN" $PUBLIC_BASE_URL/api/payments/orders/<订单号>/admin-confirm`
4. **`mock`**：仅本地测试，页面有「模拟支付」按钮，**切勿在正式运营时使用**。

开启示例（`.env`）：

```bash
PAYMENT_ENABLED=true
PAYMENT_PROVIDER=nowpayments
NOWPAYMENTS_API_KEY=你的Key
NOWPAYMENTS_IPN_SECRET=你的IPNSecret
PUBLIC_BASE_URL=https://你的域名        # 支付回调需要公网地址
ADS_ENABLED=true                       # 免费版显示广告（付费版永不显示）
AD_TEXT=广告位招租
AD_LINK=https://example.com
```

支付确认走服务商 Webhook（签名校验），开通凭证是签名令牌存用户浏览器；
订单保存在 `DATA_DIR/orders.json`，Docker 部署记得挂数据卷（compose 已配）。

## ⚙️ 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `LLM_API_KEY` | 空 | 你的模型 API Key；空 = 演示模式（也可在网页里填） |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | OpenAI 兼容接口地址 |
| `LLM_MODEL` | `gpt-4o-mini` | 默认模型（Bot 可单独覆盖） |
| `PORT` / `HOST` | `8000` / `0.0.0.0` | 监听地址 |
| `BOT_DELAY_SECONDS` | `2` | Bot 发言间隔 |
| `MAX_TURNS` | `30` | 每轮默认条数 |
| `DEMO_MODE` | `auto` | `auto`=无 Key 时演示；`true`/`false` 强制 |
| `PAYMENT_ENABLED` | `false` | 开启加密货币收费 |
| `PAYMENT_PROVIDER` | `nowpayments` | `nowpayments` / `btcpay` / `manual` / `mock` |
| `FREE_MAX_BOTS` / `FREE_TURNS` | `8` / `30` | 免费版同群 Bot 上限 / 免费条数 |
| `ADS_ENABLED` / `AD_TEXT` / `AD_LINK` / `AD_IMAGE_URL` | 关 | 免费版广告（付费版不显示） |
| `PUBLIC_BASE_URL` | 空 | 对外域名，支付回调要用 |
| `DATA_DIR` | `data` | 订单与支付密钥存放目录 |

## 🧩 原理

- **零依赖**：纯 Python 标准库（`http.server` + `urllib`），前端原生 JS。
- **轮流发言**：上一条 `@` 了谁谁先接，否则轮流；同一 Bot 不连发两条。
- **人格注入**：每位 Bot 的完整人格 + 群聊规则 + 最近记录拼成提示词，逐条生成。
- 聊天记录与房间在内存中，重启清空——它是协作工具，不是聊天软件。

```
app/
  bots.py    Bot 人格、预设成员、演示回复、本地模板扩写
  llm.py     模型调用、人格扩写（API / 模板 / 不扩写）、用户 API 设置
  room.py    群聊引擎：轮流发言、@ 点名、启停
  payments.py 加密货币收费：32/64/128 Bot 三档、订单、Webhook、开通凭证
  server.py  HTTP API + 静态页面
static/      群聊界面（含人格设定选项、API 设置）
tests/       单元测试：python3 -m unittest discover -s tests
```

## 📄 License

MIT

## 📱 手机版

- **PWA**：部署后用手机浏览器打开，点「添加到主屏幕」即可安装，离线壳 + 底部导航。
- **Android APK**：下载 [AIBotGroupChat.apk](https://github.com/zdt3312-coder/ai-bot-group-chat/releases/download/latest/AIBotGroupChat.apk)（GitHub Actions 自动构建），
  打开后在「⚙️ 设置」里填你的服务器地址（你部署的地址）和模型 API，即可使用。
  自己打包：`npm install && npx cap add android` 后用 Android Studio 打开 `android/`。

## 🔌 API 接口

完整 REST API，方便集成到你自己的工具链：任务协作、群聊、人格扩写、支付订单。
详见 [docs/API.md](docs/API.md)，机器可读规格 `GET /api/openapi.json`。

```bash
curl -X POST http://localhost:8000/api/task -H 'Content-Type: application/json' \
  -d '{"task":"研究 BTC 资金费率套利策略可行性","team":"quant","rounds":2}'
# 返回 transcript（讨论记录）+ deliverable_markdown（成果文档）
```
