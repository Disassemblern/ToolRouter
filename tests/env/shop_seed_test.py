"""env/seed/postgres.sql loads, holds about 50 rows and gives tasks something to ask about."""

import sqlite3
from pathlib import Path

SEED = Path(__file__).resolve().parents[2] / "env" / "seed" / "postgres.sql"


def shop() -> sqlite3.Connection:
    """The seed in an SQLite database in memory. It is plain SQL, so it runs here as on Postgres."""
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SEED.read_text(encoding="utf-8"))
    return db


def column(db: sqlite3.Connection, query: str) -> list[object]:
    return [row[0] for row in db.execute(query)]


def test_the_shop_has_about_50_rows() -> None:
    db = shop()
    counts = {table: column(db, f"SELECT COUNT(*) FROM {table}")[0] for table in ["customers", "products", "orders"]}
    assert counts == {"customers": 10, "products": 12, "orders": 28}


def test_every_order_points_to_a_customer_and_a_product() -> None:
    db = shop()
    assert column(db, "PRAGMA foreign_key_check") == []
    assert column(db, "SELECT COUNT(*) FROM customers WHERE id NOT IN (SELECT customer_id FROM orders)") == [0]


def test_the_orders_cover_every_status_and_three_months() -> None:
    db = shop()
    assert sorted(column(db, "SELECT DISTINCT status FROM orders")) == ["cancelled", "delivered", "pending", "shipped"]
    assert db.execute("SELECT MIN(ordered_on), MAX(ordered_on) FROM orders").fetchone() == ("2026-01-04", "2026-03-13")


def test_one_product_is_out_of_stock() -> None:
    assert column(shop(), "SELECT name FROM products WHERE stock = 0") == ["Pencil case"]


def test_the_people_are_made_up() -> None:
    emails = column(shop(), "SELECT email FROM customers")
    assert all(str(email).endswith("@example.com") for email in emails)
