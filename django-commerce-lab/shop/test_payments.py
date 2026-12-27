import hashlib
import hmac
import json
import time
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Order, Product
from .payments import checkout_url, enabled
from .services import CommerceError, create_order, transition_order


@override_settings(STRIPE_SECRET_KEY="sk_test_fake_local", STRIPE_WEBHOOK_SECRET="whsec_fake_local",
                   STRIPE_PUBLIC_ORIGIN="http://127.0.0.1:8000")
class StripeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("payer", password="synthetic")
        cls.other = get_user_model().objects.create_user("other", password="synthetic")
        cls.product = Product.objects.create(sku="X", name="Test item", price_cents=1500, stock=10, category="Demo")

    def new_order(self):
        return create_order(self.user, uuid4(), {str(self.product.pk): 2}, Order.PaymentMethod.STRIPE)

    def session(self, order, **overrides):
        return {"id": "cs_test_example", "livemode": False, "mode": "payment", "currency": "aed",
                "amount_total": order.total_cents, "client_reference_id": str(order.public_id),
                "metadata": {"portfolio_app": "northline-django"}, "status": "open",
                "payment_status": "unpaid", "url": "https://checkout.stripe.com/c/pay/cs_test_example",
                **overrides}

    def send(self, order, event_type="checkout.session.completed", session=None, live=False, bad_signature=False):
        event = {"id": "evt_test_demo", "object": "event", "type": event_type, "livemode": live,
                 "data": {"object": session or self.session(order, status="complete", payment_status="paid")}}
        raw = json.dumps(event).encode()
        ts = int(time.time())
        sig = hmac.new(b"whsec_fake_local", str(ts).encode() + b"." + raw, hashlib.sha256).hexdigest()
        if bad_signature: sig = "0" * 64
        return self.client.post(reverse("shop:payment_webhook"), raw, content_type="application/json",
                                HTTP_STRIPE_SIGNATURE=f"t={ts},v1={sig}")

    def test_test_only_config_and_disabled_live_key(self):
        self.assertTrue(enabled())
        with override_settings(STRIPE_SECRET_KEY="sk_live_fake"):
            self.assertFalse(enabled())

    def test_hosted_checkout_uses_server_total_and_stable_session(self):
        order = self.new_order()
        with patch("shop.payments.stripe.checkout.Session.create", return_value=self.session(order)) as create:
            url = checkout_url(order)
            self.assertTrue(url.startswith("https://checkout.stripe.com/"))
            args = create.call_args.kwargs
            self.assertEqual(args["line_items"][0]["price_data"]["unit_amount"], 3000)
            self.assertEqual(args["idempotency_key"], f"northline-django:{order.public_id}")
        order.refresh_from_db()
        self.assertEqual(order.stripe_session_id, "cs_test_example")
        self.assertEqual(order.payment_status, "pending")
        with patch("shop.payments.stripe.checkout.Session.retrieve", return_value=self.session(order)) as retrieve:
            self.assertEqual(checkout_url(order), url)
            retrieve.assert_called_once()

    def test_owned_order_only_and_no_payment_on_return(self):
        order = self.new_order()
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse("shop:payment_start", args=[order.public_id])).status_code, 404)
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("shop:order", args=[order.public_id])), "Awaiting payment")
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "pending")

    def test_signed_payment_event_and_replay(self):
        order = self.new_order()
        self.assertEqual(self.send(order).json()["outcome"], "paid")
        self.assertEqual(self.send(order).json()["outcome"], "duplicate")
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "paid")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 8)
        transition_order(order.pk, Order.Status.PROCESSING)
        with self.assertRaises(CommerceError):
            transition_order(order.pk, Order.Status.CANCELLED)

    def test_bad_signature_wrong_amount_wrong_mode_do_not_confirm(self):
        order = self.new_order()
        self.assertEqual(self.send(order, bad_signature=True).status_code, 400)
        self.assertEqual(self.send(order, session=self.session(order, amount_total=1, payment_status="paid")).status_code, 409)
        self.assertEqual(self.send(order, live=True).status_code, 409)
        self.assertEqual(self.send(order, session=self.session(order, payment_status="unpaid")).json()["outcome"], "ignored")
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "pending")

    def test_pending_order_cannot_be_fulfilled_or_manually_cancelled(self):
        order = self.new_order()
        for state in (Order.Status.PROCESSING, Order.Status.CANCELLED):
            with self.assertRaises(CommerceError):
                transition_order(order.pk, state)

    def test_expiry_releases_stock_once_and_blocks_late_payment(self):
        order = self.new_order()
        session = self.session(order, status="expired", payment_status="unpaid")
        self.assertEqual(self.send(order, "checkout.session.expired", session).json()["outcome"], "expired")
        self.assertEqual(self.send(order, "checkout.session.expired", session).json()["outcome"], "duplicate")
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual((order.payment_status, order.status, self.product.stock), ("expired", "cancelled", 10))
        self.assertEqual(self.send(order).status_code, 409)

    def test_paid_order_ignores_late_expiry(self):
        order = self.new_order()
        self.send(order)
        self.assertEqual(self.send(order, "checkout.session.expired", self.session(order, status="expired")).json()["outcome"], "duplicate")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 8)
