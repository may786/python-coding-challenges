from uuid import UUID
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import F, Sum
from .models import Order, OrderLine, Product


class CommerceError(ValueError):
    pass


ALLOWED_TRANSITIONS = {
    Order.Status.PLACED: {Order.Status.PROCESSING, Order.Status.CANCELLED},
    Order.Status.PROCESSING: {Order.Status.SHIPPED, Order.Status.CANCELLED},
    Order.Status.SHIPPED: set(),
    Order.Status.CANCELLED: set(),
}


def normalized_cart(cart):
    if not isinstance(cart, dict) or not 1 <= len(cart) <= 50:
        raise CommerceError("Add between 1 and 50 distinct products.")
    result = {}
    for key, quantity in cart.items():
        if not isinstance(key, str) or not key.isascii() or not key.isdecimal() or len(key) > 12:
            raise CommerceError("Invalid cart item.")
        product_id = int(key)
        if str(product_id) != key or product_id < 1 or type(quantity) is not int or not 1 <= quantity <= 100:
            raise CommerceError("Invalid cart quantity.")
        result[product_id] = quantity
    return result


def parse_key(raw):
    try:
        return UUID(str(raw))
    except (ValueError, TypeError, AttributeError):
        raise CommerceError("Checkout key is invalid. Refresh the cart.") from None


def create_order(user, request_key, cart, payment_method=Order.PaymentMethod.DEMO):
    """Create once per user/key. Stock and line prices are resolved server-side."""
    if not user.is_authenticated:
        raise CommerceError("Sign in before checkout.")
    if payment_method not in Order.PaymentMethod.values:
        raise CommerceError("Invalid payment method.")
    key = parse_key(request_key)
    try:
        with transaction.atomic():
            existing = Order.objects.filter(customer=user, request_key=key).first()
            if existing is not None:
                if existing.payment_method != payment_method:
                    raise CommerceError("Checkout key already used for another payment method.")
                return existing
            quantities = normalized_cart(cart)
            products = {p.id: p for p in Product.objects.select_for_update().filter(
                id__in=quantities, active=True).order_by("id")}
            if len(products) != len(quantities):
                raise CommerceError("One or more products are unavailable.")
            # Create the unique order before updating stock, in the same transaction.
            total = sum(products[pid].price_cents * quantity for pid, quantity in quantities.items())
            if payment_method == Order.PaymentMethod.STRIPE and total <= 0:
                raise CommerceError("Stripe test checkout requires a positive total.")
            order = Order.objects.create(customer=user, request_key=key, total_cents=total,
                payment_method=payment_method, payment_status=(
                    Order.PaymentStatus.PENDING if payment_method == Order.PaymentMethod.STRIPE else Order.PaymentStatus.DEMO))
            for pid in sorted(quantities):
                p, quantity = products[pid], quantities[pid]
                changed = Product.objects.filter(pk=pid, active=True, stock__gte=quantity).update(stock=F("stock") - quantity)
                if changed != 1:
                    raise CommerceError(f"Not enough stock for {p.name}.")
                OrderLine.objects.create(order=order, product=p, sku=p.sku, name=p.name,
                                         quantity=quantity, unit_cents=p.price_cents)
            return order
    except IntegrityError:
        existing = Order.objects.filter(customer=user, request_key=key).first()
        if existing is not None and existing.payment_method == payment_method:
            return existing
        raise
    except OperationalError as error:
        # SQLite can lock under concurrent writes. Do not silently retry mutations.
        raise CommerceError("Database is busy. Retry checkout with the same key.") from error


def transition_order(order_id, next_status):
    """Staff workflow; cancellation restores reserved stock exactly once."""
    try:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=order_id)
            previous = order.status
            if order.payment_method == Order.PaymentMethod.STRIPE:
                if order.payment_status != Order.PaymentStatus.PAID:
                    raise CommerceError("Await verified Stripe test payment before fulfillment.")
                if next_status == Order.Status.CANCELLED:
                    raise CommerceError("Paid Stripe orders need a refund workflow; cancellation is disabled.")
            if next_status not in ALLOWED_TRANSITIONS.get(previous, set()):
                raise CommerceError("Invalid order status transition.")
            changed = Order.objects.filter(pk=order_id, status=previous).update(status=next_status)
            if changed != 1:
                raise CommerceError("Order changed. Reload before trying again.")
            if next_status == Order.Status.CANCELLED:
                for line in order.lines.order_by("product_id"):
                    Product.objects.filter(pk=line.product_id).update(stock=F("stock") + line.quantity)
            order.status = next_status
            return order
    except OperationalError as error:
        raise CommerceError("Database is busy. Reload and try again.") from error


def stock_summary():
    return {
        "active_products": Product.objects.filter(active=True).count(),
        "low_stock": Product.objects.filter(active=True, stock__lte=5).order_by("stock", "name"),
        "placed": Order.objects.filter(status=Order.Status.PLACED).count(),
        "processing": Order.objects.filter(status=Order.Status.PROCESSING).count(),
        "shipped": Order.objects.filter(status=Order.Status.SHIPPED).count(),
        "noncancelled_cents": Order.objects.exclude(status=Order.Status.CANCELLED).aggregate(
            total=Sum("total_cents"))["total"] or 0,
    }
