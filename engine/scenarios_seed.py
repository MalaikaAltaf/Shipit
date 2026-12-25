"""Curated 5-track Junior Backend Engineering scenarios for ShipIt v4.0."""

from sqlalchemy import select
import models


CURATED_SCENARIOS = [
    {
        "slug": "products-filter",
        "source": "curated",
        "track": "api_design",
        "difficulty": "junior",
        "title": "Add filtering to the Products API",
        "public_description": (
            "Users are complaining they can't find products easily. "
            "We need a way to filter the GET /products endpoint by category and price."
        ),
        "starter_code": '''from fastapi import FastAPI

app = FastAPI(title="Products API", version="1.0.0")

PRODUCTS = [
    {"id": 1, "category": "books", "price": 10},
    {"id": 2, "category": "office", "price": 15},
    {"id": 3, "category": "books", "price": 20},
    {"id": 4, "category": "books", "price": 30},
    {"id": 5, "category": "office", "price": 40},
    {"id": 6, "category": "books", "price": 50},
]


@app.get("/products")
def list_products():
    return PRODUCTS
''',
        "public_tests": '''from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def test_list_all_products():
    res = client.get("/products")
    assert res.status_code == 200
    assert len(res.json()) == 6


def test_filter_by_category():
    res = client.get("/products", params={"category": "office"})
    assert res.status_code == 200
    assert [p["id"] for p in res.json()] == [2, 5]
''',
        "hidden_tests": '''from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def _ids(**params):
    res = client.get("/products", params=params)
    assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
    return [p["id"] for p in res.json()]


def test_category_filter():
    assert _ids(category="office") == [2, 5]


def test_inclusive_price_bounds():
    assert _ids(min_price=10, max_price=20) == [1, 2, 3]


def test_combined_category_and_price():
    assert _ids(category="books", min_price=15, max_price=45) == [3, 4]


def test_pagination_after_filtering():
    assert _ids(category="books", page=2, page_size=2) == [4, 6]


def test_empty_page_returns_empty_list():
    assert _ids(page=3, page_size=3) == []


def test_inverted_price_range_returns_client_error():
    res = client.get("/products", params={"min_price": 30, "max_price": 10})
    assert res.status_code in (400, 422), f"Expected 400 or 422 for min_price > max_price, got {res.status_code}"
''',
        "hidden_constraints": [
            {
                "id": "price_inclusive",
                "label": "Inclusive price boundaries (min_price / max_price)",
                "detail": "Use optional query parameters min_price and max_price with inclusive bounds (>= min_price and <= max_price).",
                "category": "API Contract",
            },
            {
                "id": "inverted_price_error",
                "label": "Reject inverted price range",
                "detail": "Return 400 or 422 if min_price is greater than max_price.",
                "category": "Validation",
            },
            {
                "id": "pagination",
                "label": "Pagination after filtering (page / page_size)",
                "detail": "Support optional 1-indexed page and page_size query parameters, applied after filtering.",
                "category": "Scalability",
            },
            {
                "id": "combined_filters",
                "label": "Combine category and price filters",
                "detail": "Category and price filters must work together (AND semantics), preserving existing product order.",
                "category": "Behavior",
            },
        ],
        "non_goals": [
            "Sorting by price or name is out of scope for this ticket.",
            "Authentication is not required; GET /products is public.",
            "Full-text search is planned for a future sprint.",
        ],
        "clarification_hints": [
            "Ask about exact query parameter names and whether price boundaries are inclusive or exclusive.",
            "Ask what should happen if a user sends an invalid price range (e.g., min > max).",
            "Ask if the catalog could grow large and needs pagination.",
        ],
        "rubric_config": {"rubric": "products-filter:1", "must_have_pagination": True, "price_filter_inclusive": True},
    },
    {
        "slug": "registration-timeout",
        "source": "curated",
        "track": "bugfix_async",
        "difficulty": "junior",
        "title": "Fix the user registration timeout",
        "public_description": (
            "Sometimes the POST /register endpoint times out and customers are getting angry. "
            "Investigate the starter API and fix the timeout without losing welcome emails."
        ),
        "starter_code": '''import time
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, EmailStr

app = FastAPI(title="Auth Registration API", version="1.0.0")

USERS: dict[str, dict] = {}
SENT_EMAILS: list[str] = []


class RegisterRequest(BaseModel):
    email: EmailStr
    name: str


def send_welcome_email(email: str) -> None:
    """Simulates a slow third-party email provider."""
    time.sleep(1.5)
    SENT_EMAILS.append(email)


@app.post("/register", status_code=201)
def register_user(payload: RegisterRequest):
    if payload.email in USERS:
        raise HTTPException(status_code=409, detail="Email already registered")
    USERS[payload.email] = {"email": payload.email, "name": payload.name}
    send_welcome_email(payload.email)
    return {"email": payload.email, "status": "created"}
''',
        "public_tests": '''from fastapi.testclient import TestClient
import app as module

client = TestClient(module.app)


def setup_function():
    module.USERS.clear()
    module.SENT_EMAILS.clear()


def test_register_creates_user():
    res = client.post("/register", json={"email": "a@example.com", "name": "Ayesha"})
    assert res.status_code == 201
    assert "a@example.com" in module.USERS
''',
        "hidden_tests": '''import inspect
import time
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient
import app as module


def setup_function():
    module.USERS.clear()
    module.SENT_EMAILS.clear()


def test_register_uses_background_tasks():
    sig = inspect.signature(module.register_user)
    has_bg = any(p.annotation is BackgroundTasks for p in sig.parameters.values())
    assert has_bg, "register_user should accept FastAPI BackgroundTasks to offload welcome email delivery"


def test_register_returns_201_and_sends_email_in_background(monkeypatch):
    delivered = []

    def tracked_email(email: str):
        delivered.append(email)

    monkeypatch.setattr(module, "send_welcome_email", tracked_email)
    client = TestClient(module.app)
    res = client.post("/register", json={"email": "new@example.com", "name": "Bilal"})
    assert res.status_code == 201
    assert delivered == ["new@example.com"]


def test_duplicate_email_returns_409_and_skips_email(monkeypatch):
    delivered = []
    monkeypatch.setattr(module, "send_welcome_email", lambda email: delivered.append(email))
    client = TestClient(module.app)

    first = client.post("/register", json={"email": "dup@example.com", "name": "First"})
    assert first.status_code == 201
    second = client.post("/register", json={"email": "dup@example.com", "name": "Second"})
    assert second.status_code == 409
    assert delivered == ["dup@example.com"], "Duplicate registration must not trigger a second welcome email"
''',
        "hidden_constraints": [
            {
                "id": "background_email",
                "label": "Move welcome email to BackgroundTasks",
                "detail": "Keep send_welcome_email called via FastAPI BackgroundTasks instead of blocking the HTTP response.",
                "category": "Performance",
            },
            {
                "id": "status_201",
                "label": "Return 201 once account is created",
                "detail": "Return HTTP 201 immediately after creating the user record; slow email delivery should not affect the response.",
                "category": "API Contract",
            },
            {
                "id": "duplicate_409",
                "label": "Duplicate email returns 409 and skips email",
                "detail": "A duplicate email must return 409 Conflict and must NOT schedule a welcome email.",
                "category": "Edge Case",
            },
        ],
        "non_goals": [
            "Do not introduce Redis/Celery; FastAPI BackgroundTasks is sufficient for this ticket.",
            "Email template redesign is out of scope.",
        ],
        "clarification_hints": [
            "Ask what part of the registration flow is causing the slow response.",
            "Ask what status code is expected for new vs. duplicate registrations.",
            "Ask whether duplicate attempts should ever trigger a welcome email.",
        ],
        "rubric_config": {"rubric": "registration-timeout:1", "move_email_to_background": True},
    },
    {
        "slug": "orders-db-integrity",
        "source": "curated",
        "track": "database",
        "difficulty": "junior",
        "title": "Prevent duplicate orders & fix SQLite order creation",
        "public_description": (
            "Mobile clients sometimes retry POST /orders on flaky networks and end up creating duplicate orders "
            "with the same client_order_id. Also, unhandled database errors are returning 500s."
        ),
        "starter_code": '''import sqlite3
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Orders API", version="1.0.0")


def get_conn():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


DB = get_conn()
DB.execute(
    """
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_order_id TEXT UNIQUE NOT NULL,
        item TEXT NOT NULL,
        quantity INTEGER NOT NULL
    )
    """
)
DB.commit()


class OrderCreate(BaseModel):
    client_order_id: str
    item: str
    quantity: int = Field(gt=0)


@app.post("/orders", status_code=201)
def create_order(payload: OrderCreate):
    cur = DB.execute(
        "INSERT INTO orders (client_order_id, item, quantity) VALUES (?, ?, ?)",
        (payload.client_order_id, payload.item, payload.quantity),
    )
    DB.commit()
    return {"id": cur.lastrowid, "client_order_id": payload.client_order_id, "item": payload.item, "quantity": payload.quantity}


@app.get("/orders")
def list_orders():
    rows = DB.execute("SELECT id, client_order_id, item, quantity FROM orders ORDER BY id").fetchall()
    return [dict(r) for r in rows]
''',
        "public_tests": '''from fastapi.testclient import TestClient
import app as module

client = TestClient(module.app)


def setup_function():
    module.DB.execute("DELETE FROM orders")
    module.DB.commit()


def test_create_and_list_order():
    res = client.post("/orders", json={"client_order_id": "ord-1", "item": "keyboard", "quantity": 1})
    assert res.status_code == 201
    listing = client.get("/orders")
    assert listing.status_code == 200
    assert len(listing.json()) == 1
''',
        "hidden_tests": '''from fastapi.testclient import TestClient
import app as module

client = TestClient(module.app)


def setup_function():
    module.DB.execute("DELETE FROM orders")
    module.DB.commit()


def test_duplicate_client_order_id_returns_409():
    payload = {"client_order_id": "ord-dup", "item": "mouse", "quantity": 2}
    first = client.post("/orders", json=payload)
    assert first.status_code == 201

    second = client.post("/orders", json=payload)
    assert second.status_code == 409, f"Expected 409 Conflict on duplicate client_order_id, got {second.status_code}"


def test_invalid_quantity_rejected():
    res = client.post("/orders", json={"client_order_id": "ord-bad", "item": "mouse", "quantity": 0})
    assert res.status_code in (400, 422)


def test_get_order_by_id_or_404():
    created = client.post("/orders", json={"client_order_id": "ord-get", "item": "lamp", "quantity": 1}).json()
    found = client.get(f"/orders/{created['id']}")
    assert found.status_code == 200
    assert found.json()["client_order_id"] == "ord-get"

    missing = client.get("/orders/999999")
    assert missing.status_code == 404
''',
        "hidden_constraints": [
            {
                "id": "handle_integrity_error",
                "label": "Catch sqlite3.IntegrityError and return 409",
                "detail": "When client_order_id already exists, catch IntegrityError cleanly and return HTTP 409 instead of a 500.",
                "category": "Database",
            },
            {
                "id": "get_order_by_id",
                "label": "Add GET /orders/{order_id} with 404 handling",
                "detail": "Support fetching a single order by ID, returning 404 when the order does not exist.",
                "category": "API Contract",
            },
            {
                "id": "positive_quantity",
                "label": "Reject non-positive quantities",
                "detail": "Quantity must be strictly greater than 0 (return 400/422 otherwise).",
                "category": "Validation",
            },
        ],
        "non_goals": [
            "Payment processing and inventory deduction are handled by another service.",
            "Order deletion/cancellation is out of scope.",
        ],
        "clarification_hints": [
            "Ask what HTTP status code the mobile client expects when it retries an already-created order.",
            "Ask if clients also need a way to look up a single order by ID.",
            "Ask about quantity validation rules.",
        ],
        "rubric_config": {"rubric": "generic-contract:1"},
    },
    {
        "slug": "notes-idor-security",
        "source": "curated",
        "track": "security",
        "difficulty": "mid",
        "title": "Fix unauthorized access (IDOR) in the Notes API",
        "public_description": (
            "Security reported that any user can read or delete another user's private notes just by guessing the note ID. "
            "Lock down the Notes API so users can only access their own notes."
        ),
        "starter_code": '''from fastapi import FastAPI, HTTPException

app = FastAPI(title="Notes API", version="1.0.0")

NOTES = {
    1: {"id": 1, "owner_id": "alice", "content": "Alice secret roadmap"},
    2: {"id": 2, "owner_id": "bob", "content": "Bob private salary note"},
}


@app.get("/notes/{note_id}")
def get_note(note_id: int):
    note = NOTES.get(note_id)
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@app.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int):
    if note_id not in NOTES:
        raise HTTPException(status_code=404, detail="Note not found")
    del NOTES[note_id]
''',
        "public_tests": '''from fastapi.testclient import TestClient
import app as module

client = TestClient(module.app)


def setup_function():
    module.NOTES.clear()
    module.NOTES.update({
        1: {"id": 1, "owner_id": "alice", "content": "Alice secret roadmap"},
        2: {"id": 2, "owner_id": "bob", "content": "Bob private salary note"},
    })


def test_owner_can_read_own_note():
    res = client.get("/notes/1", headers={"X-User-Id": "alice"})
    assert res.status_code == 200
    assert res.json()["owner_id"] == "alice"
''',
        "hidden_tests": '''from fastapi.testclient import TestClient
import app as module

client = TestClient(module.app)


def setup_function():
    module.NOTES.clear()
    module.NOTES.update({
        1: {"id": 1, "owner_id": "alice", "content": "Alice secret roadmap"},
        2: {"id": 2, "owner_id": "bob", "content": "Bob private salary note"},
    })


def test_missing_auth_header_returns_401():
    res = client.get("/notes/1")
    assert res.status_code == 401
    res_del = client.delete("/notes/1")
    assert res_del.status_code == 401


def test_other_user_cannot_read_note():
    res = client.get("/notes/2", headers={"X-User-Id": "alice"})
    assert res.status_code in (403, 404), f"Expected 403 or 404 for unauthorized read, got {res.status_code}"


def test_other_user_cannot_delete_note():
    res = client.delete("/notes/2", headers={"X-User-Id": "alice"})
    assert res.status_code in (403, 404)
    assert 2 in module.NOTES, "Unauthorized delete must not remove the note"


def test_owner_can_delete_own_note():
    res = client.delete("/notes/1", headers={"X-User-Id": "alice"})
    assert res.status_code == 204
    assert 1 not in module.NOTES
''',
        "hidden_constraints": [
            {
                "id": "x_user_id_header",
                "label": "Authenticate caller via X-User-Id header",
                "detail": "Read the caller's identity from the X-User-Id HTTP header; return 401 Unauthorized if missing or blank.",
                "category": "Security",
            },
            {
                "id": "ownership_check_read",
                "label": "Enforce ownership on GET /notes/{note_id}",
                "detail": "Return 403 or 404 if the authenticated user does not own the requested note.",
                "category": "Authorization",
            },
            {
                "id": "ownership_check_delete",
                "label": "Enforce ownership on DELETE /notes/{note_id}",
                "detail": "Prevent non-owners from deleting a note (return 403 or 404) while allowing owners to delete (204).",
                "category": "Authorization",
            },
        ],
        "non_goals": [
            "Full JWT/OAuth2 integration is handled at the API gateway, which injects X-User-Id.",
            "Shared notes or team permissions are not part of this ticket.",
        ],
        "clarification_hints": [
            "Ask how the API identifies the currently logged-in user (header, query param, or token?).",
            "Ask what status code to return when the identity header is missing vs. when accessing someone else's note.",
        ],
        "rubric_config": {"rubric": "generic-contract:1"},
    },
    {
        "slug": "checkout-discount-refactor",
        "source": "curated",
        "track": "refactor",
        "difficulty": "junior",
        "title": "Fix & clean up the Checkout Quote calculator",
        "public_description": (
            "Our POST /checkout/quote handler is fragile and has bugs with promo codes and edge cases. "
            "Clean up the logic and make sure totals are calculated accurately."
        ),
        "starter_code": '''from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Checkout API", version="1.0.0")


class QuoteItem(BaseModel):
    unit_price: float
    quantity: int


class QuoteRequest(BaseModel):
    items: list[QuoteItem]
    promo_code: str | None = None


@app.post("/checkout/quote")
def calculate_quote(req: QuoteRequest):
    total = 0
    for i in req.items:
        total = total + i.unit_price * i.quantity
    if req.promo_code == "SAVE10":
        total = total - 10
    return {"subtotal": total, "discount": 0, "total": total}
''',
        "public_tests": '''from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def test_basic_quote_no_promo():
    res = client.post("/checkout/quote", json={
        "items": [{"unit_price": 25.0, "quantity": 2}],
    })
    assert res.status_code == 200
    data = res.json()
    assert data["subtotal"] == 50.0
    assert data["total"] == 50.0
''',
        "hidden_tests": '''from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def test_save10_is_ten_percent_not_flat():
    res = client.post("/checkout/quote", json={
        "items": [{"unit_price": 50.0, "quantity": 2}],
        "promo_code": "SAVE10",
    })
    assert res.status_code == 200
    data = res.json()
    assert data["subtotal"] == 100.0
    assert data["discount"] == 10.0
    assert data["total"] == 90.0


def test_unknown_promo_code_returns_400():
    res = client.post("/checkout/quote", json={
        "items": [{"unit_price": 20.0, "quantity": 1}],
        "promo_code": "FAKE99",
    })
    assert res.status_code in (400, 422)


def test_negative_quantity_or_price_rejected():
    res = client.post("/checkout/quote", json={
        "items": [{"unit_price": 10.0, "quantity": -1}],
    })
    assert res.status_code in (400, 422)


def test_total_never_negative_and_rounded():
    res = client.post("/checkout/quote", json={
        "items": [{"unit_price": 33.33, "quantity": 1}],
        "promo_code": "SAVE10",
    })
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == round(33.33 - round(33.33 * 0.10, 2), 2)
''',
        "hidden_constraints": [
            {
                "id": "save10_percentage",
                "label": "SAVE10 is a 10% discount (not flat $10)",
                "detail": "SAVE10 applies a 10% discount on subtotal, rounded to 2 decimal places, and reports discount separately from subtotal.",
                "category": "Business Logic",
            },
            {
                "id": "unknown_promo_error",
                "label": "Reject unknown promo codes with 400/422",
                "detail": "If promo_code is provided and not recognized (only SAVE10 is valid), return 400 or 422.",
                "category": "Validation",
            },
            {
                "id": "non_negative_inputs",
                "label": "Reject negative/zero quantities and negative unit prices",
                "detail": "Items must have quantity > 0 and unit_price >= 0; return 400 or 422 otherwise.",
                "category": "Validation",
            },
        ],
        "non_goals": [
            "Tax and shipping calculations are handled downstream.",
            "Stacking multiple promo codes is not supported.",
        ],
        "clarification_hints": [
            "Ask whether SAVE10 is a percentage discount or a flat dollar amount.",
            "Ask how unknown promo codes and invalid item quantities should be handled.",
            "Ask about rounding rules for currency values.",
        ],
        "rubric_config": {"rubric": "generic-contract:1"},
    },
]


def ensure_curated_scenarios(db) -> list[models.Scenario]:
    """Idempotently seed or refresh curated scenarios in the database."""
    existing = {
        scenario.slug: scenario
        for scenario in db.scalars(select(models.Scenario).where(models.Scenario.source == "curated")).all()
    }
    changed = False
    for data in CURATED_SCENARIOS:
        if data["slug"] not in existing:
            scenario = models.Scenario(**data)
            db.add(scenario)
            existing[data["slug"]] = scenario
            changed = True
    if changed:
        db.commit()
    return list(existing.values())
