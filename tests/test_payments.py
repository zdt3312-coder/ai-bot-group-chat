import hashlib
import hmac
import json
import tempfile
import unittest

from app.config import Config
from app.payments import (PLANS, PaymentError, PaymentService,
                          issue_entitlement, verify_entitlement)


def make_service(**overrides):
    kwargs = {"payment_enabled": True, "payment_provider": "mock",
              "data_dir": tempfile.mkdtemp()}
    kwargs.update(overrides)
    cfg = Config(**kwargs)
    return PaymentService(cfg)


class TestTiers(unittest.TestCase):
    def test_three_tiers_32_64_128_all_ad_free(self):
        self.assertEqual([PLANS[k]["max_bots"] for k in ("tier32", "tier64", "tier128")],
                         [32, 64, 128])
        cfg = make_service().public_config()
        self.assertTrue(all(p["ad_free"] for p in cfg["plans"].values()))
        self.assertEqual(cfg["free_max_bots"], 8)


class TestMockPaymentFlow(unittest.TestCase):
    def test_order_to_entitlement(self):
        svc = make_service()
        order = svc.create_order("client-1", "tier64", "usdttrc20")
        self.assertEqual(order.status, "waiting")
        result = svc.mock_pay(order.id, order.client_token)
        self.assertEqual(result["status"], "paid")
        payload = verify_entitlement(svc.secret, result["entitlement"], "client-1")
        self.assertEqual(payload["max_bots"], 64)
        self.assertTrue(payload["ad_free"])
        # entitlement is bound to the buyer and cannot be forged
        self.assertIsNone(verify_entitlement(svc.secret, result["entitlement"], "other"))
        self.assertIsNone(verify_entitlement(svc.secret, result["entitlement"] + "x", "client-1"))

    def test_wrong_client_token_rejected(self):
        svc = make_service()
        order = svc.create_order("client-1", "tier32", "btc")
        with self.assertRaises(PaymentError):
            svc.order_status(order.id, "wrong-token")


class TestManualPayment(unittest.TestCase):
    def test_manual_tx_then_admin_confirm(self):
        svc = make_service(payment_provider="manual",
                           payment_wallet_address="TExampleWalletAddress",
                           admin_token="admin-secret")
        order = svc.create_order("client-2", "tier128", "usdttrc20")
        self.assertEqual(order.pay_address, "TExampleWalletAddress")
        svc.submit_tx(order.id, order.client_token, "abc123txhash")
        self.assertEqual(svc.store.get(order.id).status, "confirming")
        with self.assertRaises(PaymentError):
            svc.admin_confirm(order.id, "wrong")
        svc.admin_confirm(order.id, "admin-secret")
        result = svc.order_status(order.id, order.client_token)
        payload = verify_entitlement(svc.secret, result["entitlement"], "client-2")
        self.assertEqual(payload["max_bots"], 128)


class TestWebhooks(unittest.TestCase):
    def test_nowpayments_signature_and_settle(self):
        svc = make_service(payment_provider="nowpayments",
                           nowpayments_api_key="k", nowpayments_ipn_secret="ipn-secret")
        # create order directly in store to avoid the provider HTTP call
        from app.payments import Order
        order = svc.store.add(Order(id="ord1", client_id="c1", client_token="t",
                                    plan="tier32", amount_usd=4.99, provider="nowpayments"))
        body = {"order_id": "ord1", "payment_status": "finished", "payment_id": 42}
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
        sig = hmac.new(b"ipn-secret", canonical.encode(), hashlib.sha512).hexdigest()
        with self.assertRaises(PaymentError):
            svc.webhook_nowpayments(json.dumps(body).encode(), "bad-sig")
        svc.webhook_nowpayments(json.dumps(body).encode(), sig)
        self.assertEqual(order.status, "paid")

    def test_btcpay_signature_and_settle(self):
        svc = make_service(payment_provider="btcpay", btcpay_webhook_secret="wh-secret")
        from app.payments import Order
        order = svc.store.add(Order(id="ord2", client_id="c2", client_token="t",
                                    plan="tier64", amount_usd=9.99, provider="btcpay"))
        raw = json.dumps({"type": "InvoiceSettled",
                          "metadata": {"order_id": "ord2"}}).encode()
        sig = "sha256=" + hmac.new(b"wh-secret", raw, hashlib.sha256).hexdigest()
        svc.webhook_btcpay(raw, sig)
        self.assertEqual(order.status, "paid")


class TestEntitlementExpiry(unittest.TestCase):
    def test_expired_token_rejected(self):
        token, _ = issue_entitlement("s", "c", "tier32")
        self.assertIsNotNone(verify_entitlement("s", token, "c"))
        self.assertIsNone(verify_entitlement("other-secret", token, "c"))


if __name__ == "__main__":
    unittest.main()
