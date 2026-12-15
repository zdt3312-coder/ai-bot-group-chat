"""Crypto payments: charge for the group chat, paid in cryptocurrency.

Design (read this before enabling):
- OFF by default. Self-hosting for yourself stays free.
- Money never touches this server: NOWPayments / BTCPay create the invoice
  and settle to *your* account, or (manual mode) the buyer sends crypto
  straight to *your* wallet address. No private keys are ever handled here.
- After payment is confirmed (provider webhook, or admin confirmation in
  manual mode) the buyer gets a signed entitlement token stored in their
  browser; the server only verifies the signature and expiry.

Providers:
  mock        local testing only, "pay" button simulates success
  manual      show your wallet address, buyer submits tx hash, you confirm
  nowpayments https://nowpayments.io  (BTC/ETH/USDT/USDC/SOL/... 300+ coins)
  btcpay      your own BTCPay Server   (self-hosted, no middleman)
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field

# Paid tiers are by how many bots may share one group. Every paid tier is
# ad-free; the free tier shows ads and caps the bot count (FREE_MAX_BOTS).
PLANS = {
    "tier32": {"name": "进阶版 · 32 Bot", "days": 30, "price_usd": 4.99, "max_bots": 32},
    "tier64": {"name": "专业版 · 64 Bot", "days": 30, "price_usd": 9.99, "max_bots": 64},
    "tier128": {"name": "旗舰版 · 128 Bot", "days": 30, "price_usd": 19.99, "max_bots": 128},
}
DEFAULT_CURRENCIES = ["usdttrc20", "usdterc20", "btc", "eth", "sol", "usdc"]


class PaymentError(Exception):
    pass


@dataclass
class Order:
    id: str
    client_id: str
    client_token: str          # secret the buyer's browser uses to poll status
    plan: str
    amount_usd: float
    pay_currency: str = ""
    pay_amount: str = ""
    pay_address: str = ""
    invoice_url: str = ""
    provider: str = "mock"
    provider_id: str = ""
    status: str = "waiting"    # waiting | confirming | paid | failed | expired
    tx_hash: str = ""
    created_at: int = field(default_factory=lambda: int(time.time()))
    paid_at: int = 0

    def public(self):
        d = asdict(self)
        d.pop("client_token")
        d.pop("client_id")
        return d


class OrderStore:
    """JSON-file backed orders (survives restarts when DATA_DIR is a volume)."""

    def __init__(self, data_dir):
        self._lock = threading.Lock()
        self._orders = {}
        self._path = os.path.join(data_dir, "orders.json") if data_dir else ""
        if self._path and os.path.exists(self._path):
            try:
                with open(self._path, encoding="utf-8") as f:
                    for raw in json.load(f):
                        order = Order(**raw)
                        self._orders[order.id] = order
            except Exception:
                pass  # corrupt store must not stop the chat from starting

    def _save(self):
        if not self._path:
            return
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        tmp = self._path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump([asdict(o) for o in self._orders.values()], f)
        os.replace(tmp, self._path)

    def add(self, order):
        with self._lock:
            self._orders[order.id] = order
            self._save()
        return order

    def get(self, order_id):
        return self._orders.get(order_id)

    def find_by_provider_id(self, provider_id):
        for order in self._orders.values():
            if order.provider_id and order.provider_id == str(provider_id):
                return order
        return None

    def update(self, order, **changes):
        with self._lock:
            for k, v in changes.items():
                setattr(order, k, v)
            self._save()
        return order


# ---------------------------------------------------------------- entitlement
def issue_entitlement(secret, client_id, plan):
    days = PLANS[plan]["days"]
    payload = {"client_id": client_id, "plan": plan,
               "max_bots": PLANS[plan]["max_bots"], "ad_free": True,
               "exp": int(time.time()) + days * 86400}
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}", payload["exp"]


def verify_entitlement(secret, token, client_id):
    try:
        body, sig = (token or "").split(".", 1)
        expected = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if payload.get("client_id") != client_id or payload.get("exp", 0) < time.time():
            return None
        return payload
    except Exception:
        return None


# ------------------------------------------------------------------- service
class PaymentService:
    def __init__(self, config):
        self.config = config
        self.store = OrderStore(config.data_dir)
        self.secret = config.payment_secret or self._load_or_create_secret()

    def _load_or_create_secret(self):
        if self.config.data_dir:
            path = os.path.join(self.config.data_dir, ".payment_secret")
            try:
                if os.path.exists(path):
                    return open(path, encoding="utf-8").read().strip()
                os.makedirs(self.config.data_dir, exist_ok=True)
                secret = secrets.token_hex(32)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(secret)
                os.chmod(path, 0o600)
                return secret
            except OSError:
                pass
        return secrets.token_hex(32)  # in-memory: entitlements reset on restart

    # -------------------------------------------------------------- config
    def public_config(self):
        cfg = self.config
        return {
            "enabled": cfg.payment_enabled,
            "provider": cfg.payment_provider if cfg.payment_enabled else "",
            "free_turns": cfg.free_turns,
            "currencies": cfg.payment_currencies,
            "free_max_bots": cfg.free_max_bots,
            "plans": {k: {"name": v["name"], "days": v["days"],
                          "max_bots": v["max_bots"], "ad_free": True,
                          "price_usd": cfg.plan_prices.get(k, v["price_usd"])}
                      for k, v in PLANS.items()},
        }

    def price(self, plan):
        return float(self.config.plan_prices.get(plan, PLANS[plan]["price_usd"]))

    # -------------------------------------------------------------- orders
    def create_order(self, client_id, plan, pay_currency):
        cfg = self.config
        if not cfg.payment_enabled:
            raise PaymentError("收费功能未开启")
        if plan not in PLANS:
            raise PaymentError("套餐不存在")
        client_id = (client_id or "").strip()[:64]
        if not client_id:
            raise PaymentError("缺少 client_id")
        order = Order(
            id=uuid.uuid4().hex[:16], client_id=client_id,
            client_token=secrets.token_hex(16), plan=plan,
            amount_usd=self.price(plan),
            pay_currency=(pay_currency or cfg.payment_currencies[0]).lower()[:20],
            provider=cfg.payment_provider,
        )
        handler = {"mock": self._create_mock, "manual": self._create_manual,
                   "nowpayments": self._create_nowpayments,
                   "btcpay": self._create_btcpay}.get(cfg.payment_provider)
        if handler is None:
            raise PaymentError(f"未知支付服务商：{cfg.payment_provider}")
        handler(order)
        return self.store.add(order)

    def _create_mock(self, order):
        order.pay_address = "mock-address-for-testing-only"
        order.pay_amount = str(order.amount_usd)

    def _create_manual(self, order):
        if not self.config.payment_wallet_address:
            raise PaymentError("站长还没配置收款钱包地址（PAYMENT_WALLET_ADDRESS）")
        order.pay_address = self.config.payment_wallet_address
        order.pay_amount = str(order.amount_usd)  # assumes a USD stablecoin
        order.pay_currency = self.config.payment_wallet_currency

    def _http_json(self, url, payload, headers):
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", **headers}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raise PaymentError(f"支付服务商返回 {e.code}：{e.read().decode('utf-8', 'ignore')[:200]}") from e
        except Exception as e:
            raise PaymentError(f"支付服务商调用失败：{e}") from e

    def _create_nowpayments(self, order):
        cfg = self.config
        if not cfg.nowpayments_api_key:
            raise PaymentError("站长还没配置 NOWPAYMENTS_API_KEY")
        data = self._http_json(
            "https://api.nowpayments.io/v1/payment",
            {"price_amount": order.amount_usd, "price_currency": "usd",
             "pay_currency": order.pay_currency, "order_id": order.id,
             "order_description": f"AI Bot 群聊 {PLANS[order.plan]['name']}",
             "ipn_callback_url": f"{cfg.public_base_url}/api/payments/webhook/nowpayments"},
            {"x-api-key": cfg.nowpayments_api_key})
        order.provider_id = str(data.get("payment_id", ""))
        order.pay_address = data.get("pay_address", "")
        order.pay_amount = str(data.get("pay_amount", ""))
        order.invoice_url = data.get("invoice_url", "") or ""

    def _create_btcpay(self, order):
        cfg = self.config
        if not (cfg.btcpay_url and cfg.btcpay_store_id and cfg.btcpay_api_key):
            raise PaymentError("站长还没配置 BTCPay（BTCPAY_URL / BTCPAY_STORE_ID / BTCPAY_API_KEY）")
        data = self._http_json(
            f"{cfg.btcpay_url.rstrip('/')}/api/v1/stores/{cfg.btcpay_store_id}/invoices",
            {"amount": str(order.amount_usd), "currency": "USD",
             "metadata": {"order_id": order.id, "plan": order.plan},
             "checkout": {"redirectURL": cfg.public_base_url or None}},
            {"Authorization": f"token {cfg.btcpay_api_key}"})
        order.provider_id = str(data.get("id", ""))
        order.invoice_url = data.get("checkoutLink", "")

    # ------------------------------------------------------------ settling
    def mark_paid(self, order):
        if order.status != "paid":
            self.store.update(order, status="paid", paid_at=int(time.time()))
        token, exp = issue_entitlement(self.secret, order.client_id, order.plan)
        return token, exp

    def order_status(self, order_id, client_token):
        order = self.store.get(order_id)
        if order is None or not hmac.compare_digest(order.client_token, client_token or ""):
            raise PaymentError("订单不存在或凭证不正确")
        result = order.public()
        if order.status == "paid":
            token, exp = issue_entitlement(self.secret, order.client_id, order.plan)
            result["entitlement"] = token
            result["entitlement_exp"] = exp
        return result

    def submit_tx(self, order_id, client_token, tx_hash):
        order = self.store.get(order_id)
        if order is None or not hmac.compare_digest(order.client_token, client_token or ""):
            raise PaymentError("订单不存在或凭证不正确")
        tx_hash = (tx_hash or "").strip()[:200]
        if len(tx_hash) < 8:
            raise PaymentError("请填入完整的交易哈希（tx hash）")
        self.store.update(order, tx_hash=tx_hash, status="confirming")
        return order.public()

    def mock_pay(self, order_id, client_token):
        if self.config.payment_provider != "mock":
            raise PaymentError("模拟支付只在 mock 模式可用")
        order = self.store.get(order_id)
        if order is None or not hmac.compare_digest(order.client_token, client_token or ""):
            raise PaymentError("订单不存在或凭证不正确")
        self.mark_paid(order)
        return self.order_status(order_id, client_token)

    def admin_confirm(self, order_id, admin_token):
        if not self.config.admin_token or not hmac.compare_digest(
                self.config.admin_token, admin_token or ""):
            raise PaymentError("管理员凭证不正确")
        order = self.store.get(order_id)
        if order is None:
            raise PaymentError("订单不存在")
        self.mark_paid(order)
        return order.public()

    # ------------------------------------------------------------- webhooks
    def webhook_nowpayments(self, raw_body, signature):
        secret = self.config.nowpayments_ipn_secret
        if not secret:
            raise PaymentError("未配置 NOWPAYMENTS_IPN_SECRET")
        data = json.loads(raw_body.decode())
        # NOWPayments signs the JSON with keys sorted alphabetically.
        canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
        expected = hmac.new(secret.encode(), canonical.encode(), hashlib.sha512).hexdigest()
        if not hmac.compare_digest(expected, (signature or "").lower()):
            raise PaymentError("签名校验失败")
        order = self.store.get(str(data.get("order_id", ""))) or \
            self.store.find_by_provider_id(data.get("payment_id"))
        if order is None:
            raise PaymentError("订单不存在")
        status = str(data.get("payment_status", ""))
        if status in ("finished", "confirmed"):
            self.mark_paid(order)
        elif status in ("failed", "refunded", "expired"):
            self.store.update(order, status="failed" if status != "expired" else "expired")
        elif status in ("confirming", "sending", "partially_paid"):
            self.store.update(order, status="confirming")
        return order.public()

    def webhook_btcpay(self, raw_body, signature):
        secret = self.config.btcpay_webhook_secret
        if not secret:
            raise PaymentError("未配置 BTCPAY_WEBHOOK_SECRET")
        expected = "sha256=" + hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature or ""):
            raise PaymentError("签名校验失败")
        data = json.loads(raw_body.decode())
        order = self.store.get(str((data.get("metadata") or {}).get("order_id", ""))) or \
            self.store.find_by_provider_id(data.get("invoiceId"))
        if order is None:
            raise PaymentError("订单不存在")
        if data.get("type") in ("InvoiceSettled", "InvoicePaymentSettled"):
            self.mark_paid(order)
        elif data.get("type") in ("InvoiceExpired", "InvoiceInvalid"):
            self.store.update(order, status="expired")
        elif data.get("type") == "InvoiceProcessing":
            self.store.update(order, status="confirming")
        return order.public()
