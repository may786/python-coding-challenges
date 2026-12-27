from uuid import uuid4
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from shop.models import Product
from shop.services import create_order
from .models import Ticket


class SupportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.customer = User.objects.create_user("customer", password="example-password")
        cls.other = User.objects.create_user("other", password="example-password")
        cls.staff = User.objects.create_user("agent", password="example-password", is_staff=True)
        p = Product.objects.create(sku="A", name="Demo", category="Test", price_cents=100, stock=4)
        cls.order = create_order(cls.customer, uuid4(), {str(p.pk): 1})

    def test_customer_creates_and_reads_ticket(self):
        self.client.force_login(self.customer)
        response = self.client.post(reverse("support:create"), {
            "order": self.order.pk, "subject": "Order question", "message": "When is shipping?"
        })
        ticket = Ticket.objects.get()
        self.assertEqual(ticket.customer, self.customer)
        self.assertRedirects(response, reverse("support:detail", args=[ticket.pk]))
        self.assertContains(self.client.get(response.url), "When is shipping?")

    def test_customer_cannot_attach_another_users_order(self):
        self.client.force_login(self.other)
        response = self.client.post(reverse("support:create"), {
            "order": self.order.pk, "subject": "Invalid", "message": "Not my order"
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Ticket.objects.exists())

    def test_ticket_detail_is_customer_scoped(self):
        ticket = Ticket.objects.create(customer=self.customer, subject="Private", message="Synthetic")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("support:detail", args=[ticket.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("support:list")), "Private")

    def test_staff_resolves_once_customer_cannot_change_status(self):
        ticket = Ticket.objects.create(customer=self.customer, subject="Question", message="Synthetic")
        url = reverse("support:resolve", args=[ticket.pk])
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(url, {"response": "Unauthorized"}).status_code, 302)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, "open")
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("support:staff")), "Question")
        self.client.post(url, {"response": "Resolved response"})
        self.client.post(url, {"response": "Second response"})
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, "resolved")
        self.assertEqual(ticket.response, "Resolved response")
        self.client.force_login(self.customer)
        self.assertContains(self.client.get(reverse("support:detail", args=[ticket.pk])), "Resolved response")

    def test_anonymous_user_must_sign_in(self):
        response = self.client.get(reverse("support:create"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)
