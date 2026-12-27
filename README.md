# Python coding challenges

Eight problems covering text, sequences, dates and practical data processing.

## Features
- Rolling averages
- Word frequency
- Order grouping
- Bracket matching and sliding windows

## Project structure
- `challenges.py` — solutions
- `test_challenges.py` — tests

## Local setup and verification

```sh
python -m unittest -v
```

## Quality and scope

The CI workflow executes the included tests on pushes and pull requests. See the Actions tab for actual run results. This is an AI-assisted original portfolio demonstration or learning project; it uses synthetic data and does not claim production deployment.

Python 3.12; standalone coding exercises use the standard library. The separate Django lab has its own dependencies.

## Advanced data structures and algorithms

Explore the [advanced algorithms lab](algorithms/) for nine original reference implementations, complexity notes, exercises and 12 tests: min stack, BFS, Dijkstra, merge sort, top-k, two-sum, union-find, dependency sorting and LRU cache.

```sh
python -m unittest discover -s algorithms -v
```

## Django e-commerce projects

[Northline Commerce — Django lab](django-commerce-lab/): four connected original projects covering storefront and checkout, inventory and fulfillment, customer support, and read-only reporting. Includes migrations, session authentication, templates, JSON API, optional Stripe test-mode Checkout, 37 automated tests and extension exercises.

```sh
cd django-commerce-lab
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py test
```

## Versioned Django REST API

[Commerce API documentation and OpenAPI schema](django-commerce-lab/docs/commerce-api.md) — 10 operations including session authentication, product search, checkout with idempotency keys, ownership-protected order history, and staff status updates. Nine dedicated integration test methods, including payment status.
