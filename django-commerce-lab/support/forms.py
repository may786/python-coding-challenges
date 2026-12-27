from django import forms
from shop.models import Order
from .models import Ticket


class TicketForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["order", "subject", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, customer, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["order"].queryset = Order.objects.filter(customer=customer)
        self.fields["order"].label_from_instance = lambda order: f"Order {order.public_id} ({order.get_status_display()})"


class ResolveForm(forms.Form):
    response = forms.CharField(max_length=2000, strip=True, widget=forms.Textarea(attrs={"rows": 3}))
