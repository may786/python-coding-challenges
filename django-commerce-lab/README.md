# Northline Commerce — Django e-commerce portfolio lab

Four connected, original AI-assisted Django projects for practical full-stack development. The storefront, inventory reporting, fulfillment administration and help desk use a shared fictional SQLite database. No third-party store source or actual client data are included. Optional Stripe hosted Checkout is test-mode only; no real charges or shipping integrations.

## Demonstrations

| Project | Skills and features |
| --- | --- |
| E-commerce storefront | Product catalog, search and category filters, paginated read-only JSON API, session cart, authenticated checkout, historical order receipts |
| Stock and order fulfillment | Conditional stock decrements inside atomic transactions, guarded status transitions, stock restoration on cancellation, staff-only dashboard |
| Customer support desk | Customer-scoped tickets and order references, staff-only resolution, protected form submissions |
| Inventory reporting | Read-only ORM aggregates, low-stock filtering and JSON management command |

## Run locally

Python 3.12, Django 5.2, SQLite. From the repository root:

```sh
cd django-commerce-lab
python -m venv .venv
# POSIX: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000. Create a regular demo customer using the admin site at http://127.0.0.1:8000/admin/ (add a user, keep staff status off). Use synthetic names and passwords. Sign in with the staff account to view the fulfillment dashboard and the customer support queue, and with the customer account to try checkout and ticket creation. No public user-registration form is included.

For repeatable local sessions, provide a private `DJANGO_SECRET_KEY` via environment variable. Otherwise a random development key is generated on process startup. The settings and built-in server are for local development only. Use `DJANGO_DEBUG=0` when testing non-debug behavior.

## Try the workflows

1. Browse and filter products, add one to the session cart and adjust its quantity. The server resolves price and stock at checkout, ignoring browser-supplied prices.
2. Sign in and place a demo order. Inventory is decremented only after successfully recording the order. Replaying that user's checkout key returns the original order.
3. Review the receipt and open a related support ticket.
4. Sign in as staff. Move the order to processing and shipped, or cancel a placed/processing order to restore stock exactly once. Shipped orders cannot be cancelled.
5. Open the staff support queue and resolve the ticket. Customers see only their own orders, tickets and assigned response.

### Read-only API and inventory command

```sh
# Browser or curl:
# http://127.0.0.1:8000/api/products/?category=Home&q=linen
python manage.py inventory_report --threshold 5
python manage.py inventory_report --category Home --threshold 3
```

The API returns up to 20 active products per page. Reports use retail list value, not accounting inventory cost. The inventory command limits low-stock examples to 100 but includes the full matching count.

## Architecture

```mermaid
flowchart LR
    C[Catalog and session cart] --> O[Checkout service]
    O --> D[(SQLite models)]
    S[Staff fulfillment] --> T[Guarded status transitions]
    T --> D
    U[Customer support] --> P[Ownership and staff checks]
    P --> D
    D --> R[Inventory report and product API]
```

- `shop/models.py` — product, order and order-line data
- `shop/services.py` — transaction and fulfillment rules
- `shop/views.py` — pages, authentication checks, forms and catalog JSON
- `support/` — separately routed ticket application
- `templates/`, `static/` — responsive server-rendered UI
- `shop/management/commands/` — synthetic product seed and read-only stock reporting
- `shop/migrations/`, `support/migrations/` — reproducible schema migrations

## Verification

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

37 Django tests cover filters, API visibility, CSRF, cart validation, checkout authentication, server prices, unique-key replays, stale keys, transaction rollback, cancellation, historical snapshots, staff access, order ownership, ticket ownership, report aggregates and seed idempotency. GitHub Actions runs these tests alongside existing Python challenges.

## Practice exercises

Use the reference implementation as a starting point. Each item is an **extension exercise**, not a claim that the feature is already implemented:

1. Add product detail pages and a persisted wishlist scoped to the signed-in user.
2. Add a discount-code model, with server-side expiration and redemption-limit validation.
3. Add PostgreSQL integration tests using two separate transactions to verify concurrent checkout behavior.
4. Track order status history with actor, prior state and time.
5. Implement ticket assignment and pagination/filtering for resolved support issues.
6. Add a signed, read-only report export and test that ordinary customers cannot access it.

## Limitations

This is a local educational application, not a production store. It has no live payments, checkout tax, shipping, address collection, external email, refunds, registration or deployment. Staff accounts are trusted to access the operational queues. SQLite is appropriate for this demo; concurrent inventory operations require further database-specific tests before production (SQLite may return a busy error). Templates are exercised via Django's test client; no production load, accessibility or browser visual audit is claimed.

## Stripe hosted Checkout — optional test mode

The local demo works with no payment credentials. For Stripe sandbox testing, set environment variables **without committing them**:

- `STRIPE_SECRET_KEY`: your own Stripe test-mode secret key (must begin with `sk_test_`).
- `STRIPE_WEBHOOK_SECRET`: the signing secret from the **test** webhook listener (must begin with `whsec_`).
- `STRIPE_PUBLIC_ORIGIN`: e.g. `http://127.0.0.1:8000`.

Create the local database with `python manage.py migrate`. After configuring the Stripe CLI in your sandbox, forward the following events to the Django endpoint:

```sh
stripe listen --events checkout.session.completed,checkout.session.async_payment_succeeded,checkout.session.expired --forward-to http://127.0.0.1:8000/payments/webhook/
```

Set the listener's signing secret in your environment before starting Django. In the cart, select **Stripe hosted Checkout (test mode)**, place the order and open the hosted payment page from the receipt. Use only a Stripe-provided test payment method and fictional data. No card fields are hosted or stored by this application.

The application creates a pending order and reserves stock atomically. The Stripe session uses the saved server total in AED minor units, stable order metadata and a stable idempotency key. The receipt redirect does not confirm payment. The raw-body signature, test mode, expected session, order reference, app metadata, currency and exact amount must match before a signed paid event changes state. Unpaid Stripe orders cannot enter fulfillment. An authenticated customer's expired unpaid session releases stock exactly once; a late event cannot regress a paid order. The default no-payment demo remains independent.

The integration is exercised by mocked Stripe SDK sessions and locally signed webhook payloads. No real or remote sandbox transaction was executed in CI. The payment setup requires your Stripe test account and webhook configuration. Abandoned reservations without a provider session or unresolved event delivery require staff reconciliation; there is no automatic refund flow, timeout scheduler, or live payment mode. Paid Stripe cancellation is disabled until refunds and reconciliation are implemented. Do not deploy or enable live payments without identity/authorization review, rate limits, logging, webhook retry/recovery, transactional concurrency tests, and operational security assessment.

## Versioned commerce REST API

The [v1 REST API](docs/commerce-api.md) provides 10 operations for session sign-in/out, paginated products, customer-scoped orders, idempotent transactional checkout and staff-only fulfillment. Includes [OpenAPI specification](docs/commerce-openapi.json). API-created orders remain no-payment demonstrations; order responses expose payment state for all orders. The hosted payment initiation and signature-verified webhook endpoints are documented above.
