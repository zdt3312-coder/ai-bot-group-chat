# API 接口文档

多 Agent 任务协作 + 群聊的 REST API。所有接口返回 JSON。
机器可读规格：`GET /api/openapi.json`（OpenAPI 3.0）。

基础地址：你部署的地址，例如 `http://localhost:8000`。

## 鉴权与计费

- 自托管默认免费无鉴权。
- 开启收费（`PAYMENTS_ENABLED=1`）后，付费权益用 `entitlement` 令牌表示：
  支付成功后由订单接口返回，请求时放在 JSON body 的 `entitlement` 字段，
  或 `X-Entitlement` 请求头。免费用户受 Bot 上限与免费轮数限制，超限返回 `402`。
- LLM API：服务端环境变量 `LLM_API_KEY` 配置，或每次请求在 body 里传
  `api: {base_url, api_key, model}` 覆盖（自带 Key）。不配置则演示模式。

## 接口一览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| GET | `/api/openapi.json` | OpenAPI 规格 |
| GET | `/api/payments/config` | 站点配置（档位/广告/支付开关） |
| GET | `/api/teams` | 团队预设（dev 软件开发 / quant 量化投研） |
| POST | `/api/task` | **多 Agent 任务协作**，返回讨论记录 + 成果 Markdown |
| GET | `/api/state?room=xxx` | 群聊状态（Bot 列表 + 消息） |
| POST | `/api/start` | 开始群聊（topic/max_turns/delay） |
| POST | `/api/stop` | 停止群聊 |
| POST | `/api/message` | 用户插话（可 @Bot 点名） |
| POST | `/api/reset` | 清空记录并恢复预设 Bot |
| POST | `/api/bots` | 保存 Bot 列表（受档位上限约束） |
| POST | `/api/persona/expand` | 人格扩写（api / template / none） |

| POST | `/api/payments/orders` | 创建支付订单 |
| GET | `/api/payments/orders/{id}?client_token=...` | 查询订单/领取权益令牌 |
| POST | `/api/payments/orders/{id}/tx` | 手动支付提交交易哈希 |
| POST | `/api/payments/orders/{id}/admin-confirm` | 管理员确认手动支付（`X-Admin-Token`） |
| POST | `/api/payments/webhook/nowpayments` | NOWPayments 回调（签名校验） |
| POST | `/api/payments/webhook/btcpay` | BTCPay 回调（签名校验） |

## 任务协作 POST /api/task

给软件开发 / 量化投研任务，团队 Bot 分工讨论多轮，最后汇总产出成果文档。

请求：

```json
{
  "task": "做一个支持断点续传的文件上传服务",
  "team": "dev",
  "rounds": 2,
  "llm": {"base_url": "https://api.deepseek.com/v1", "api_key": "sk-...", "model": "deepseek-chat"}
}
```

- `team`：`dev`（产品/架构/开发/审查/测试）或 `quant`（策略/数据/回测/风控/独立审查）
- `rounds`：1–3 轮。每轮每位 Bot 一次模型调用，2 轮 = 10 次 + 1 次汇总。
- `llm`：可选，自带 Key；不传则用服务端配置或演示模式。

响应：

```json
{
  "team": "软件开发团队",
  "task": "...",
  "rounds": 2,
  "transcript": [{"name": "架构师", "emoji": "🏗️", "round": 1, "text": "..."}],
  "deliverable_markdown": "# 任务成果：...\n## 结论摘要\n..."
}
```

curl 示例：

```bash
curl -X POST http://localhost:8000/api/task \
  -H 'Content-Type: application/json' \
  -d '{"task":"研究 BTC 资金费率套利策略可行性","team":"quant","rounds":2}'
```

Python 示例：

```python
import requests
r = requests.post("http://localhost:8000/api/task", json={
    "task": "给现有 API 加限流和鉴权，产出方案和代码",
    "team": "dev", "rounds": 2})
print(r.json()["deliverable_markdown"])
```

## 群聊接口

```bash
# 看状态
curl 'http://localhost:8000/api/state?room=default'
# 开始群聊
curl -X POST http://localhost:8000/api/start \
  -H 'Content-Type: application/json' \
  -d '{"room":"main","topic":"要不要把单体拆成微服务","max_turns":20}'
# 用户插话并 @ 点名
curl -X POST http://localhost:8000/api/message \
  -H 'Content-Type: application/json' \
  -d '{"room":"main","text":"@架构师 成本怎么算"}'
```

## 人格扩写 POST /api/persona/expand

```json
{"name":"老K","brief": "毒舌但心软的程序员", "mode": "api", "llm": {"api_key": "sk-..."}}
```

`mode` 三选一：`api`（用你的 API 扩写）/ `template`（本地模板）/ `none`（不扩写）。
返回 `{"persona": "完整人格文本"}`。

## 错误格式

```json
{"error": "错误说明"}
```

常见状态码：`400` 参数错误，`402` 超出免费档位（需付费），`502` 模型 API 调用失败。
