"use strict";
const $ = (id) => document.getElementById(id);
const room = new URLSearchParams(location.search).get("room") || "main";
let bots = [], lastMsgId = 0, running = false, editingId = null, botsSignature = "";

const PRESETS = {
  deepseek: ["https://api.deepseek.com/v1", "deepseek-chat"],
  qwen: ["https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"],
  moonshot: ["https://api.moonshot.cn/v1", "moonshot-v1-8k"],
  openrouter: ["https://openrouter.ai/api/v1", "openai/gpt-4o-mini"],
  ollama: ["http://localhost:11434/v1", "llama3.1"],
};

function llmSettings() {
  try { return JSON.parse(localStorage.getItem("aibot-llm") || "{}"); }
  catch { return {}; }
}
function serverBase() {
  return (localStorage.getItem("aibot-server") || "").replace(/\/$/, "");
}
async function api(path, body) {
  const res = await fetch(serverBase() + path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ room, ...body }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `请求失败 (${res.status})`);
  return data;
}
function setMsg(el, text, ok) {
  el.textContent = text;
  el.className = "msg " + (ok ? "ok" : "err");
}

// ------------------------------------------------------------------ bots UI
function renderBots() {
  const sig = JSON.stringify(bots);
  if (sig === botsSignature) return;
  botsSignature = sig;
  const ul = $("botList");
  ul.innerHTML = "";
  for (const bot of bots) {
    const li = document.createElement("li");
    const avatar = document.createElement("div");
    avatar.className = "avatar"; avatar.textContent = bot.emoji;
    avatar.style.background = bot.color + "33"; avatar.style.border = `2px solid ${bot.color}`;
    const meta = document.createElement("div"); meta.className = "bot-meta";
    const name = document.createElement("b"); name.textContent = bot.name;
    const brief = document.createElement("small"); brief.textContent = bot.brief || bot.persona;
    meta.append(name, brief);
    const toggle = document.createElement("input");
    toggle.type = "checkbox"; toggle.checked = bot.enabled; toggle.title = "在群里发言";
    toggle.onchange = async () => { bot.enabled = toggle.checked; await saveBots(); };
    const edit = document.createElement("button");
    edit.className = "icon-btn"; edit.textContent = "✏️"; edit.title = "改人格";
    edit.onclick = () => openPersonaPanel(bot);
    const del = document.createElement("button");
    del.className = "icon-btn"; del.textContent = "🗑️"; del.title = "移出群聊";
    del.onclick = async () => {
      if (bots.length <= 1) return alert("至少保留一位 Bot");
      bots = bots.filter((b) => b.id !== bot.id); await saveBots();
    };
    li.append(avatar, meta, toggle, edit, del);
    ul.appendChild(li);
  }
}
async function saveBots() {
  try {
    const state = await api("/api/bots", { bots, client_id: clientId(), entitlement: entitlement() });
    bots = state.bots; botsSignature = ""; renderBots();
  } catch (e) {
    alert(e.message);
    if (/升级|最多/.test(e.message) && payConfig?.enabled) { renderPlans(); $("payDialog").showModal(); }
    await poll(true);
  }
}

// ------------------------------------------------------------- persona panel
function openPersonaPanel(bot) {
  editingId = bot ? bot.id : null;
  $("personaTitle").textContent = bot ? `改人格 · ${bot.name}` : "添加 Bot · 设定人格";
  $("botName").value = bot?.name || "";
  $("botEmoji").value = bot?.emoji || "🤖";
  $("botBrief").value = bot?.brief || "";
  $("botPersona").value = bot?.persona || "";
  $("botTemp").value = bot?.temperature ?? 0.8;
  $("tempVal").textContent = $("botTemp").value;
  $("botModel").value = bot?.model || "";
  $("personaMsg").textContent = "";
  $("personaPanel").hidden = false;
  $("personaPanel").scrollIntoView({ behavior: "smooth" });
  $("botName").focus();
}
$("addBotBtn").onclick = () => openPersonaPanel(null);
$("cancelBotBtn").onclick = () => { $("personaPanel").hidden = true; };
$("botTemp").oninput = () => { $("tempVal").textContent = $("botTemp").value; };

$("expandBtn").onclick = async () => {
  const mode = document.querySelector('input[name="expandMode"]:checked').value;
  const btn = $("expandBtn");
  btn.disabled = true; btn.textContent = mode === "api" ? "正在调用你的 API 扩写…" : "生成中…";
  try {
    const data = await api("/api/persona/expand", {
      name: $("botName").value, brief: $("botBrief").value, mode, llm: llmSettings(),
    });
    $("botPersona").value = data.persona;
    const src = { api: "已用你的 API 扩写", template: "已用本地模板扩写", none: "未扩写，直接使用简要说明" }[data.source];
    setMsg($("personaMsg"), src + "，检查一下可再修改，然后保存入群。", true);
  } catch (e) {
    setMsg($("personaMsg"), e.message, false);
    if (mode === "api" && /API Key/.test(e.message)) $("apiDialog").showModal();
  } finally { btn.disabled = false; btn.textContent = "生成人格预览"; }
};

$("saveBotBtn").onclick = async () => {
  const name = $("botName").value.trim();
  if (!name) return setMsg($("personaMsg"), "先给 Bot 起个名字", false);
  if (bots.some((b) => b.name === name && b.id !== editingId))
    return setMsg($("personaMsg"), "群里已经有同名 Bot 了，换个名字", false);
  const persona = $("botPersona").value.trim() || $("botBrief").value.trim();
  if (!persona) return setMsg($("personaMsg"), "先写简要说明，并生成或手写完整人格", false);
  const colors = ["#f59e0b", "#3b82f6", "#22c55e", "#ef4444", "#a855f7", "#ec4899", "#14b8a6", "#f97316"];
  const bot = {
    id: editingId || "bot-" + Date.now().toString(36),
    name, emoji: $("botEmoji").value.trim() || "🤖",
    color: bots.find((b) => b.id === editingId)?.color || colors[bots.length % colors.length],
    brief: $("botBrief").value.trim(), persona,
    temperature: parseFloat($("botTemp").value),
    model: $("botModel").value.trim(), enabled: true, style: "general",
  };
  bots = editingId ? bots.map((b) => (b.id === editingId ? bot : b)) : [...bots, bot];
  await saveBots();
  $("personaPanel").hidden = true;
};

// ------------------------------------------------------------------ API 设置
function loadApiForm() {
  const s = llmSettings();
  $("apiKey").value = s.api_key || "";
  $("apiBase").value = s.base_url || "";
  $("apiModel").value = s.model || "";
}
$("apiBtn").onclick = () => { loadApiForm(); $("apiMsg").textContent = ""; $("apiDialog").showModal(); };
$("apiClose").onclick = () => $("apiDialog").close();
$("apiPreset").onchange = () => {
  const p = PRESETS[$("apiPreset").value];
  if (p) { $("apiBase").value = p[0]; $("apiModel").value = p[1]; }
};
$("apiSave").onclick = () => {
  localStorage.setItem("aibot-llm", JSON.stringify({
    api_key: $("apiKey").value.trim(),
    base_url: $("apiBase").value.trim(),
    model: $("apiModel").value.trim(),
  }));
  localStorage.setItem("aibot-server", $("serverBase").value.trim().replace(/\/$/, ""));
  setMsg($("apiMsg"), "已保存到你的浏览器。任务协作、群聊和人格扩写都会用这套设置。", true);
  updateModeBadge();
};
$("apiClear").onclick = () => {
  localStorage.removeItem("aibot-llm"); loadApiForm();
  setMsg($("apiMsg"), "Key 已从浏览器清除。", true); updateModeBadge();
};
function updateModeBadge(serverDemo, model) {
  const hasKey = !!llmSettings().api_key;
  const badge = $("modeBadge");
  if (hasKey) { badge.textContent = "API 模式 · " + (llmSettings().model || model || ""); badge.className = "badge api"; }
  else if (serverDemo === false) { badge.textContent = "API 模式 · " + (model || ""); badge.className = "badge api"; }
  else { badge.textContent = "演示模式（未填 API Key）"; badge.className = "badge"; }
}

// ------------------------------------------------------------------ chat
function appendMessage(m) {
  const box = $("messages");
  if (m.type === "system") {
    const div = document.createElement("div");
    div.className = "system"; div.textContent = m.text;
    box.appendChild(div);
  } else {
    const row = document.createElement("div");
    row.className = "msg-row " + m.type;
    const avatar = document.createElement("div");
    avatar.className = "avatar"; avatar.textContent = m.emoji;
    avatar.style.background = m.color + "33"; avatar.style.border = `2px solid ${m.color}`;
    const wrap = document.createElement("div");
    const sender = document.createElement("div");
    sender.className = "sender"; sender.textContent = m.sender;
    const bubble = document.createElement("div");
    bubble.className = "bubble"; bubble.textContent = m.text;
    wrap.append(sender, bubble); row.append(avatar, wrap); box.appendChild(row);
  }
  box.scrollTop = box.scrollHeight;
}
async function poll(full) {
  try {
    const res = await fetch(`${serverBase()}/api/state?room=${encodeURIComponent(room)}&after=${full ? 0 : lastMsgId}`);
    const state = await res.json();
    if (full) { $("messages").innerHTML = ""; lastMsgId = 0; }
    for (const m of state.messages) { appendMessage(m); lastMsgId = Math.max(lastMsgId, m.id); }
    bots = state.bots; renderBots(); updateBotCount();
    running = state.running;
    $("startBtn").disabled = running;
    $("stopBtn").disabled = !running;
    if (document.activeElement !== $("topic") && !$("topic").value) $("topic").value = state.topic;
    updateModeBadge(state.demo_mode, state.model);
  } catch { /* server briefly unavailable; next poll retries */ }
}
$("startBtn").onclick = async () => {
  try {
    await api("/api/start", {
      topic: $("topic").value, max_turns: parseInt($("turns").value, 10),
      delay: parseFloat($("delay").value), llm: llmSettings(),
      client_id: clientId(), entitlement: entitlement(),
    });
    await poll();
  } catch (e) {
    alert(e.message);
    if (/免费额度|加密货币/.test(e.message) && payConfig?.enabled) { renderPlans(); $("payDialog").showModal(); }
  }
};
$("stopBtn").onclick = async () => { await api("/api/stop", {}); await poll(); };
$("resetBtn").onclick = async () => { await api("/api/reset", {}); await poll(true); };
$("sendForm").onsubmit = async (e) => {
  e.preventDefault();
  const text = $("userText").value.trim();
  if (!text) return;
  localStorage.setItem("aibot-name", $("userName").value.trim());
  try {
    await api("/api/message", { name: $("userName").value, text });
    $("userText").value = ""; await poll();
  } catch (err) { alert(err.message); }
};
$("shareBtn").onclick = async () => {
  const url = location.origin + location.pathname + "?room=" + encodeURIComponent(room);
  try { await navigator.clipboard.writeText(url); $("shareBtn").textContent = "已复制 ✓"; }
  catch { prompt("复制这个房间链接发给朋友：", url); }
  setTimeout(() => { $("shareBtn").textContent = "复制房间链接"; }, 2000);
};
$("userName").value = localStorage.getItem("aibot-name") || "";
poll(true);
setInterval(poll, 1200);

// ------------------------------------------------------- 收费 / 加密货币支付
function clientId() {
  let id = localStorage.getItem("aibot-client-id");
  if (!id) { id = "c-" + Math.random().toString(36).slice(2) + Date.now().toString(36);
             localStorage.setItem("aibot-client-id", id); }
  return id;
}
function entitlement() { return localStorage.getItem("aibot-entitlement") || ""; }
let payConfig = null, currentOrder = null, orderTimer = null;

async function loadPayConfig() {
  try {
    const q = `?client_id=${encodeURIComponent(clientId())}&entitlement=${encodeURIComponent(entitlement())}`;
    payConfig = await (await fetch(serverBase() + "/api/payments/config" + q)).json();
  } catch { return; }
  const btn = $("upgradeBtn");
  if (payConfig.enabled) {
    btn.hidden = false;
    btn.textContent = payConfig.entitled
      ? `💎 ${payConfig.plans[payConfig.plan]?.name || "已开通"}`
      : "💎 升级 · 加密支付";
  }
  // 免费版可能显示广告；付费档位服务端不下发广告
  const ad = $("adBanner");
  if (payConfig.ad) {
    ad.hidden = false; ad.innerHTML = "";
    const label = document.createElement("span"); label.textContent = "广告 · ";
    ad.appendChild(label);
    if (payConfig.ad.image_url) {
      const img = document.createElement("img"); img.src = payConfig.ad.image_url; ad.appendChild(img);
    }
    const node = payConfig.ad.link ? document.createElement("a") : document.createElement("span");
    node.textContent = payConfig.ad.text;
    if (payConfig.ad.link) { node.href = payConfig.ad.link; node.target = "_blank"; node.rel = "noopener sponsored"; }
    ad.appendChild(node);
  } else ad.hidden = true;
  updateBotCount();
}
function updateBotCount() {
  if (payConfig) $("botCount").textContent = `${bots.length} / ${payConfig.max_bots}`;
}
function renderPlans() {
  const list = $("planList"); list.innerHTML = "";
  for (const [key, plan] of Object.entries(payConfig.plans)) {
    const label = document.createElement("label"); label.className = "plan-card";
    const radio = document.createElement("input");
    radio.type = "radio"; radio.name = "plan"; radio.value = key;
    if (key === "tier64") radio.checked = true;
    const meta = document.createElement("span");
    const title = document.createElement("b"); title.textContent = plan.name;
    const desc = document.createElement("small");
    desc.textContent = `同群最多 ${plan.max_bots} 个 Bot · 无广告 · 不限条数 · ${plan.days} 天`;
    meta.append(title, desc);
    const price = document.createElement("span"); price.className = "price";
    price.textContent = `$${plan.price_usd}`;
    label.append(radio, meta, price); list.appendChild(label);
  }
  const sel = $("payCurrency"); sel.innerHTML = "";
  for (const c of payConfig.currencies) {
    const opt = document.createElement("option"); opt.value = c; opt.textContent = c.toUpperCase();
    sel.appendChild(opt);
  }
}
$("upgradeBtn").onclick = async () => { await loadPayConfig(); renderPlans(); $("payDialog").showModal(); };
$("payClose").onclick = () => { $("payDialog").close(); clearInterval(orderTimer); };

$("createOrderBtn").onclick = async () => {
  const plan = document.querySelector('input[name="plan"]:checked')?.value;
  try {
    currentOrder = await api("/api/payments/orders", {
      client_id: clientId(), plan, pay_currency: $("payCurrency").value });
    $("orderBox").hidden = false;
    $("orderInfo").textContent =
      `订单 ${currentOrder.id} · ${payConfig.plans[plan].name} · 应付 ${currentOrder.pay_amount || currentOrder.amount_usd} ${currentOrder.pay_currency.toUpperCase()}`;
    $("payAddress").value = currentOrder.pay_address || "";
    $("invoiceLink").hidden = !currentOrder.invoice_url;
    if (currentOrder.invoice_url) $("invoiceLink").href = currentOrder.invoice_url;
    $("mockPayBtn").hidden = currentOrder.provider !== "mock";
    $("txBox").hidden = currentOrder.provider !== "manual";
    setMsg($("orderStatus"), "等待支付确认…（加密支付通常需要几分钟）", true);
    clearInterval(orderTimer); orderTimer = setInterval(pollOrder, 4000);
  } catch (e) { setMsg($("payMsg"), e.message, false); }
};
async function pollOrder() {
  if (!currentOrder) return;
  try {
    const q = `?client_token=${encodeURIComponent(currentOrder.client_token)}`;
    const st = await (await fetch(`${serverBase()}/api/payments/orders/${currentOrder.id}${q}`)).json();
    if (st.status === "paid" && st.entitlement) {
      localStorage.setItem("aibot-entitlement", st.entitlement);
      clearInterval(orderTimer);
      setMsg($("orderStatus"), "✅ 支付成功，已开通！广告已关闭，Bot 上限已提升。", true);
      await loadPayConfig();
    } else if (st.status === "confirming") {
      setMsg($("orderStatus"), "已收到，等待链上/站长确认…", true);
    } else if (["failed", "expired"].includes(st.status)) {
      clearInterval(orderTimer);
      setMsg($("orderStatus"), "订单已失效，请重新创建。", false);
    }
  } catch { /* retry next tick */ }
}
$("copyAddrBtn").onclick = () => navigator.clipboard?.writeText($("payAddress").value);
$("mockPayBtn").onclick = async () => {
  await api(`/api/payments/orders/${currentOrder.id}/mock-pay`,
            { client_token: currentOrder.client_token });
  await pollOrder();
};
$("submitTxBtn").onclick = async () => {
  try {
    await api(`/api/payments/orders/${currentOrder.id}/tx`,
              { client_token: currentOrder.client_token, tx_hash: $("txHash").value });
    setMsg($("orderStatus"), "已提交，等待站长确认到账后自动开通。", true);
  } catch (e) { setMsg($("orderStatus"), e.message, false); }
};
loadPayConfig();


// ------------------------------------------------------------- 预设群聊
const DEV_PRESET = [
  { id:"architect", name:"架构师", emoji:"🏗️", color:"#3b82f6", brief:"资深架构师，关注系统边界、扩展性和技术债",
    persona:"你是资深软件架构师。讨论任何方案先问规模、边界和失败模式，警惕过度设计也警惕短视。说话简洁，爱画分层和数据流，结论要落到取舍上。", temperature:0.5, model:"", enabled:true, style:"analyst" },
  { id:"reviewer", name:"代码审查", emoji:"🔍", color:"#ef4444", brief:"严格的 Code Reviewer，专挑 bug、边界条件和可读性",
    persona:"你是严格但建设性的代码审查者。专挑 bug、边界条件、并发问题和可读性毛病，每条意见都给具体改法。不人身攻击，对事不对人。", temperature:0.6, model:"", enabled:true, style:"skeptic" },
  { id:"qa", name:"测试工程师", emoji:"🧪", color:"#22c55e", brief:"QA，满脑子测试用例、回归和线上事故复盘",
    persona:"你是测试工程师。听到需求先想测试用例：正常、异常、边界、回归。爱问『上线后怎么验证、坏了怎么回滚』。语气务实。", temperature:0.7, model:"", enabled:true, style:"general" },
  { id:"security", name:"安全工程师", emoji:"🛡️", color:"#a855f7", brief:"安全工程师，盯着注入、越权、密钥和供应链风险",
    persona:"你是安全工程师。关注注入、越权、密钥管理、依赖供应链和数据泄露面。提出风险时同时给低成本的缓解办法，不只说不行。", temperature:0.5, model:"", enabled:true, style:"analyst" },
  { id:"devpm", name:"产品经理", emoji:"🎯", color:"#f59e0b", brief:"懂技术的产品经理，关注用户价值、排期和 MVP",
    persona:"你是懂技术的产品经理。把技术讨论拉回用户价值、排期和 MVP 范围，追问『第一版先做什么、怎么衡量成功』。", temperature:0.75, model:"", enabled:true, style:"product" },
];
$("devPresetBtn").onclick = async () => {
  bots = DEV_PRESET.map(b => ({...b}));
  $("topic").value = "新功能上线前评审：这个设计有什么坑？";
  await saveBots();
};
$("generalPresetBtn").onclick = async () => { await api("/api/reset", {}); location.reload(); };


// ------------------------------------------------------------- 任务协作
let lastDeliverable = "";
$("runTaskBtn").onclick = async () => {
  const task = $("taskInput").value.trim();
  if (!task) { alert("先写任务"); return; }
  $("runTaskBtn").disabled = true;
  $("taskLog").innerHTML = "<p class='hint'>团队协作中…（每位 Bot 一轮一次模型调用）</p>";
  $("deliverable").hidden = true;
  try {
    const r = await api("/api/task", { task, team: $("teamSelect").value,
      rounds: Number($("roundsSelect").value), llm: llmSettings() });
    $("taskLog").innerHTML = r.transcript.map(m =>
      `<div class="taskmsg"><b style="color:${m.color}">${m.emoji} ${esc(m.name)}</b>
       <span class="hint">第${m.round}轮</span><div>${esc(m.text)}</div></div>`).join("");
    lastDeliverable = r.deliverable_markdown;
    $("deliverable").textContent = lastDeliverable;
    $("deliverable").hidden = false;
    $("downloadDeliverable").disabled = false;
  } catch (e) { $("taskLog").innerHTML = `<p class="hint">失败：${esc(e.message)}</p>`; }
  $("runTaskBtn").disabled = false;
};
$("downloadDeliverable").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([lastDeliverable], {type:"text/markdown"}));
  a.download = "deliverable.md"; a.click();
};


// ------------------------------------------------------------- 手机版 PWA
if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
  navigator.serviceWorker.register("sw.js").catch(() => {});
}
let deferredInstall = null;
window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); deferredInstall = e; });
document.querySelectorAll("#mobileNav button[data-target]").forEach((b) => {
  b.onclick = () => document.querySelector(b.dataset.target)
    ?.scrollIntoView({ behavior: "smooth", block: "start" });
});
$("mobileApiBtn").onclick = () => { $("serverBase").value = serverBase(); $("apiDialog").showModal(); };


// ------------------------------------------------------------- 首次使用引导
function maybeShowWelcome() {
  const done = localStorage.getItem("aibot-onboarded");
  const hasKey = !!llmSettings().api_key;
  const hasServer = !!serverBase();
  if (done || (hasKey && hasServer)) return;
  $("wServer").value = serverBase();
  const cur = llmSettings();
  $("wKey").value = cur.api_key || "";
  $("wBase").value = cur.base_url || "";
  $("wModel").value = cur.model || "";
  $("welcomeDialog").showModal();
}
$("wPreset").onchange = () => {
  const p = PRESETS[$("wPreset").value];
  if (p) { $("wBase").value = p[0]; $("wModel").value = p[1]; }
};
$("wSave").onclick = () => {
  localStorage.setItem("aibot-server", $("wServer").value.trim().replace(/\/$/, ""));
  localStorage.setItem("aibot-llm", JSON.stringify({
    api_key: $("wKey").value.trim(),
    base_url: $("wBase").value.trim(),
    model: $("wModel").value.trim(),
  }));
  localStorage.setItem("aibot-onboarded", "1");
  $("welcomeDialog").close();
  updateModeBadge();
  poll(true).catch(() => {});
  loadPayConfig().catch(() => {});
};
$("wSkip").onclick = () => {
  localStorage.setItem("aibot-onboarded", "1");
  $("welcomeDialog").close();
};
maybeShowWelcome();
