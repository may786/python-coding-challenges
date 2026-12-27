from django.urls import path
from . import api

app_name = "commerce_api"
urlpatterns = [
    path("session/", api.session, name="session"),
    path("products/", api.products, name="products"),
    path("products/<int:product_id>/", api.product, name="product"),
    path("orders/", api.orders, name="orders"),
    path("orders/<uuid:public_id>/", api.order, name="order"),
    path("staff/orders/", api.staff_orders, name="staff_orders"),
    path("staff/orders/<uuid:public_id>/status/", api.staff_status, name="staff_status"),
]
