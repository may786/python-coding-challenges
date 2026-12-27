from django.contrib import admin
from .models import Order, OrderLine, Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "category", "price_cents", "stock", "active")
    list_filter = ("active", "category")
    search_fields = ("sku", "name")


class OrderLineInline(admin.TabularInline):
    model = OrderLine
    extra = 0
    readonly_fields = ("product", "sku", "name", "quantity", "unit_cents")
    def has_add_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("public_id", "customer", "status", "payment_method", "payment_status", "total_cents", "created_at")
    list_filter = ("status",)
    inlines = [OrderLineInline]
    readonly_fields = ("customer", "public_id", "request_key", "status", "payment_method", "payment_status", "total_cents", "created_at")
    def has_add_permission(self, request):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
    def has_change_permission(self, request, obj=None):
        return False
