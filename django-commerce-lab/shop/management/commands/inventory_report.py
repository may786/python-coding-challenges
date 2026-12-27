import json
from django.core.management.base import BaseCommand, CommandError
from django.db.models import BigIntegerField, F, Sum
from shop.models import Product


class Command(BaseCommand):
    help = "Emit a read-only JSON inventory report for active fictional products."

    def add_arguments(self, parser):
        parser.add_argument("--threshold", type=int, default=5)
        parser.add_argument("--category", default="")

    def handle(self, *args, **options):
        threshold = options["threshold"]
        if not 0 <= threshold <= 999999:
            raise CommandError("Threshold must be between 0 and 999999.")
        category = options["category"].strip()
        if len(category) > 80:
            raise CommandError("Category length is limited to 80 characters.")
        qs = Product.objects.filter(active=True)
        if category:
            qs = qs.filter(category=category)
        aggregates = qs.aggregate(
            total_units=Sum("stock"),
            list_value_cents=Sum(F("stock") * F("price_cents"), output_field=BigIntegerField()),
        )
        low = qs.filter(stock__lte=threshold).order_by("stock", "sku")
        report = {
            "product_count": qs.count(),
            "total_units": aggregates["total_units"] or 0,
            "list_value_cents": aggregates["list_value_cents"] or 0,
            "low_stock_count": low.count(),
            "low_stock_examples": list(low.values("sku", "name", "stock")[:100]),
        }
        self.stdout.write(json.dumps(report, ensure_ascii=False))
