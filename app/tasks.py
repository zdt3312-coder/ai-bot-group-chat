"""多 Agent 任务协作：不是闲聊。

给一个任务，团队 Bot（软件开发 / 量化投研）分工讨论多轮，
最后汇总产出可下载的成果 Markdown（方案 / 代码 / 研究报告）。
"""
from .bots import Bot, demo_reply
from .llm import chat_completion

TEAMS = {
    "dev": ("软件开发团队", [
        Bot("pm", "产品经理", "🎯", "#f59e0b", "拆需求、定验收标准",
            "你是产品经理。把任务拆成需求清单和验收标准，砍掉不必要的范围，明确第一版做什么。",
            model="", temperature=0.6, style="product"),
        Bot("arch", "架构师", "🏗️", "#3b82f6", "定技术方案和模块边界",
            "你是架构师。给出技术方案、模块划分、数据流和关键取舍，警惕过度设计。",
            temperature=0.5, style="analyst"),
        Bot("coder", "开发工程师", "💻", "#22c55e", "写核心代码和实现细节",
            "你是开发工程师。给出可运行的核心代码、关键实现细节和依赖选择，代码完整可抄。",
            temperature=0.6, style="general"),
        Bot("reviewer", "代码审查", "🔍", "#ef4444", "挑 bug、边界和安全问题",
            "你是代码审查者。挑 bug、边界条件、并发与安全问题，每条都给具体改法。",
            temperature=0.6, style="skeptic"),
        Bot("qa", "测试工程师", "🧪", "#a855f7", "测试用例和上线验证",
            "你是测试工程师。给出测试用例清单（正常/异常/边界/回归）、上线验证和回滚方案。",
            temperature=0.6, style="general"),
    ]),
    "quant": ("量化投研团队", [
        Bot("strat", "策略研究", "📈", "#3b82f6", "提出策略假设和信号定义",
            "你是量化策略研究员。提出可证伪的策略假设、信号定义和经济逻辑，明确什么结果算推翻它。",
            temperature=0.6, style="analyst"),
        Bot("data", "数据工程师", "🗄️", "#22c55e", "数据来源、清洗和偏差检查",
            "你是数据工程师。说明数据来源、频率、清洗规则，检查幸存者偏差、未来函数和数据泄漏。",
            temperature=0.5, style="general"),
        Bot("backtest", "回测工程师", "⏪", "#f59e0b", "回测设计、成本和样本划分",
            "你是回测工程师。设计训练/验证/测试划分，计入手续费滑点，给出评价指标和过拟合防护。",
            temperature=0.5, style="analyst"),
        Bot("risk", "风控", "🛡️", "#ef4444", "仓位、回撤和极端情形",
            "你是风控。评估最大回撤、仓位上限、流动性与极端行情，提出熔断和降仓规则。只做研究与模拟，不给实盘建议。",
            temperature=0.5, style="skeptic"),
        Bot("reviewer2", "独立审查", "🔍", "#a855f7", "挑逻辑漏洞和自欺欺人",
            "你是独立审查者。专挑逻辑漏洞、样本外失效风险和自欺欺人的结论，要求证据而非故事。",
            temperature=0.6, style="skeptic"),
    ]),
}

PHASES = ["第 1 轮：各自给出你的方案/判断，具体、可执行，不要空话。",
          "第 2 轮：针对前面同事的方案挑问题、补漏洞，并修正自己的部分。",
          "第 3 轮：收敛，给出最终版要点和仍存在的风险。"]

OPENAPI = {
    "openapi": "3.0.0",
    "info": {"title": "AI Bot Group Chat API", "version": "1.1.0",
             "description": "多 Agent 任务协作 + 群聊 API。完整文档见仓库 docs/API.md"},
    "paths": {
        "/api/health": {"get": {"summary": "健康检查"}},
        "/api/teams": {"get": {"summary": "团队预设 dev/quant"}},
        "/api/task": {"post": {"summary": "多 Agent 任务协作，返回讨论记录+成果 Markdown"}},
        "/api/state": {"get": {"summary": "群聊状态"}},
        "/api/start": {"post": {"summary": "开始群聊"}},
        "/api/stop": {"post": {"summary": "停止群聊"}},
        "/api/message": {"post": {"summary": "用户插话（可 @Bot）"}},
        "/api/bots": {"post": {"summary": "保存 Bot 列表（受档位上限约束）"}},
        "/api/persona/expand": {"post": {"summary": "人格扩写 api/template/none"}},
        "/api/payments/config": {"get": {"summary": "收费档位与广告配置"}},
        "/api/payments/orders": {"post": {"summary": "创建支付订单"}},
    },
}


def teams_public():
    return {"teams": {k: {"name": v[0], "members": [
        {"name": b.name, "emoji": b.emoji, "brief": b.brief} for b in v[1]]}
        for k, v in TEAMS.items()}}


def run_task(config, task, team_key="dev", rounds=2):
    team_name, members = TEAMS.get(team_key, TEAMS["dev"])
    try:
        rounds = max(1, min(3, int(rounds)))
    except (TypeError, ValueError):
        rounds = 2
    transcript = []
    for r in range(rounds):
        for bot in members:
            if config.use_demo:
                text = demo_reply(bot, task, transcript[-1]["name"] if transcript else "",
                                  seed_text=task)
            else:
                recent = "\n".join(f"{m['name']}: {m['text'][:600]}"
                                   for m in transcript[-8:])
                text = chat_completion(config, [
                    {"role": "system", "content": bot.persona},
                    {"role": "user", "content":
                     f"团队任务：{task}\n你的角色：{bot.name}（{bot.brief}）\n{PHASES[r]}\n"
                     f"同事已说：\n{recent or '（你是第一个发言）'}\n"
                     "只输出你这一轮的贡献，结构清晰，控制在 400 字内，代码用代码块。"}],
                    model=bot.model, temperature=bot.temperature)
            transcript.append({"bot_id": bot.id, "name": bot.name, "emoji": bot.emoji,
                               "color": bot.color, "round": r + 1, "text": text})
    joined = "\n\n".join(f"### {m['name']}（第{m['round']}轮）\n{m['text']}"
                         for m in transcript)
    if config.use_demo:
        deliverable = (f"# 任务成果：{task}\n\n> 演示模式汇总（配置 API 后由模型生成正式成果文档）\n\n"
                       f"## 团队讨论记录\n\n{joined}\n\n## 下一步\n- 配置 API 后重新运行，获得正式汇总产出\n")
    else:
        deliverable = chat_completion(config, [
            {"role": "system", "content": "你是汇总者，把团队讨论整理成可直接使用的成果文档。"},
            {"role": "user", "content":
             f"任务：{task}\n团队讨论如下：\n{joined}\n\n请输出 Markdown 成果文档："
             "结论摘要、方案/成果主体（含代码或策略定义）、风险与待验证项、下一步清单。"}],
            temperature=0.4)
    return {"team": team_name, "task": task, "rounds": rounds,
            "transcript": transcript, "deliverable_markdown": deliverable}
