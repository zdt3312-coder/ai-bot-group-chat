import json
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .llm import LLMError, apply_llm_override, expand_persona
from .payments import PaymentError, PaymentService, verify_entitlement
from .room import RoomManager
from .tasks import OPENAPI, run_task, teams_public

def _static_dir():
    # PyInstaller .exe unpacks bundled files to sys._MEIPASS
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "static")


STATIC_DIR = _static_dir()
_CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                  ".js": "application/javascript; charset=utf-8",
                  ".webmanifest": "application/manifest+json; charset=utf-8",
                  ".svg": "image/svg+xml"}


def make_handler(config, rooms, payments=None):
    payments = payments or PaymentService(config)
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # keep logs clean; never log bodies/keys
            pass

        # ------------------------------------------------------------ helpers
        def _send_json(self, obj, status=200):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):  # 手机 App 跨域预检
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Admin-Token")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _read_json(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > 200_000:
                raise ValueError("请求太大了")
            raw = self.rfile.read(length) if length else b"{}"
            return json.loads(raw.decode("utf-8") or "{}")

        def _room(self, data):
            return rooms.get(str(data.get("room") or "main"))

        def _entitlement(self, token, client_id):
            if not config.payment_enabled:
                return {"plan": "self-hosted", "max_bots": 128, "ad_free": True}
            return verify_entitlement(payments.secret, token, str(client_id or ""))

        def _max_bots(self, entitled):
            return entitled["max_bots"] if entitled else config.free_max_bots

        # ------------------------------------------------------------ routes
        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/api/payments/config":
                q = parse_qs(parsed.query)
                entitled = self._entitlement(
                    (q.get("entitlement") or [""])[0], (q.get("client_id") or [""])[0])
                result = payments.public_config()
                result["entitled"] = bool(entitled)
                result["plan"] = entitled["plan"] if entitled else "free"
                result["max_bots"] = self._max_bots(entitled)
                # Free tier may show ads; every paid tier is ad-free.
                if config.ads_enabled and not (entitled and entitled["plan"] != "self-hosted"):
                    result["ad"] = {"text": config.ad_text or "广告位招租",
                                    "link": config.ad_link,
                                    "image_url": config.ad_image_url}
                return self._send_json(result)
            if parsed.path.startswith("/api/payments/orders/"):
                order_id = parsed.path.rsplit("/", 1)[-1]
                token = (parse_qs(parsed.query).get("client_token") or [""])[0]
                try:
                    return self._send_json(payments.order_status(order_id, token))
                except PaymentError as e:
                    return self._send_json({"error": str(e)}, 400)
            if parsed.path == "/api/openapi.json":
                return self._send_json(OPENAPI)
            if parsed.path == "/api/teams":
                return self._send_json(teams_public())
            if parsed.path == "/api/health":
                return self._send_json({"ok": True, "demo_mode": config.use_demo})
            if parsed.path == "/api/state":
                q = parse_qs(parsed.query)
                room = rooms.get((q.get("room") or ["main"])[0])
                try:
                    after = int((q.get("after") or ["0"])[0])
                except ValueError:
                    after = 0
                return self._send_json(room.state(after_id=after))
            name = "index.html" if parsed.path in ("/", "") else parsed.path.lstrip("/")
            if name not in ("index.html", "style.css", "app.js", "manifest.webmanifest", "sw.js", "icon.svg"):
                return self._send_json({"error": "not found"}, 404)
            path = os.path.join(STATIC_DIR, name)
            try:
                with open(path, "rb") as f:
                    body = f.read()
            except OSError:
                return self._send_json({"error": "static file missing"}, 500)
            self.send_response(200)
            self.send_header("Content-Type", _CONTENT_TYPES[os.path.splitext(name)[1]])
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            try:
                path = urlparse(self.path).path
                if path.startswith("/api/payments/webhook/"):
                    length = int(self.headers.get("Content-Length") or 0)
                    raw = self.rfile.read(length) if length else b"{}"
                    if path.endswith("/nowpayments"):
                        result = payments.webhook_nowpayments(
                            raw, self.headers.get("x-nowpayments-sig", ""))
                    elif path.endswith("/btcpay"):
                        result = payments.webhook_btcpay(
                            raw, self.headers.get("BTCPay-Sig", ""))
                    else:
                        return self._send_json({"error": "not found"}, 404)
                    return self._send_json({"ok": True, "order": result})
                data = self._read_json()
                if path == "/api/persona/expand":
                    # Persona expansion is an OPTION chosen in the UI:
                    #   mode=api      -> expand with the user's own LLM API
                    #   mode=template -> local template, no API call
                    #   mode=none     -> use the brief as-is, no expansion
                    mode = str(data.get("mode") or "api")
                    name = str(data.get("name") or "Bot")
                    brief = str(data.get("brief") or "")
                    if mode == "none":
                        if len(brief.strip()) < 2:
                            raise LLMError("先用一句话简要说明这个 Bot 的人格")
                        return self._send_json({"persona": brief.strip(), "source": "none"})
                    effective = apply_llm_override(config, data.get("llm"))
                    persona, source = expand_persona(
                        effective, name, brief, use_template=(mode == "template"))
                    return self._send_json({"persona": persona, "source": source})
                if path == "/api/payments/orders":
                    order = payments.create_order(
                        data.get("client_id"), data.get("plan"), data.get("pay_currency"))
                    result = order.public()
                    result["client_token"] = order.client_token
                    return self._send_json(result)
                if path.startswith("/api/payments/orders/"):
                    order_id = path.split("/")[4]
                    action = path.rsplit("/", 1)[-1]
                    if action == "tx":
                        return self._send_json(payments.submit_tx(
                            order_id, data.get("client_token"), data.get("tx_hash")))
                    if action == "mock-pay":
                        return self._send_json(payments.mock_pay(
                            order_id, data.get("client_token")))
                    if action == "admin-confirm":
                        return self._send_json(payments.admin_confirm(
                            order_id, self.headers.get("X-Admin-Token", "")))
                    return self._send_json({"error": "not found"}, 404)
                if path == "/api/task":
                    task = str(data.get("task") or "").strip()
                    if not task:
                        return self._send_json({"error": "task 不能为空"}, 400)
                    if len(task) > 4000:
                        return self._send_json({"error": "task 过长（上限 4000 字）"}, 400)
                    effective = apply_llm_override(config, data.get("llm") or data.get("api"))
                    return self._send_json(run_task(
                        effective, task, str(data.get("team") or "dev"),
                        data.get("rounds", 2)))
                room = self._room(data)
                if path == "/api/message":
                    msg = room.add_user_message(data.get("name"), data.get("text"))
                    return self._send_json({"message": msg})
                if path == "/api/start":
                    max_turns = data.get("max_turns")
                    if config.payment_enabled:
                        entitled = self._entitlement(
                            data.get("entitlement"), data.get("client_id"))
                        if not entitled:
                            remaining = config.free_turns - room.bot_messages_used
                            if remaining <= 0:
                                return self._send_json({
                                    "error": "免费额度已用完，用加密货币开通后继续畅聊",
                                    "payment_required": True,
                                    "payments": payments.public_config()}, 402)
                            try:
                                max_turns = min(int(max_turns or remaining), remaining)
                            except (TypeError, ValueError):
                                max_turns = remaining
                    room.start(topic=data.get("topic"), max_turns=max_turns,
                               delay=data.get("delay"), llm_override=data.get("llm"))
                    return self._send_json(room.state())
                if path == "/api/stop":
                    room.stop()
                    return self._send_json(room.state())
                if path == "/api/reset":
                    room.reset()
                    return self._send_json(room.state())
                if path == "/api/bots":
                    entitled = self._entitlement(data.get("entitlement"), data.get("client_id"))
                    limit = self._max_bots(entitled)
                    if isinstance(data.get("bots"), list) and len(data["bots"]) > limit:
                        return self._send_json({
                            "error": f"当前档位同群最多 {limit} 个 Bot，升级后可开 32 / 64 / 128 Bot 大群",
                            "payment_required": True,
                            "payments": payments.public_config()}, 402)
                    room.set_bots(data.get("bots"))
                    return self._send_json(room.state())
                return self._send_json({"error": "not found"}, 404)
            except (ValueError, LLMError, PaymentError) as e:
                return self._send_json({"error": str(e)}, 400)
            except Exception as e:  # pragma: no cover
                return self._send_json({"error": f"服务器错误：{e}"}, 500)

    return Handler


def serve(config):
    rooms = RoomManager(config)
    server = ThreadingHTTPServer((config.host, config.port), make_handler(config, rooms))
    mode = "演示模式（未配置 API Key，Bot 用模板聊天）" if config.use_demo else f"API 模式（{config.llm_model}）"
    url = f"http://127.0.0.1:{config.port}"
    print(f"AI Bot 群聊已启动：{url}  [{mode}]", flush=True)
    print("关闭这个窗口即可停止。", flush=True)
    if os.getenv("OPEN_BROWSER") in ("1", "true", "yes"):
        threading.Timer(0.8, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
