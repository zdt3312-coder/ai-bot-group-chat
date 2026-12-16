import unittest

from app.bots import Bot, default_bots, template_expand_persona
from app.config import Config
from app.llm import LLMError, apply_llm_override, expand_persona
from app.room import Room, pick_next_bot
from app.tasks import OPENAPI, run_task


class TestPersonaExpansion(unittest.TestCase):
    def test_template_expansion_uses_brief(self):
        text, source = expand_persona(Config(), "阿强", "毒舌但心软的程序员", use_template=True)
        self.assertEqual(source, "template")
        self.assertIn("阿强", text)
        self.assertIn("毒舌但心软", text)

    def test_api_expansion_without_key_explains(self):
        with self.assertRaises(LLMError) as ctx:
            expand_persona(Config(), "阿强", "毒舌但心软的程序员")
        self.assertIn("你自己的 API", str(ctx.exception))

    def test_brief_required(self):
        with self.assertRaises(LLMError):
            expand_persona(Config(), "阿强", "", use_template=True)

    def test_template_helper(self):
        self.assertIn("小满", template_expand_persona("小满", "乐观派"))


class TestLlmOverride(unittest.TestCase):
    def test_user_key_switches_off_demo(self):
        cfg = apply_llm_override(Config(), {"api_key": "sk-x", "model": "m1"})
        self.assertFalse(cfg.use_demo)
        self.assertEqual(cfg.llm_model, "m1")

    def test_http_non_local_rejected(self):
        with self.assertRaises(LLMError):
            apply_llm_override(Config(), {"api_key": "sk-x", "base_url": "http://example.com/v1"})

    def test_localhost_http_allowed_for_ollama(self):
        cfg = apply_llm_override(
            Config(), {"api_key": "ollama", "base_url": "http://localhost:11434/v1"})
        self.assertIn("localhost", cfg.llm_base_url)


class TestRoom(unittest.TestCase):
    def test_demo_bots_chat_with_each_other(self):
        room = Room("test", Config())  # no key -> demo mode
        room.topic = "要不要辞职创业"
        speakers = [room.step()["sender"] for _ in range(6)]
        self.assertGreaterEqual(len(set(speakers)), 3)  # a group, not a monologue
        for prev, cur in zip(speakers, speakers[1:]):
            self.assertNotEqual(prev, cur)

    def test_mention_picks_that_bot(self):
        bots = default_bots()
        messages = [{"sender": "小策", "bot_id": "xiaoce", "text": "@老K 你怎么看？"}]
        self.assertEqual(pick_next_bot(bots, messages, "xiaoce").name, "老K")

    def test_set_bots_validation(self):
        room = Room("test2", Config())
        with self.assertRaises(ValueError):
            room.set_bots([])
        room.set_bots([{"name": "甲", "brief": "乐观派", "persona": "你是甲"},
                       {"name": "乙", "brief": "悲观派", "persona": "你是乙"}])
        self.assertEqual([b.name for b in room.bots], ["甲", "乙"])
        self.assertEqual(room.bots[0].brief, "乐观派")

    def test_bot_from_dict_clamps(self):
        bot = Bot.from_dict({"name": "x" * 50, "temperature": 99})
        self.assertLessEqual(len(bot.name), 24)
        self.assertLessEqual(bot.temperature, 2.0)


if __name__ == "__main__":
    unittest.main()


class TestTaskCollaboration(unittest.TestCase):
    def test_dev_team_task_demo(self):
        r = run_task(Config(), "做一个文件上传服务", "dev", 1)
        self.assertEqual(r["team"], "软件开发团队")
        self.assertEqual(len(r["transcript"]), 5)
        self.assertIn("任务成果", r["deliverable_markdown"])

    def test_quant_team_two_rounds(self):
        r = run_task(Config(), "资金费率套利可行性", "quant", 2)
        self.assertEqual(len(r["transcript"]), 10)
        self.assertIn("风控", {m["name"] for m in r["transcript"]})

    def test_openapi_has_task(self):
        self.assertIn("/api/task", OPENAPI["paths"])
