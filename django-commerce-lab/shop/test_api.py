from uuid import uuid4
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from .models import Order, Product

BASE = "/api/v1/"


class CommerceApiTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.user = users.objects.create_user(username="buyer", password="example-test-password")
        self.other = users.objects.create_user(username="other", password="another-test-password")
        self.staff = users.objects.create_user(username="staff", password="admin-test-password", is_staff=True)
        self.p = Product.objects.create(sku="A1", name="Desk", description="Demo desk", category="Office",
                                        price_cents=25000, stock=4)
        Product.objects.create(sku="H1", name="Hidden", category="Office", price_cents=20, stock=5, active=False)
        self.client.force_login(self.user)

    def checkout(self, key=None, items=None):
        return self.client.post(BASE+"orders/", {"items": items if items is not None else {str(self.p.id): 2}},
                                content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(key or uuid4()))

    def test_public_products_and_pagination(self):
        self.client.logout()
        result = self.client.get(BASE+"products/?category=Office&page_size=1")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["pagination"]["total"], 1)
        self.assertEqual(result.json()["data"][0]["sku"], "A1")
        self.assertEqual(self.client.get(BASE+"products/?page_size=101").status_code, 400)
        self.assertEqual(self.client.get(BASE+"products/?page=2").status_code, 404)

    def test_order_requires_auth_and_method_is_json(self):
        self.client.logout()
        self.assertEqual(self.client.get(BASE+"orders/").status_code, 401)
        r = self.client.post(BASE+"products/", {}, content_type="application/json")
        self.assertEqual(r.status_code, 405)
        self.assertEqual(r.headers["Allow"], "GET")

    def test_checkout_server_price_and_idempotency(self):
        key = uuid4()
        r = self.checkout(key)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["data"]["total_cents"], 50000)
        self.assertIn("/api/v1/orders/", r.headers["Location"])
        self.assertEqual(self.checkout(key).status_code, 200)
        self.assertEqual(self.checkout(key, {str(self.p.id): 1}).status_code, 409)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 2)
        self.assertEqual(Order.objects.count(), 1)

    def test_invalid_json_cart_and_insufficient_stock(self):
        r = self.client.post(BASE+"orders/", "{", content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.checkout(items={str(self.p.id): True}).status_code, 422)
        self.assertEqual(self.checkout(items={str(self.p.id): 5}).status_code, 409)
        self.assertEqual(Order.objects.count(), 0)

    def test_owner_only_visibility(self):
        result = self.checkout().json()["data"]["id"]
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(BASE+"orders/").json()["pagination"]["total"], 0)
        self.assertEqual(self.client.get(BASE+f"orders/{result}/").status_code, 404)

    def test_staff_permissions_and_cancel_once(self):
        public_id = self.checkout().json()["data"]["id"]
        url = BASE+f"staff/orders/{public_id}/status/"
        self.assertEqual(self.client.patch(url, {"status": "cancelled"}, content_type="application/json").status_code, 403)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(BASE+"staff/orders/?status=placed").json()["pagination"]["total"], 1)
        self.assertEqual(self.client.patch(url, {"status": "cancelled"}, content_type="application/json").status_code, 200)
        self.assertEqual(self.client.patch(url, {"status": "cancelled"}, content_type="application/json").status_code, 409)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 4)

    def test_csrf_and_session_lifecycle(self):
        client = Client(enforce_csrf_checks=True)
        session = BASE+"session/"
        denied = client.post(session, {"username": "buyer", "password": "example-test-password"}, content_type="application/json")
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()["error"]["code"], "csrf_failed")
        token = client.get(session).json()["csrf_token"]
        signed = client.post(session, {"username": "buyer", "password": "example-test-password"},
                             content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(signed.status_code, 200)
        self.assertEqual(client.get(BASE+"orders/").status_code, 200)
        self.assertEqual(client.delete(session, HTTP_X_CSRFTOKEN=signed.json()["csrf_token"]).status_code, 200)
        self.assertEqual(client.get(BASE+"orders/").status_code, 401)

    def test_invalid_status_and_content_type(self):
        self.assertEqual(self.client.get(BASE+"orders/?status=unknown").status_code, 400)
        self.assertEqual(self.client.post(BASE+"orders/", {"items": "x"}).status_code, 415)

    def test_api_exposes_payment_state_without_creating_stripe_sessions(self):
        from .services import create_order
        key = uuid4()
        order = create_order(self.user, key, {str(self.p.pk): 1}, Order.PaymentMethod.STRIPE)
        r = self.client.get(BASE+f"orders/{order.public_id}/")
        self.assertEqual(r.json()["data"]["payment_method"], "stripe")
        self.assertEqual(r.json()["data"]["payment_status"], "pending")
        self.assertEqual(self.checkout(key, {str(self.p.pk): 1}).status_code, 409)
        self.assertEqual(self.checkout().json()["data"]["payment_status"], "demo")
