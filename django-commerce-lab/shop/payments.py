"""Stripe hosted Checkout in test mode, with independently verified webhook state."""
from datetime import timedelta
from urllib.parse import urlsplit
from uuid import UUID

import stripe
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import Order, Product
from .services import CommerceError


APP = "northline-django"
PAID_EVENTS = {"checkout.session.completed", "checkout.session.async_payment_succeeded"}
EVENTS = PAID_EVENTS | {"checkout.session.expired"}


def payment_config():
    key, secret = settings.STRIPE_SECRET_KEY, settings.STRIPE_WEBHOOK_SECRET
    origin = settings.STRIPE_PUBLIC_ORIGIN.rstrip("/")
    try:
        parsed = urlsplit(origin)
        valid_origin = (
            (parsed.scheme == "https" or (parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}))
            and bool(parsed.hostname) and not parsed.username and not parsed.password
            and not parsed.path and not parsed.query and not parsed.fragment
        )
    except ValueError:
        valid_origin = False
    if not key.startswith("sk_test_") or not secret.startswith("whsec_") or not valid_origin:
        raise CommerceError("Stripe test checkout is not configured.")
    return key, secret, origin


def enabled():
    try:
        payment_config()
        return True
    except CommerceError:
        return False


def validate_session(session, order):
    if (session.get("livemode") is not False or session.get("mode") != "payment"
        or session.get("currency") != "aed" or session.get("amount_total") != order.total_cents
        or session.get("client_reference_id") != str(order.public_id)
        or (session.get("metadata") or {}).get("portfolio_app") != APP
        or not isinstance(session.get("id"), str) or not session["id"].startswith("cs_test_")):
        raise CommerceError("Session does not match the pending order.")
    if order.stripe_session_id and order.stripe_session_id != session["id"]:
        raise CommerceError("Session identifier mismatch.")


def checkout_url(order):
    key, _, origin = payment_config()
    if order.payment_method != Order.PaymentMethod.STRIPE or order.payment_status != Order.PaymentStatus.PENDING:
        raise CommerceError("This order is not awaiting payment.")
    if order.status != Order.Status.PLACED:
        raise CommerceError("This order cannot be paid.")
    if order.stripe_session_id:
        session = stripe.checkout.Session.retrieve(order.stripe_session_id, api_key=key)
    else:
        # Stripe idempotency retention is limited. Do not create again after an ambiguous old attempt.
        if timezone.now() - order.created_at >= timedelta(hours=23):
            raise CommerceError("Payment reservation needs staff reconciliation.")
        receipt = f"{origin}/orders/{order.public_id}/"
        session = stripe.checkout.Session.create(
            api_key=key, idempotency_key=f"{APP}:{order.public_id}",
            mode="payment", payment_method_types=["card"],
            client_reference_id=str(order.public_id),
            metadata={"portfolio_app": APP},
            line_items=[{"price_data": {"currency": "aed", "product_data": {"name": "Northline demo order"},
                                       "unit_amount": order.total_cents}, "quantity": 1}],
            success_url=receipt, cancel_url=receipt,
        )
    validate_session(session, order)
    updated = Order.objects.filter(pk=order.pk, payment_status=Order.PaymentStatus.PENDING,
        stripe_session_id__isnull=True).update(stripe_session_id=session["id"])
    order.refresh_from_db()
    if order.stripe_session_id != session["id"] or order.payment_status != Order.PaymentStatus.PENDING:
        raise CommerceError("Order changed. Reload to check payment status.")
    url = session.get("url")
    try:
        redirect = urlsplit(url or "")
    except ValueError:
        raise CommerceError("Hosted Checkout URL unavailable.") from None
    if session.get("status") != "open" or redirect.scheme != "https" or redirect.netloc != "checkout.stripe.com":
        raise CommerceError("Session is not open. Wait for the verified payment status or contact staff.")
    return url


def apply_event(event):
    if event.get("livemode") is not False:
        raise CommerceError("Only test-mode events are accepted.")
    event_type = event.get("type")
    if event_type not in EVENTS:
        return "ignored"
    session = (event.get("data") or {}).get("object") or {}
    if (session.get("metadata") or {}).get("portfolio_app") != APP:
        return "ignored"
    try:
        public_id = UUID(str(session.get("client_reference_id")))
    except (ValueError, TypeError):
        raise CommerceError("Invalid order reference.") from None
    with transaction.atomic():
        order = Order.objects.select_for_update().filter(public_id=public_id, payment_method=Order.PaymentMethod.STRIPE).first()
        if not order:
            raise CommerceError("Referenced order not found.")
        validate_session(session, order)
        if event_type in PAID_EVENTS:
            if session.get("payment_status") != "paid":
                return "ignored"
            if order.payment_status == Order.PaymentStatus.PAID:
                return "duplicate"
            if order.payment_status != Order.PaymentStatus.PENDING or order.status != Order.Status.PLACED:
                raise CommerceError("Paid event conflicts with local state; manual reconciliation required.")
            changed = Order.objects.filter(pk=order.pk, payment_status=Order.PaymentStatus.PENDING,
                                            status=Order.Status.PLACED).update(
                payment_status=Order.PaymentStatus.PAID, stripe_session_id=session["id"])
            if changed != 1:
                raise CommerceError("Concurrent payment change; retry event.")
            return "paid"
        if order.payment_status in {Order.PaymentStatus.PAID, Order.PaymentStatus.EXPIRED}:
            return "duplicate"
        if session.get("status") != "expired" or session.get("payment_status") != "unpaid":
            raise CommerceError("Unexpected expired session state.")
        changed = Order.objects.filter(pk=order.pk, status=Order.Status.PLACED,
            payment_status=Order.PaymentStatus.PENDING).update(
                payment_status=Order.PaymentStatus.EXPIRED, status=Order.Status.CANCELLED,
                stripe_session_id=session["id"])
        if changed != 1:
            raise CommerceError("Concurrent payment change; retry event.")
        for line in order.lines.order_by("product_id"):
            Product.objects.filter(pk=line.product_id).update(stock=F("stock") + line.quantity)
        return "expired"


def signed_event(raw, signature):
    _, secret, _ = payment_config()
    return stripe.Webhook.construct_event(raw, signature, secret, tolerance=300)
