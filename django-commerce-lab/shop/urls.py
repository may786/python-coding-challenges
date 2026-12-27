from django.urls import path
from . import views, payment_views

app_name = "shop"
urlpatterns = [
    path("", views.catalog, name="catalog"),
    path("api/products/", views.catalog_api, name="catalog_api"),
    path("cart/", views.cart_detail, name="cart"),
    path("cart/add/<int:product_id>/", views.add_cart, name="add"),
    path("cart/update/<int:product_id>/", views.update_cart, name="update"),
    path("checkout/", views.checkout, name="checkout"),
    path("payments/start/<uuid:public_id>/", payment_views.payment_start, name="payment_start"),
    path("payments/webhook/", payment_views.payment_webhook, name="payment_webhook"),
    path("orders/", views.orders, name="orders"),
    path("orders/<uuid:public_id>/", views.order_detail, name="order"),
    path("staff/commerce/", views.staff_dashboard, name="staff"),
    path("staff/commerce/<int:order_id>/status/", views.staff_transition, name="status"),
]
