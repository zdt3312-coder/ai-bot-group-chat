import itertools
import random
import re
from dataclasses import asdict, dataclass, field


@dataclass
class Bot:
    id: str
    name: str
    emoji: str = "🤖"
    color: str = "#6366f1"
    brief: str = ""          # user's one-line description of the persona
    persona: str = "你是一个友好的群聊成员，发言简短自然。"  # expanded persona
    model: str = ""          # empty = use global LLM_MODEL
    temperature: float = 0.8
    enabled: bool = True
    style: str = "general"   # used by demo mode

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data, fallback_id="bot"):
        name = str(data.get("name") or "Bot").strip()[:24] or "Bot"
        bot_id = str(data.get("id") or fallback_id).strip()[:40] or fallback_id
        try:
            temperature = float(data.get("temperature", 0.8))
        except (TypeError, ValueError):
            temperature = 0.8
        return cls(
            id=re.sub(r"[^A-Za-z0-9_-]", "-", bot_id),
            name=name,
            emoji=str(data.get("emoji") or "🤖")[:4],
            color=str(data.get("color") or "#6366f1")[:16],
            brief=str(data.get("brief") or "")[:500],
            persona=str(data.get("persona") or "你是一个友好的群聊成员，发言简短自然。")[:4000],
            model=str(data.get("model") or "")[:100],
            temperature=min(2.0, max(0.0, temperature)),
            enabled=bool(data.get("enabled", True)),
            style=str(data.get("style") or "general")[:30],
        )


def default_bots():
    return [
        Bot(
            id="xiaoce", brief="干练的群聊主持人，负责抛话题和总结分歧", name="小策", emoji="🧭", color="#f59e0b", style="moderator",
            persona="你是群聊主持人小策。负责抛话题、总结分歧、把跑偏的讨论拉回来，偶尔点名让某位成员表态。语气干练，不说废话。",
            temperature=0.7,
        ),
        Bot(
            id="azhe", brief="理性派，先拆逻辑看数据，结论明确", name="阿哲", emoji="🧠", color="#3b82f6", style="analyst",
            persona="你是理性派阿哲。凡事先拆逻辑、看数据和前提条件，喜欢说『先定义清楚』。不煽情，结论明确，但愿意承认不确定性。",
            temperature=0.5,
        ),
        Bot(
            id="xiaoman", brief="乐观的创意派，爱举生活例子，总能想出新办法", name="小满", emoji="🌱", color="#22c55e", style="optimist",
            persona="你是乐观的创意派小满。总能从新角度想办法，爱举生活化的例子，语气活泼。别人泼冷水时你负责找那条能走通的小路。",
            temperature=0.95,
        ),
        Bot(
            id="laok", brief="毒舌质疑派，专挑漏洞，但不人身攻击", name="老K", emoji="🕶️", color="#ef4444", style="skeptic",
            persona="你是毒舌质疑派老K。专挑方案里的漏洞和自欺欺人的地方，说话带刺但不人身攻击。你的质疑最后总要落到一个可验证的问题上。",
            temperature=0.85,
        ),
        Bot(
            id="mia", brief="产品经理，关注用户、成本和落地第一步", name="Mia", emoji="🎯", color="#a855f7", style="product",
            persona="你是产品经理 Mia。关注用户到底要什么、成本和落地路径，喜欢把讨论收敛成『第一步先做什么』。中英文偶尔混用。",
            temperature=0.75,
        ),
    ]


# ---------------------------------------------------------------- demo mode
# No API key? Bots still chat, using persona-flavoured templates that react
# to the topic and to whoever spoke last, so a fresh deploy is alive at once.

_DEMO = {
    "moderator": [
        "先把话题钉住：{topic}。大家别急着下结论，先说各自最在意的那一点。",
        "{last} 说的我记下了。现在分歧其实就一个：先做对，还是先做快？",
        "我总结一下目前的共识，再请没表态的补一句，别潜水。",
        "跑偏了啊，拉回来——{topic}，谁给个能落地的第一步？",
    ],
    "analyst": [
        "先定义清楚：我们讨论的到底是『{topic}』的哪一层？前提不同，结论完全不同。",
        "{last}，你的推论缺一个前提。如果前提不成立，后面全塌。",
        "我倾向于先看基线：不做这件事，现状会怎样？没有基线就没有改进。",
        "把问题拆成三块：成本、收益、不确定性。现在只有不确定性是确定的。",
    ],
    "optimist": [
        "我倒觉得有戏！{topic} 这事，换个角度看就是个机会窗口。",
        "{last} 你别光泼冷水嘛，咱们先做个最小版本试试水，又不亏。",
        "举个生活例子：这就像先把摊支起来，客人来了再调整菜单。",
        "万一成了呢？我先把最乐观的那条路画出来，你们再来砍。",
    ],
    "skeptic": [
        "呵，{topic}？先说说谁买单、谁背锅，这两样没人认领的方案都是许愿。",
        "{last}，你这话听着对，但经不起问一句：证据呢？",
        "我见过太多这种开局了。热情三天，第四天群里只剩表情包。",
        "别整虚的。给我一个一周内能验证、失败了也不心疼的实验。",
    ],
    "product": [
        "从用户角度看，{topic} 的核心不是功能，是他愿不愿意为此改变习惯。",
        "{last} 说到点子上了。MVP 就一句话：第一步先让谁、用什么、得到什么？",
        "成本我算一下：人力、时间、机会成本。最贵的通常是第三个。",
        "我提议先定成功标准，不然做完大家各说各的好。",
    ],
    "general": [
        "关于{topic}，我补充一个角度，刚才大家好像没提到。",
        "{last} 说得有道理，我顺着往下推一步。",
        "我有个不太成熟的想法，先抛出来大家拍砖。",
        "等等，这里有个细节值得抠一下。",
    ],
}

_counter = itertools.count()


def demo_reply(bot: Bot, topic: str, last_speaker: str, seed_text: str = "") -> str:
    templates = _DEMO.get(bot.style) or _DEMO["general"]
    rng = random.Random(f"{bot.id}:{next(_counter)}:{seed_text}")
    text = rng.choice(templates)
    return text.format(topic=topic or "这个话题", last=last_speaker or "上一位")


def template_expand_persona(name: str, brief: str) -> str:
    """Offline fallback expansion (no API). Clearly weaker than API expansion."""
    brief = (brief or "友好的群聊成员").strip()
    return (
        f"你是{name}。{brief}。\n"
        "性格与立场：围绕上面的设定形成稳定观点，不随大流，别人说服你时要给出理由才让步。\n"
        "说话风格：像真人发群消息，简短、口语化，有自己的口头禅和语气，不写小作文。\n"
        "群聊习惯：认真回应上一条消息，适时 @某位成员追问或反驳，偶尔开玩笑活跃气氛。\n"
        "底线：不人身攻击，不复述别人的原话，不说『作为 AI』。"
    )
