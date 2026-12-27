from django import forms
from .models import Order


class AddToCart(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=100, initial=1)


class UpdateCart(forms.Form):
    quantity = forms.IntegerField(min_value=0, max_value=100)


class Checkout(forms.Form):
    key = forms.UUIDField()
    payment_method = forms.ChoiceField(choices=Order.PaymentMethod.choices, required=False)


class StatusChange(forms.Form):
    status = forms.ChoiceField(choices=Order.Status.choices)
