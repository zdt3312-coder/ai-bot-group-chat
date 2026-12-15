import itertools
import threading
import time

from .bots import Bot, default_bots
from .llm import LLMError, apply_llm_override, generate_reply

_msg_ids = itertools.count(1)


def pick_next_bot(bots, messages, last_bot_id):
    """Who speaks next?

    1. If the last message @mentions a bot (and it isn't the speaker), they go.
    2. Otherwise round-robin after the last bot who spoke.
    """
    enabled = [b for b in bots if b.enabled]
    if not enabled:
        return None
    if messages:
        last = messages[-1]
        for bot in enabled:
            if bot.id != last.get("bot_id") and f"@{bot.name}" in last["text"]:
                return bot
    if last_bot_id:
        ids = [b.id for b in enabled]
        if last_bot_id in ids:
            return enabled[(ids.index(last_bot_id) + 1) % len(enabled)]
    return enabled[0]


class Room:
    def __init__(self, room_id, config):
        self.id = room_id
        self.config = config
        self.topic = "AI 会不会取代人类的工作？"
        self.bots = default_bots()
        self.messages = []
        self.running = False
        self.turns_left = 0
        self.delay = config.bot_delay_seconds
        self._last_bot_id = None
        self._lock = threading.Lock()
        self._thread = None
        self._llm_override = None  # user's API setting, memory only
        self.bot_messages_used = 0  # for the free-trial quota
        self._system(f"群聊已创建，{len(self.bots)} 位 AI 成员已入群。设个话题，点「开始群聊」。")

    # ------------------------------------------------------------------ util
    def _append(self, sender, text, sender_type, bot=None):
        msg = {
            "id": next(_msg_ids),
            "sender": sender,
            "text": text,
            "type": sender_type,  # user | bot | system
            "bot_id": bot.id if bot else None,
            "emoji": bot.emoji if bot else ("🧑" if sender_type == "user" else "📢"),
            "color": bot.color if bot else "#64748b",
            "ts": int(time.time() * 1000),
        }
        with self._lock:
            self.messages.append(msg)
            self.messages = self.messages[-500:]
        return msg

    def _system(self, text):
        return self._append("系统", text, "system")

    def state(self, after_id=0):
        with self._lock:
            messages = [m for m in self.messages if m["id"] > after_id]
            return {
                "room": self.id,
                "topic": self.topic,
                "running": self.running,
                "turns_left": self.turns_left,
                "demo_mode": self.effective_config().use_demo,
                "model": self.effective_config().llm_model,
                "bot_messages_used": self.bot_messages_used,
                "bots": [b.to_dict() for b in self.bots],
                "messages": messages,
            }

    # ------------------------------------------------------------------ ops
    def add_user_message(self, name, text):
        name = (name or "我").strip()[:24] or "我"
        text = (text or "").strip()[:2000]
        if not text:
            raise ValueError("消息不能为空")
        return self._append(name, text, "user")

    def set_bots(self, raw_bots):
        if not isinstance(raw_bots, list) or not (1 <= len(raw_bots) <= 128):
            raise ValueError("Bot 数量需要在 1–128 之间")
        bots, seen = [], set()
        for i, raw in enumerate(raw_bots):
            if not isinstance(raw, dict):
                raise ValueError("Bot 配置格式不正确")
            bot = Bot.from_dict(raw, fallback_id=f"bot-{i + 1}")
            if bot.id in seen:
                bot.id = f"{bot.id}-{i + 1}"
            seen.add(bot.id)
            bots.append(bot)
        if not any(b.enabled for b in bots):
            raise ValueError("至少要启用一位 Bot")
        with self._lock:
            self.bots = bots
        self._system(f"群成员已更新：{'、'.join(b.name for b in bots if b.enabled)}")
        return bots

    def reset(self):
        self.stop()
        with self._lock:
            self.messages = []
            self._last_bot_id = None
        self._system("聊天记录已清空。")

    def effective_config(self):
        return apply_llm_override(self.config, self._llm_override)

    def start(self, topic=None, max_turns=None, delay=None, llm_override=None):
        if llm_override:
            # validate now so a bad API address fails before the loop starts
            apply_llm_override(self.config, llm_override)
            self._llm_override = llm_override
        if topic:
            self.topic = str(topic).strip()[:200]
        if delay is not None:
            try:
                self.delay = min(30.0, max(0.0, float(delay)))
            except (TypeError, ValueError):
                pass
        try:
            turns = int(max_turns) if max_turns else self.config.max_turns
        except (TypeError, ValueError):
            turns = self.config.max_turns
        self.turns_left = min(500, max(1, turns))
        if self.running:
            return
        self.running = True
        self._system(f"开始群聊，话题：{self.topic}（最多 {self.turns_left} 条）")
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        if self.running:
            self.running = False
            self._system("群聊已暂停。")

    # ------------------------------------------------------------------ loop
    def step(self):
        """One bot speaks. Returns the message, or None if nobody can."""
        with self._lock:
            bots = list(self.bots)
            messages = list(self.messages)
        bot = pick_next_bot(bots, messages, self._last_bot_id)
        if bot is None:
            return None
        try:
            text = generate_reply(self.effective_config(), bot, bots, self.topic, messages)
        except LLMError as e:
            self._system(f"⚠️ {bot.name} 发言失败：{e}")
            self.running = False
            return None
        self._last_bot_id = bot.id
        self.bot_messages_used += 1
        return self._append(bot.name, text, "bot", bot=bot)

    def _loop(self):
        while self.running and self.turns_left > 0:
            if self.step() is None:
                break
            self.turns_left -= 1
            if self.running and self.turns_left > 0 and self.delay:
                time.sleep(self.delay)
        if self.running and self.turns_left <= 0:
            self._system("本轮群聊结束。改个话题或点「开始群聊」继续。")
        self.running = False


class RoomManager:
    def __init__(self, config):
        self.config = config
        self._rooms = {}
        self._lock = threading.Lock()

    def get(self, room_id):
        room_id = (room_id or "main").strip()[:64] or "main"
        with self._lock:
            if room_id not in self._rooms:
                self._rooms[room_id] = Room(room_id, self.config)
            return self._rooms[room_id]
