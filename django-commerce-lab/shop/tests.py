from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from .models import Order, Product
from .services import CommerceError, create_order, stock_summary, transition_order


class CommerceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.customer = User.objects.create_user("customer", password="example-password")
        cls.other = User.objects.create_user("other", password="example-password")
        cls.staff = User.objects.create_user("staff", password="example-password", is_staff=True)
        cls.p = Product.objects.create(sku="A1", name="Organizer", category="Home", price_cents=1590, stock=5)
        cls.q = Product.objects.create(sku="B1", name="Planner", category="Office", price_cents=890, stock=1)
        cls.hidden = Product.objects.create(sku="H1", name="Hidden", category="Home", price_cents=1, stock=10, active=False)

    def test_catalog_and_json_api_filter_active_products(self):
        response = self.client.get(reverse("shop:catalog"), {"q": "organizer"})
        self.assertContains(response, "Organizer")
        self.assertNotContains(response, "Planner")
        self.assertNotContains(response, "Hidden")
        data = self.client.get(reverse("shop:catalog_api"), {"category": "Home"}).json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["products"][0]["sku"], "A1")

    def test_cart_quantity_and_server_price(self):
        self.client.post(reverse("shop:add", args=[self.p.pk]), {"quantity": 2, "price_cents": 1})
        self.assertEqual(self.client.session["cart"], {str(self.p.pk): 2})
        self.assertContains(self.client.get(reverse("shop:cart")), "AED 31.80")
        self.client.post(reverse("shop:add", args=[self.p.pk]), {"quantity": 100})
        self.assertEqual(self.client.session["cart"], {str(self.p.pk): 2})
        self.client.post(reverse("shop:update", args=[self.p.pk]), {"quantity": 0})
        self.assertEqual(self.client.session["cart"], {})

    def test_mutations_require_csrf_and_post(self):
        client = Client(enforce_csrf_checks=True)
        url = reverse("shop:add", args=[self.p.pk])
        self.assertEqual(client.get(url).status_code, 405)
        self.assertEqual(client.post(url, {"quantity": 1}).status_code, 403)

    def test_checkout_requires_login(self):
        response = self.client.post(reverse("shop:checkout"), {"key": uuid4()})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_checkout_debits_stock_and_repeated_key_returns_existing_order(self):
        self.client.force_login(self.customer)
        self.client.post(reverse("shop:add", args=[self.p.pk]), {"quantity": 2})
        key = self.client.session["checkout_key"]
        response = self.client.post(reverse("shop:checkout"), {"key": key, "total_cents": 1})
        order = Order.objects.get(customer=self.customer)
        self.assertRedirects(response, reverse("shop:order", args=[order.public_id]))
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 3)
        self.assertEqual(order.total_cents, 3180)
        self.assertEqual(self.client.session["cart"], {})
        self.assertRedirects(self.client.post(reverse("shop:checkout"), {"key": key}), response.url)
        self.assertEqual(Order.objects.count(), 1)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 3)

    def test_stale_checkout_key_rejected(self):
        self.client.force_login(self.customer)
        self.client.post(reverse("shop:add", args=[self.p.pk]), {"quantity": 1})
        old = self.client.session["checkout_key"]
        self.client.post(reverse("shop:update", args=[self.p.pk]), {"quantity": 2})
        self.client.post(reverse("shop:checkout"), {"key": old})
        self.assertFalse(Order.objects.exists())

    def test_partial_stock_failure_rolls_back_all_updates(self):
        with self.assertRaises(CommerceError):
            create_order(self.customer, uuid4(), {str(self.p.pk): 2, str(self.q.pk): 2})
        self.p.refresh_from_db()
        self.q.refresh_from_db()
        self.assertEqual((self.p.stock, self.q.stock), (5, 1))
        self.assertFalse(Order.objects.exists())

    def test_invalid_quantities_and_inactive_products_rejected(self):
        for cart in [{str(self.p.pk): True}, {str(self.p.pk): 0}, {"01": 1}, {str(self.hidden.pk): 1}]:
            with self.subTest(cart=cart), self.assertRaises(CommerceError):
                create_order(self.customer, uuid4(), cart)

    def test_order_receipt_preserves_historical_price_and_name(self):
        order = create_order(self.customer, uuid4(), {str(self.p.pk): 2})
        Product.objects.filter(pk=self.p.pk).update(price_cents=1, name="Changed")
        line = order.lines.get()
        self.assertEqual((line.name, line.unit_cents, order.total_cents), ("Organizer", 1590, 3180))

    def test_order_owner_only(self):
        order = create_order(self.customer, uuid4(), {str(self.p.pk): 1})
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("shop:order", args=[order.public_id])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("shop:orders")), str(order.public_id))

    def test_fulfillment_staff_permissions(self):
        order = create_order(self.customer, uuid4(), {str(self.p.pk): 1})
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse("shop:staff")).status_code, 302)
        self.client.post(reverse("shop:status", args=[order.pk]), {"status": "cancelled"})
        order.refresh_from_db()
        self.assertEqual(order.status, "placed")
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("shop:staff")), "Fulfillment overview")
        self.client.post(reverse("shop:status", args=[order.pk]), {"status": "processing"})
        order.refresh_from_db()
        self.assertEqual(order.status, "processing")

    def test_cancellation_restores_stock_once_and_excludes_order_value(self):
        order = create_order(self.customer, uuid4(), {str(self.p.pk): 2})
        self.assertEqual(stock_summary()["noncancelled_cents"], 3180)
        transition_order(order.pk, Order.Status.CANCELLED)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 5)
        self.assertEqual(stock_summary()["noncancelled_cents"], 0)
        with self.assertRaises(CommerceError):
            transition_order(order.pk, Order.Status.CANCELLED)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 5)

    def test_shipped_order_cannot_be_cancelled(self):
        order = create_order(self.customer, uuid4(), {str(self.p.pk): 1})
        transition_order(order.pk, Order.Status.PROCESSING)
        transition_order(order.pk, Order.Status.SHIPPED)
        with self.assertRaises(CommerceError):
            transition_order(order.pk, Order.Status.CANCELLED)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 4)

    def test_seed_does_not_reset_inventory(self):
        call_command("seed_demo", verbosity=0)
        Product.objects.filter(sku="ST-101").update(stock=1)
        call_command("seed_demo", verbosity=0)
        self.assertEqual(Product.objects.get(sku="ST-101").stock, 1)

    def test_inventory_report_is_read_only_and_excludes_inactive_products(self):
        import json
        from io import StringIO
        from django.core.management.base import CommandError
        out = StringIO()
        call_command("inventory_report", threshold=2, stdout=out)
        report = json.loads(out.getvalue())
        self.assertEqual(report["product_count"], 2)
        self.assertEqual(report["total_units"], 6)
        self.assertEqual(report["list_value_cents"], 5 * 1590 + 890)
        self.assertEqual(report["low_stock_examples"], [{"sku": "B1", "name": "Planner", "stock": 1}])
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 5)
        with self.assertRaises(CommandError):
            call_command("inventory_report", threshold=-1, stdout=out)
