from django.core.management.base import BaseCommand
from shop.models import Product


class Command(BaseCommand):
    help = "Create fictional products without overwriting existing inventory."

    def handle(self, *args, **options):
        rows = [
            ("ST-101", "Desk organizer", "Workspace", "A modular tray for small essentials.", 4900, 15),
            ("ST-102", "Notebook set", "Workspace", "Two notebooks with stitched bindings.", 3900, 12),
            ("HM-201", "Woven storage basket", "Home", "A practical basket for everyday storage.", 7900, 8),
            ("HM-202", "Linen cushion cover", "Home", "A simple, textured cushion cover.", 5900, 3),
            ("AC-301", "Travel pouch", "Accessories", "Compact zip pouch for small items.", 4500, 20),
            ("AC-302", "Reusable tote", "Accessories", "A lightweight everyday carry bag.", 2900, 0),
        ]
        created = 0
        for sku, name, category, description, price, stock in rows:
            _, added = Product.objects.get_or_create(sku=sku, defaults={
                "name": name, "category": category, "description": description,
                "price_cents": price, "stock": stock, "active": True
            })
            created += int(added)
        self.stdout.write(self.style.SUCCESS(f"Created {created} synthetic products. Existing records unchanged."))
