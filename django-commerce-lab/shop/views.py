from uuid import uuid4
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST
from .forms import AddToCart, Checkout, StatusChange, UpdateCart
from .models import Order, Product, money
from .payments import enabled as stripe_enabled
from .services import ALLOWED_TRANSITIONS, CommerceError, create_order, stock_summary, transition_order


def filtered_products(request):
    search = request.GET.get("q", "").strip()[:100]
    category = request.GET.get("category", "").strip()[:80]
    qs = Product.objects.filter(active=True)
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(sku__icontains=search) | Q(description__icontains=search))
    if category:
        qs = qs.filter(category=category)
    return qs, search, category


@require_GET
def catalog(request):
    qs, search, category = filtered_products(request)
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    categories = Product.objects.filter(active=True).order_by("category").values_list("category", flat=True).distinct()
    return render(request, "shop/catalog.html", {"page": page, "q": search, "category": category, "categories": categories})


@require_GET
def catalog_api(request):
    qs, _, _ = filtered_products(request)
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    return JsonResponse({"count": page.paginator.count, "page": page.number,
                         "pages": page.paginator.num_pages,
                         "products": list(page.object_list.values("id", "sku", "name", "category", "price_cents", "stock"))})


def cart_data(request):
    return request.session.get("cart", {}).copy()


def save_cart(request, cart):
    request.session["cart"] = cart
    request.session["checkout_key"] = str(uuid4())


@require_POST
def add_cart(request, product_id):
    product = get_object_or_404(Product, pk=product_id, active=True)
    form = AddToCart(request.POST)
    cart = cart_data(request)
    key = str(product.pk)
    if not form.is_valid():
        messages.error(request, "Choose a quantity between 1 and 100.")
    else:
        quantity = cart.get(key, 0) + form.cleaned_data["quantity"]
        if quantity > min(100, product.stock) or (key not in cart and len(cart) >= 50):
            messages.error(request, "Requested quantity exceeds available stock or cart limit.")
        else:
            cart[key] = quantity
            save_cart(request, cart)
            messages.success(request, "Added to cart.")
    return redirect("shop:catalog")


@require_POST
def update_cart(request, product_id):
    form = UpdateCart(request.POST)
    cart = cart_data(request)
    key = str(product_id)
    if not form.is_valid() or key not in cart:
        messages.error(request, "Invalid cart update.")
    else:
        quantity = form.cleaned_data["quantity"]
        if quantity == 0:
            cart.pop(key)
            save_cart(request, cart)
        else:
            product = Product.objects.filter(pk=product_id, active=True).first()
            if not product or quantity > product.stock:
                messages.error(request, "Product is unavailable or has insufficient stock.")
            else:
                cart[key] = quantity
                save_cart(request, cart)
    return redirect("shop:cart")


@require_GET
def cart_detail(request):
    cart = cart_data(request)
    products = Product.objects.in_bulk([int(pid) for pid in cart])
    rows = []
    total = 0
    valid = bool(cart)
    for key, quantity in cart.items():
        p = products.get(int(key))
        available = bool(p and p.active and p.stock >= quantity)
        valid = valid and available
        subtotal = p.price_cents * quantity if p else 0
        total += subtotal
        rows.append({"id": int(key), "product": p, "quantity": quantity, "subtotal": money(subtotal), "available": available})
    if "checkout_key" not in request.session:
        request.session["checkout_key"] = str(uuid4())
    return render(request, "shop/cart.html", {"rows": rows, "total": money(total),
                  "available": valid, "key": request.session["checkout_key"], "stripe_enabled": stripe_enabled()})


@login_required
@require_POST
def checkout(request):
    form = Checkout(request.POST)
    if not form.is_valid():
        messages.error(request, "Refresh the cart before checking out.")
        return redirect("shop:cart")
    key = form.cleaned_data["key"]
    method = form.cleaned_data["payment_method"] or Order.PaymentMethod.DEMO
    existing = Order.objects.filter(customer=request.user, request_key=key).first()
    if existing:
        return redirect("shop:order", public_id=existing.public_id)
    if str(key) != request.session.get("checkout_key"):
        messages.error(request, "Cart changed; refresh before checkout.")
        return redirect("shop:cart")
    if method == Order.PaymentMethod.STRIPE and not stripe_enabled():
        messages.error(request, "Stripe test mode is not configured.")
        return redirect("shop:cart")
    try:
        order = create_order(request.user, key, cart_data(request), method)
    except CommerceError as error:
        messages.error(request, str(error))
        return redirect("shop:cart")
    save_cart(request, {})
    messages.success(request, "Order reserved. No payment has been collected.")
    return redirect("shop:order", public_id=order.public_id)


@login_required
@require_GET
def orders(request):
    return render(request, "shop/orders.html", {
        "orders": Paginator(Order.objects.filter(customer=request.user), 20).get_page(request.GET.get("page"))
    })


@login_required
@require_GET
def order_detail(request, public_id):
    order = get_object_or_404(Order.objects.prefetch_related("lines"), customer=request.user, public_id=public_id)
    return render(request, "shop/order.html", {"order": order, "stripe_enabled": stripe_enabled()})


@staff_member_required
@require_GET
def staff_dashboard(request):
    recent = Order.objects.select_related("customer").all()[:30]
    choices = dict(Order.Status.choices)
    def transitions(order):
        allowed = ALLOWED_TRANSITIONS[order.status]
        if order.payment_method == Order.PaymentMethod.STRIPE:
            if order.payment_status != Order.PaymentStatus.PAID:
                return []
            allowed = allowed - {Order.Status.CANCELLED}
        return [(s, choices[s]) for s in sorted(allowed)]
    orders = [{"order": order, "transitions": transitions(order)} for order in recent]
    metrics = stock_summary()
    return render(request, "shop/staff.html", {"metrics": metrics, "orders": orders,
                  "total": money(metrics["noncancelled_cents"])})


@staff_member_required
@require_POST
def staff_transition(request, order_id):
    get_object_or_404(Order, pk=order_id)
    form = StatusChange(request.POST)
    if form.is_valid():
        try:
            transition_order(order_id, form.cleaned_data["status"])
            messages.success(request, "Order status updated.")
        except CommerceError as error:
            messages.error(request, str(error))
    else:
        messages.error(request, "Invalid order status.")
    return redirect("shop:staff")
