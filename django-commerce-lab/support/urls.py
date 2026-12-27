from django.urls import path
from . import views

app_name = "support"
urlpatterns = [
    path("", views.tickets, name="list"),
    path("new/", views.create_ticket, name="create"),
    path("<int:pk>/", views.ticket_detail, name="detail"),
    path("staff/", views.staff_queue, name="staff"),
    path("staff/<int:pk>/resolve/", views.resolve_ticket, name="resolve"),
]
