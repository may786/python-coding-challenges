import stripe
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import Order
from .payments import apply_event, checkout_url, signed_event
from .services import CommerceError


@login_required
@require_POST
def payment_start(request, public_id):
    order = get_object_or_404(Order, customer=request.user, public_id=public_id)
    try:
        return redirect(checkout_url(order))
    except (CommerceError, stripe.StripeError):
        # Never echo gateway response credentials or personal data.
        messages.error(request, "Unable to open test checkout. Review the payment state and retry if pending.")
        return redirect("shop:order", public_id=order.public_id)


@csrf_exempt  # Stripe is authenticated by its raw-body signature, not a browser session.
@require_POST
def payment_webhook(request):
    if len(request.body) > 256 * 1024:
        return JsonResponse({"error": "Payload too large"}, status=413)
    try:
        event = signed_event(request.body, request.headers.get("Stripe-Signature", ""))
    except (ValueError, stripe.SignatureVerificationError, CommerceError):
        return JsonResponse({"error": "Invalid webhook"}, status=400)
    try:
        outcome = apply_event(event)
    except CommerceError:
        return JsonResponse({"error": "State mismatch; reconciliation required"}, status=409)
    return JsonResponse({"received": True, "outcome": outcome})
