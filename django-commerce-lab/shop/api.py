"""Versioned JSON API for the commerce demo; uses Django session authentication."""
import json
from functools import wraps
from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.csrf import csrf_failure as default_csrf_failure
from django.views.decorators.csrf import ensure_csrf_cookie
from .models import Order, Product
from .services import CommerceError, create_order, normalized_cart, parse_key, transition_order

MAX_BODY = 32768


class ApiError(ValueError):
    def __init__(self, message, status=400, code="invalid_request"):
        super().__init__(message)
        self.status, self.code = status, code


def error(message, status, code):
    return response({"error": {"code": code, "message": message}}, status)


def response(data, status=200):
    res = JsonResponse(data, status=status)
    res["Cache-Control"] = "no-store"
    return res


def csrf_failure(request, reason=""):
    if request.path.startswith("/api/v1/"):
        return error("Valid CSRF token required.", 403, "csrf_failed")
    return default_csrf_failure(request, reason=reason)


def endpoint(*methods):
    def decorate(fn):
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            if request.method not in methods:
                res = error("Method not allowed.", 405, "method_not_allowed")
                res["Allow"] = ", ".join(methods)
                return res
            try:
                return fn(request, *args, **kwargs)
            except ApiError as exc:
                return error(str(exc), exc.status, exc.code)
            except CommerceError as exc:
                return error(str(exc), 409, "commerce_conflict")
        return wrapped
    return decorate


def require_user(request, *, staff=False):
    if not request.user.is_authenticated:
        raise ApiError("Sign in required.", 401, "authentication_required")
    if staff and not request.user.is_staff:
        raise ApiError("Staff access required.", 403, "forbidden")
    return request.user


def read_json(request, allowed):
    if request.content_type != "application/json":
        raise ApiError("Use application/json.", 415, "unsupported_media_type")
    try:
        declared = int(request.META.get("CONTENT_LENGTH") or "0")
    except ValueError:
        raise ApiError("Invalid content length.") from None
    if declared > MAX_BODY:
        raise ApiError("Request body is too large.", 413, "payload_too_large")
    # Bound reading even if the declared length is absent.
    raw = request.read(MAX_BODY + 1)
    if len(raw) > MAX_BODY:
        raise ApiError("Request body is too large.", 413, "payload_too_large")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise ApiError("Invalid JSON.") from None
    if not isinstance(data, dict) or set(data) - allowed:
        raise ApiError("Expected JSON object with recognized fields.")
    return data


def integer_param(request, name, default, low, high):
    raw = request.GET.get(name, str(default))
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 8:
        raise ApiError(f"Invalid {name}.")
    value = int(raw)
    if not low <= value <= high:
        raise ApiError(f"Invalid {name}.")
    return value


def paginate(request, queryset, serialize):
    size = integer_param(request, "page_size", 20, 1, 100)
    number = integer_param(request, "page", 1, 1, 100000)
    paginator = Paginator(queryset, size)
    if number > paginator.num_pages:
        raise ApiError("Page not found.", 404, "not_found")
    page = paginator.page(number)
    return {"data": [serialize(item) for item in page.object_list],
            "pagination": {"page": number, "page_size": size, "total": paginator.count,
                           "pages": paginator.num_pages, "has_next": page.has_next()}}


def product_data(product):
    return {"id": product.pk, "sku": product.sku, "name": product.name, "category": product.category,
            "description": product.description, "price_cents": product.price_cents, "stock": product.stock}


def order_data(order, *, detail=False):
    result = {"id": str(order.public_id), "status": order.status, "total_cents": order.total_cents,
              "created_at": order.created_at.isoformat(), "payment_method": order.payment_method,
              "payment_status": order.payment_status}
    if detail:
        result["items"] = [{"product_id": line.product_id, "sku": line.sku, "name": line.name,
                            "quantity": line.quantity, "unit_cents": line.unit_cents}
                           for line in order.lines.all()]
    return result


def order_status_filter(request, queryset):
    status = request.GET.get("status")
    if status is not None:
        if status not in Order.Status.values:
            raise ApiError("Invalid status.")
        queryset = queryset.filter(status=status)
    return queryset


@ensure_csrf_cookie
@endpoint("GET", "POST", "DELETE")
def session(request):
    if request.method == "GET":
        return response({"user": {"id": request.user.pk, "username": request.user.get_username()}
                         if request.user.is_authenticated else None, "csrf_token": get_token(request)})
    if request.method == "DELETE":
        require_user(request)
        logout(request)
        return response({"user": None, "csrf_token": get_token(request)})
    data = read_json(request, {"username", "password"})
    username, password = data.get("username"), data.get("password")
    if (not isinstance(username, str) or not 1 <= len(username) <= 150 or
            not isinstance(password, str) or not 1 <= len(password) <= 128):
        raise ApiError("Invalid credentials.", 401, "invalid_credentials")
    user = authenticate(request, username=username, password=password)
    if user is None:
        raise ApiError("Invalid credentials.", 401, "invalid_credentials")
    login(request, user)
    return response({"user": {"id": user.pk, "username": user.get_username()},
                     "csrf_token": get_token(request)})


@endpoint("GET")
def products(request):
    qs = Product.objects.filter(active=True).order_by("name", "id")
    search, category = request.GET.get("q", "").strip(), request.GET.get("category", "").strip()
    if len(search) > 100 or len(category) > 80:
        raise ApiError("Search or category is too long.")
    if category:
        qs = qs.filter(category=category)
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(sku__icontains=search))
    return response(paginate(request, qs, product_data))


@endpoint("GET")
def product(request, product_id):
    item = Product.objects.filter(pk=product_id, active=True).first()
    if item is None:
        raise ApiError("Product not found.", 404, "not_found")
    return response({"data": product_data(item)})


@endpoint("GET", "POST")
def orders(request):
    user = require_user(request)
    if request.method == "GET":
        return response(paginate(request, order_status_filter(request, Order.objects.filter(customer=user)), order_data))
    data = read_json(request, {"items"})
    request_key = request.headers.get("Idempotency-Key")
    try:
        key = parse_key(request_key)
        quantities = normalized_cart(data.get("items"))
    except CommerceError as exc:
        raise ApiError(str(exc), 422, "validation_error") from None
    # Reject reuse of a key with a changed item set. Existing domain service handles stock and races.
    previous = Order.objects.filter(customer=user, request_key=key).first()
    if previous and previous.payment_method != Order.PaymentMethod.DEMO:
        raise ApiError("Idempotency key already used for a Stripe order.", 409, "idempotency_conflict")
    order = create_order(user, key, data["items"])
    actual = {line.product_id: line.quantity for line in order.lines.all()}
    if quantities != actual:
        raise ApiError("Idempotency key already used for different items.", 409, "idempotency_conflict")
    # Return the same resource on retries. A racing same-key request may also return 201;
    # it is still committed only once.
    res = response({"data": order_data(order, detail=True)}, 200 if previous else 201)
    res["Location"] = f"/api/v1/orders/{order.public_id}/"
    return res


@endpoint("GET")
def order(request, public_id):
    user = require_user(request)
    entity = Order.objects.filter(customer=user, public_id=public_id).prefetch_related("lines").first()
    if entity is None:
        raise ApiError("Order not found.", 404, "not_found")
    return response({"data": order_data(entity, detail=True)})


@endpoint("GET")
def staff_orders(request):
    require_user(request, staff=True)
    return response(paginate(request, order_status_filter(request, Order.objects.all()), order_data))


@endpoint("PATCH")
def staff_status(request, public_id):
    require_user(request, staff=True)
    data = read_json(request, {"status"})
    status = data.get("status")
    if not isinstance(status, str) or status not in Order.Status.values:
        raise ApiError("Invalid order status.", 422, "validation_error")
    entity = Order.objects.filter(public_id=public_id).first()
    if entity is None:
        raise ApiError("Order not found.", 404, "not_found")
    entity = transition_order(entity.pk, status)
    return response({"data": order_data(entity, detail=True)})
