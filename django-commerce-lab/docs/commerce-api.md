# Northline Commerce REST API — v1

This JSON API is implemented with Django views, ORM, service functions, session authentication and CSRF middleware. It shares the demo store products and orders, preserving their transactional stock rules.

## Endpoints

| Method | Route | Authentication |
| --- | --- | --- |
| GET | /api/v1/session/ | Public, returns CSRF token |
| POST | /api/v1/session/ | CSRF, sign in with synthetic credentials |
| DELETE | /api/v1/session/ | Session + CSRF, sign out |
| GET | /api/v1/products/ | Public search, filters, pagination |
| GET | /api/v1/products/{product_id}/ | Public active product |
| GET | /api/v1/orders/ | Customer session, own orders only |
| POST | /api/v1/orders/ | Customer session + CSRF + UUID Idempotency-Key |
| GET | /api/v1/orders/{public_id}/ | Customer session, own order only |
| GET | /api/v1/staff/orders/ | Staff session |
| PATCH | /api/v1/staff/orders/{public_id}/status/ | Staff session + CSRF |

## Try in an API client

1. Set up the seeded Django store using the main README; create a regular test customer in Django admin.
2. GET /api/v1/session/. Retain the csrftoken cookie and the response csrf_token.
3. POST /api/v1/session/ with a JSON object containing username and password. Include X-CSRFToken with the preceding token. Retain the sessionid cookie and the newly returned csrf_token (Django rotates it on login).
4. GET /api/v1/products/?page=1&page_size=20 to find a synthetic product ID.
5. POST /api/v1/orders/ with the session cookie, X-CSRFToken, Content-Type: application/json and a unique UUID Idempotency-Key header. Example body: {"items":{"1":2}}. Server-side product prices and available stock are authoritative. Reuse a key only for the same items.
6. GET the Location header to retrieve the receipt. Use a staff account in a separate session to PATCH an order status with {"status":"processing"}, then shipped or cancelled when permitted.
7. DELETE /api/v1/session/ with the current X-CSRFToken to revoke the session.

Pagination supports page (1–100000) and page_size (1–100). Invalid page numbers are rejected and missing pages return 404. Product search accepts q and category; order lists accept status.

The JSON error envelope uses error.code and error.message. Typical response codes: 200, 201, 400, 401, 403, 404, 405, 409, 413, 415 and 422. The CSRF failure handler returns JSON for v1 routes. Successful POST checkout returns 201; sequential idempotent replays return 200. Concurrent identical requests may both report 201 but only one order is committed.

[OpenAPI 3.0 specification](commerce-openapi.json). Run `python manage.py test shop.test_api` for API integration tests.

This is a local educational demo, not a deployed API. Browser-session authentication requires HTTPS and secure cookies for production; add login rate limiting, abuse monitoring, authorization policy audits and database-specific concurrency tests before deployment. Never use real customer credentials or data.

Order responses include payment_method and payment_status. POST /api/v1/orders/ continues to create no-payment demo orders; Stripe test payment initiation is available in the authenticated storefront, and payment confirmation comes from the signed webhook endpoint. A Stripe order cannot be advanced before confirmation.
