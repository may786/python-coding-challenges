import uuid
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


def money(cents):
    return f"AED {cents // 100:,}.{cents % 100:02d}"


class Product(models.Model):
    sku = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=80, db_index=True)
    description = models.TextField(blank=True)
    price_cents = models.PositiveIntegerField(validators=[MaxValueValidator(99999999)])
    stock = models.PositiveIntegerField(default=0, validators=[MaxValueValidator(999999)])
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name

    @property
    def price(self):
        return money(self.price_cents)


class Order(models.Model):
    class Status(models.TextChoices):
        PLACED = "placed", "Placed"
        PROCESSING = "processing", "Processing"
        SHIPPED = "shipped", "Shipped"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentMethod(models.TextChoices):
        DEMO = "demo", "Demo (no payment)"
        STRIPE = "stripe", "Stripe test mode"

    class PaymentStatus(models.TextChoices):
        DEMO = "demo", "No payment collected"
        PENDING = "pending", "Awaiting payment"
        PAID = "paid", "Test payment confirmed"
        EXPIRED = "expired", "Payment session expired"

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="commerce_orders")
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    request_key = models.UUIDField(editable=False)
    total_cents = models.PositiveBigIntegerField(default=0)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PLACED)
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices, default=PaymentMethod.DEMO)
    payment_status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.DEMO)
    stripe_session_id = models.CharField(max_length=255, null=True, blank=True, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["customer", "request_key"], name="unique_customer_checkout_key"),
        ]

    @property
    def total(self):
        return money(self.total_cents)


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    sku = models.CharField(max_length=40)
    name = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(100)])
    unit_cents = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["order", "product"], name="unique_order_product"),
            models.CheckConstraint(condition=Q(quantity__gte=1, quantity__lte=100), name="valid_order_quantity"),
        ]

    @property
    def subtotal(self):
        return money(self.quantity * self.unit_cents)
