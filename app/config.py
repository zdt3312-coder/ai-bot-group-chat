import json
import os
from dataclasses import dataclass, field


@dataclass
class Config:
    host: str = "0.0.0.0"
    port: int = 8000
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    demo_mode: str = "auto"  # auto | true | false
    bot_delay_seconds: float = 2.0
    max_turns: int = 30
    history_limit: int = 40
    # --- crypto payments (off by default; see app/payments.py) ---
    payment_enabled: bool = False
    payment_provider: str = "nowpayments"  # mock | manual | nowpayments | btcpay
    payment_secret: str = ""
    payment_currencies: list = field(
        default_factory=lambda: ["usdttrc20", "usdterc20", "btc", "eth", "sol", "usdc"])
    plan_prices: dict = field(default_factory=dict)  # e.g. {"month": 4.99}
    free_turns: int = 30
    free_max_bots: int = 8
    ads_enabled: bool = False       # free tier may show ads; paid never does
    ad_text: str = ""
    ad_link: str = ""
    ad_image_url: str = ""
    public_base_url: str = ""
    data_dir: str = "data"
    admin_token: str = ""
    payment_wallet_address: str = ""       # manual mode: your receiving address
    payment_wallet_currency: str = "USDT (TRC20)"
    nowpayments_api_key: str = ""
    nowpayments_ipn_secret: str = ""
    btcpay_url: str = ""
    btcpay_store_id: str = ""
    btcpay_api_key: str = ""
    btcpay_webhook_secret: str = ""

    @property
    def use_demo(self) -> bool:
        if self.demo_mode in ("true", "1", "yes", "on"):
            return True
        if self.demo_mode in ("false", "0", "no", "off"):
            return False
        return not self.llm_api_key

    @classmethod
    def from_env(cls) -> "Config":
        def _float(name, default):
            try:
                return float(os.getenv(name, default))
            except ValueError:
                return float(default)

        def _json_dict(name):
            try:
                value = json.loads(os.getenv(name) or "{}")
                return value if isinstance(value, dict) else {}
            except ValueError:
                return {}

        def _int(name, default):
            try:
                return int(os.getenv(name, default))
            except ValueError:
                return int(default)

        return cls(
            host=os.getenv("HOST", "0.0.0.0"),
            port=_int("PORT", 8000),
            llm_api_key=os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY", ""),
            llm_base_url=(os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/"),
            llm_model=os.getenv("LLM_MODEL") or "gpt-4o-mini",
            demo_mode=(os.getenv("DEMO_MODE") or "auto").lower(),
            bot_delay_seconds=max(0.0, _float("BOT_DELAY_SECONDS", 2.0)),
            max_turns=max(1, _int("MAX_TURNS", 30)),
            history_limit=max(5, _int("HISTORY_LIMIT", 40)),
            payment_enabled=(os.getenv("PAYMENT_ENABLED") or "").lower() in ("1", "true", "yes", "on"),
            payment_provider=(os.getenv("PAYMENT_PROVIDER") or "nowpayments").lower(),
            payment_secret=os.getenv("PAYMENT_SECRET", ""),
            payment_currencies=[c.strip().lower() for c in
                                (os.getenv("PAYMENT_CURRENCIES") or
                                 "usdttrc20,usdterc20,btc,eth,sol,usdc").split(",") if c.strip()],
            plan_prices=_json_dict("PLAN_PRICES"),
            free_turns=max(0, _int("FREE_TURNS", 30)),
            free_max_bots=max(1, _int("FREE_MAX_BOTS", 8)),
            ads_enabled=(os.getenv("ADS_ENABLED") or "").lower() in ("1", "true", "yes", "on"),
            ad_text=os.getenv("AD_TEXT", ""),
            ad_link=os.getenv("AD_LINK", ""),
            ad_image_url=os.getenv("AD_IMAGE_URL", ""),
            public_base_url=(os.getenv("PUBLIC_BASE_URL") or "").rstrip("/"),
            data_dir=os.getenv("DATA_DIR", "data"),
            admin_token=os.getenv("ADMIN_TOKEN", ""),
            payment_wallet_address=os.getenv("PAYMENT_WALLET_ADDRESS", ""),
            payment_wallet_currency=os.getenv("PAYMENT_WALLET_CURRENCY", "USDT (TRC20)"),
            nowpayments_api_key=os.getenv("NOWPAYMENTS_API_KEY", ""),
            nowpayments_ipn_secret=os.getenv("NOWPAYMENTS_IPN_SECRET", ""),
            btcpay_url=os.getenv("BTCPAY_URL", ""),
            btcpay_store_id=os.getenv("BTCPAY_STORE_ID", ""),
            btcpay_api_key=os.getenv("BTCPAY_API_KEY", ""),
            btcpay_webhook_secret=os.getenv("BTCPAY_WEBHOOK_SECRET", ""),
        )
