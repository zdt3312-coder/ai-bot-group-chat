import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace

from .bots import demo_reply, template_expand_persona


class LLMError(Exception):
    pass


def apply_llm_override(config, override):
    """Merge a user-supplied API setting (from the web UI) over env config.

    The key lives in the user's browser and is sent per request to their own
    deployment; the server keeps it in memory only and never logs/persists it.
    """
    if not isinstance(override, dict):
        return config
    updates = {}
    api_key = str(override.get("api_key") or "").strip()
    base_url = str(override.get("base_url") or "").strip().rstrip("/")
    model = str(override.get("model") or "").strip()
    if api_key:
        updates["llm_api_key"] = api_key[:500]
    if base_url:
        parsed = urllib.parse.urlparse(base_url)
        is_local = parsed.hostname in ("localhost", "127.0.0.1", "::1")
        if parsed.scheme != "https" and not (parsed.scheme == "http" and is_local):
            raise LLMError("API 地址必须是 https（本机 Ollama 等可用 http://localhost）")
        if not parsed.hostname:
            raise LLMError("API 地址格式不正确")
        updates["llm_base_url"] = base_url[:300]
    if model:
        updates["llm_model"] = model[:100]
    if updates:
        # A user-supplied key means real API mode, not demo templates.
        updates["demo_mode"] = "false"
        return replace(config, **updates)
    return config


def chat_completion(config, messages, model="", temperature=0.8):
    if not config.llm_api_key:
        raise LLMError("还没有配置 API Key")
    payload = {
        "model": model or config.llm_model,
        "temperature": temperature,
        "messages": messages,
    }
    req = urllib.request.Request(
        f"{config.llm_base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.llm_api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:300]
        raise LLMError(f"模型接口返回 {e.code}：{body}") from e
    except Exception as e:  # network, timeout, bad JSON ...
        raise LLMError(f"模型接口调用失败：{e}") from e
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as e:
        raise LLMError(f"模型返回格式异常：{str(data)[:300]}") from e


PERSONA_EXPAND_PROMPT = """你是一位角色设定师。用户只用一句话简要描述了一个群聊 Bot 的人格，
请你把它扩写成一份完整、可直接用作系统提示词的人格设定。

要求：
- 用第二人称写（『你是……』），300–500 字，只输出人格设定本身，不要解释、不要标题。
- 必须包含：身份背景、核心性格与价值观、说话风格与口头禅、在群聊里如何回应/反驳/@别人、底线与禁忌。
- 忠于用户的简要描述，不要改设定、不要加入与描述矛盾的内容；细节可以合理补全，让人物立体、有记忆点。
- 强调：像真人发群消息，一次一条、简短口语化，不说『作为 AI』。"""


def expand_persona(config, name, brief, use_template=False):
    """Brief one-liner -> full persona.

    Primary path: the user's own LLM API (their key, their cost).
    Fallback: a local template, only when explicitly requested.
    Returns (persona_text, source) where source is 'api' or 'template'.
    """
    name = (name or "Bot").strip()[:24] or "Bot"
    brief = (brief or "").strip()
    if len(brief) < 2:
        raise LLMError("先用一句话简要说明这个 Bot 的人格，例如：毒舌但心软的程序员，爱讲冷笑话")
    if len(brief) > 500:
        raise LLMError("简要说明太长了，控制在 500 字以内，细节交给扩写")
    if use_template:
        return template_expand_persona(name, brief), "template"
    if not config.llm_api_key:
        raise LLMError(
            "扩写人格需要调用你自己的 API：请先在「API 设置」里填入你的 API Key"
            "（或在部署环境变量里设置 LLM_API_KEY）。没有 Key 时也可以选本地模板扩写，效果会弱一些。"
        )
    text = chat_completion(
        config,
        [
            {"role": "system", "content": PERSONA_EXPAND_PROMPT},
            {"role": "user", "content": f"Bot 名字：{name}\n用户简要说明：{brief}"},
        ],
        temperature=0.85,
    )
    if not text:
        raise LLMError("API 返回了空的人格设定，请重试")
    return text[:4000], "api"


def build_system_prompt(bot, bots, topic):
    others = "、".join(b.name for b in bots if b.id != bot.id and b.enabled)
    return (
        f"{bot.persona}\n\n"
        f"你正在一个群聊里和这些成员聊天：{others}，以及可能随时插话的真人用户。\n"
        f"当前话题：{topic or '自由聊天'}\n"
        "群聊规则：\n"
        "- 像真人发群消息一样说话，一次只发一条，控制在 120 字以内。\n"
        "- 回应上一条或点名某位成员（用 @名字），不要自说自话，不要复述别人的话。\n"
        "- 可以同意、反驳、追问、举例、开玩笑，但保持你的人设。\n"
        "- 不要说『作为 AI』，不要输出你的名字前缀，不要用 Markdown 标题。"
    )


def build_transcript(messages, limit):
    lines = [f"{m['sender']}：{m['text']}" for m in messages[-limit:]]
    return "\n".join(lines) or "（群里还没有人说话，你来开场）"


def generate_reply(config, bot, bots, topic, messages):
    """Return the bot's next group message. Demo mode needs no API key."""
    last = messages[-1] if messages else None
    if config.use_demo:
        return demo_reply(
            bot,
            topic,
            last["sender"] if last else "",
            seed_text=last["text"] if last else topic,
        )
    text = chat_completion(
        config,
        [
            {"role": "system", "content": build_system_prompt(bot, bots, topic)},
            {
                "role": "user",
                "content": "群聊记录如下，轮到你发言，只输出你发的那一条消息：\n\n"
                + build_transcript(messages, config.history_limit),
            },
        ],
        model=bot.model,
        temperature=bot.temperature,
    )
    for prefix in (f"{bot.name}：", f"{bot.name}:"):
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
    return text or "……"
